"""Send a project's sliced plate to the Bambu printer over the LAN and start it.

The printer must be in LAN Only mode with Developer Mode on (Settings > Network
> LAN Only on the printer's screen). Without Developer Mode, current firmware
refuses print commands from anything but Bambu's own apps.

    python scripts/print.py --project brass-stand-roller --status
    python scripts/print.py --project brass-stand-roller --material pla

Steps: slice the project if its plate is missing or older than its parts, read
the printer's state over MQTT, pick the AMS slot that holds the material,
upload the plate over FTPS, then send the start command and wait until the
printer reports the job.

The access code and the printer's address are read as described in bambu.py.

The FTPS upload and the project_file command follow greghesp/ha-bambulab
(MIT), pybambu/bambu_client.py and pybambu/utils.py.
"""
import argparse
import ftplib
import re
import ssl
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from bambu import Printer, access_code, add_printer_args, check_printer_args, insecure_tls

p = argparse.ArgumentParser()
p.add_argument("--project", required=True)
p.add_argument("--material", default="pla", help="which sliced plate to print, as named in slice.json")
add_printer_args(p)
p.add_argument("--slot", type=int, help="AMS slot to print from (unit * 4 + tray); default: the first loaded with the material on the sliced nozzle's side")
p.add_argument("--external", action="store_true", help="print from the external spool on the sliced nozzle's side instead of the AMS")
p.add_argument("--remote-dir", default="", help="folder on the printer's storage to upload into, e.g. cache")
p.add_argument("--status", action="store_true", help="show the printer's state and AMS trays, then stop")
p.add_argument("--no-start", action="store_true", help="upload the plate but don't start it")
p.add_argument("--timelapse", action="store_true")
p.add_argument("--no-bed-leveling", action="store_true")
a = p.parse_args()
check_printer_args(p, a)

root = Path(__file__).resolve().parent.parent
project = (root / a.project).resolve()
slug = project.name
plate = project / "sliced" / f"{slug}-{a.material}.gcode.3mf"


CODE = access_code(a.keyvault)


# Two nozzle conventions (Bambu Studio DevDefs.h, SelectMachine.hpp): the printer calls
# extruder 0 the main (right) one and 1 the deputy (left); a sliced file's group_id is
# 0 for left and 1 for right. External spool 255 feeds the right extruder, 254 the left.
SIDE_OF_EXTRUDER = {0: "right", 1: "left"}
SIDE_OF_GROUP = {0: "left", 1: "right"}
EXTERNAL = {"right": 255, "left": 254}


def trays(state):
    """(slot, ams_id, tray, type, colour, remaining %, side) for each loaded AMS tray.

    An AMS reports the extruder it feeds in bits 8-11 of its hex "info" field
    (Bambu Studio DevFilaSystem.cpp); 0xE means not bound to one. Anything but a
    known binding is "unknown", and such trays are never used. A tray can keep its
    filament details with no spool in it, so it only counts if its bit is set in
    "tray_exist_bits" (bit unit * 4 + tray; an AMS HT, id 128 up, uses bit 16 + id - 128).
    """
    out = []
    ams = state.get("ams", {})
    present = int(ams.get("tray_exist_bits") or "0", 16)
    for unit in ams.get("ams", []):
        uid = int(unit.get("id", 0))
        info = unit.get("info")
        side = SIDE_OF_EXTRUDER.get((int(info, 16) >> 8) & 0xF, "unknown") if info else "unknown"
        for t in unit.get("tray", []):
            tid = int(t["id"])
            bit = uid * 4 + tid if uid < 128 else 16 + uid - 128
            if t.get("tray_type") and present >> bit & 1:
                slot = uid * 4 + tid if uid < 128 else uid
                out.append((slot, uid, tid if uid < 128 else 0, t["tray_type"], t.get("tray_color", ""),
                            t.get("remain"), side))
    return out


def sliced_side(path):
    """Which nozzle the plate's first filament was sliced for, and the plate G-code's MD5."""
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
        md5 = z.read("Metadata/plate_1.gcode.md5").decode().strip().upper()
    groups = {int(g) for g in re.findall(r'<filament [^>]*group_id="(\d+)"', info)}
    if len(groups) != 1:
        sys.exit(f"the plate uses filaments on both nozzles ({sorted(groups)}); this script sends one")
    return SIDE_OF_GROUP[groups.pop()], md5


def upload(path, name):
    class ImplicitFTPS(ftplib.FTP_TLS):
        """Implicit FTPS with the data channel reusing the control session (ha-bambulab)."""

        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            self._sock = None

        @property
        def sock(self):
            return self._sock

        @sock.setter
        def sock(self, value):
            if value is not None and not isinstance(value, ssl.SSLSocket):
                value = self.context.wrap_socket(value)
            self._sock = value

        def ntransfercmd(self, cmd, rest=None):
            conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
            if self._prot_p:
                conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
            return conn, size

    ftp = ImplicitFTPS(context=insecure_tls())
    ftp.connect(host=a.printer, port=990, timeout=30)
    ftp.login(user="bblp", passwd=CODE)
    ftp.prot_p()
    with open(path, "rb") as f:
        ftp.voidcmd("TYPE I")
        with ftp.transfercmd(f"STOR {name}") as conn:
            while chunk := f.read(65536):
                conn.sendall(chunk)
            # The X2D's vsftpd counts a data channel closed without a TLS close_notify as a
            # failed transfer (426). Send ours; some printers never answer it, so don't wait long.
            conn.settimeout(10)
            try:
                conn.unwrap()
            except (OSError, ssl.SSLError):
                pass
        ftp.voidresp()
    size = ftp.size(name)
    ftp.quit()
    if size != path.stat().st_size:
        sys.exit(f"upload size mismatch: printer has {size} bytes, file is {path.stat().st_size}")


def stale():
    if not plate.exists():
        return True
    inputs = [project / "slice.json", root / "scripts/slice.py", *(project / "out").glob("*.stl")]
    return any(f.stat().st_mtime > plate.stat().st_mtime for f in inputs)


pr = Printer(a.printer, CODE, a.serial)
state = pr.refresh()
loaded = trays(state)
print(f"printer {state.get('gcode_state', '?')}, job {state.get('subtask_name') or '-'}, "
      f"progress {state.get('mc_percent', '?')}%")
for slot, uid, tid, kind, colour, remain, side in loaded:
    print(f"  AMS {uid} tray {tid} (slot {slot}, feeds {side} nozzle): {kind} #{colour[:6]} {remain}%")
if a.status:
    pr.close()
    sys.exit(0)

def check_idle():
    """Fresh state, or stop if another job has started (checked again before each step)."""
    s = pr.refresh()
    if s.get("gcode_state") in ("RUNNING", "PREPARE", "PAUSE", "SLICING"):
        pr.close()
        sys.exit(f"the printer is busy ({s['gcode_state']}); not sending")
    return s


check_idle()

if stale():
    print(f"slicing {slug}: plate missing or older than its parts")
    subprocess.run([sys.executable, str(root / "scripts/slice.py"), "--project", slug], check=True)

side, md5 = sliced_side(plate)
print(f"plate sliced for the {side} nozzle")


def choose(loaded, want=None):
    """(ams_mapping, ams_mapping2, description) for the tray to print from.

    With want, the slot picked earlier must still hold the same material on the same
    nozzle (the trays are read again just before the start command).
    """
    if a.external:
        return -1, {"ams_id": EXTERNAL[side], "slot_id": 0}, f"external spool ({side})"
    usable = [t for t in loaded if t[6] == side]
    slot = a.slot if a.slot is not None else want
    if slot is not None:
        pick = [t for t in usable if t[0] == slot]
        if not pick:
            pr.close()
            sys.exit(f"AMS slot {slot} is empty or doesn't feed the {side} nozzle")
    if a.slot is None:
        pick = [t for t in (pick if slot is not None else usable) if t[3].upper() == a.material.upper()]
        if not pick:
            pr.close()
            sys.exit(f"no AMS tray feeding the {side} nozzle holds {a.material.upper()}"
                     + (f" (slot {slot} changed)" if slot is not None else "; load one, pass --slot, or use --external"))
    slot, uid, tid = pick[0][:3]
    return slot, {"ams_id": uid, "slot_id": tid}, f"AMS {uid} tray {tid}"


# An upload alone needs no tray.
mapping, mapping2, where = (None, None, None) if a.no_start else choose(loaded)

name = plate.name
remote = f"{a.remote_dir.strip('/')}/{name}" if a.remote_dir else name
# LAN printing goes through the printer's storage card; home_flag bits 8-9 are its
# state (0 none, 1 ok, 2 abnormal, 3 read-only), as ha-bambulab reads them.
state = check_idle()
card = (int(state.get("home_flag", 0)) & 0xFFFFFFFF) >> 8 & 3
if card != 1:
    pr.close()
    sys.exit({0: "no storage card in the printer; LAN printing uploads to it, so insert one",
              2: "the printer reports its storage card as faulty",
              3: "the printer reports its storage card as read-only"}[card])
print(f"uploading {remote} ({plate.stat().st_size // 1024} KiB)")
upload(plate, remote)
if a.no_start:
    print("uploaded; not started (--no-start)")
    pr.close()
    sys.exit(0)

before = check_idle()
# A stopped job leaves its error code (such as 50348044, "cancelled") in the report
# until the next job starts, so only a code that wasn't there before counts.
old_error = before.get("print_error")
mapping, mapping2, where = choose(trays(before), want=None if a.external else mapping)
level = not a.no_bed_leveling
# Field set as the Bambu network plugin sends it (per ClusterM/open-bamboo-networking,
# print_job.cpp). A reused sequence_id has been reported to make the printer refuse the job.
pr.publish({"print": {
    "sequence_id": str(int(time.time())),
    "command": "project_file",
    "param": "Metadata/plate_1.gcode",
    "file": name,
    "url": f"ftp:///{remote}",
    "md5": md5,
    "subtask_name": name,
    "bed_type": "auto",
    "timelapse": a.timelapse,
    "bed_leveling": level,
    "auto_bed_leveling": 1 if level else 0,
    "flow_cali": True,
    "extrude_cali_flag": 1,
    "vibration_cali": True,
    "layer_inspect": True,
    "nozzle_offset_cali": 2,
    "cfg": "0",
    "use_ams": not a.external,
    "ams_mapping": [mapping],
    "ams_mapping2": [mapping2],
    "profile_id": "0", "project_id": "0", "subtask_id": "0", "task_id": "0",
}})
print(f"start sent: {where}; waiting for the printer to take it")
deadline = time.time() + 60
while time.time() < deadline:
    time.sleep(3)
    s = pr.refresh()
    if not s.get("print_error"):
        old_error = None           # cleared, so the same code coming back is a new failure
    elif s["print_error"] != old_error:
        pr.close()
        sys.exit(f"printer reports error {s['print_error']} (hms: {s.get('hms')})")
    if s.get("gcode_state") in ("PREPARE", "RUNNING") and s.get("subtask_name") == name:
        print(f"printing: {s['gcode_state']}, about {s.get('mc_remaining_time', '?')} min left")
        pr.close()
        sys.exit(0)
pr.close()
sys.exit(f"the printer did not start within 60 s; last state {s.get('gcode_state')}")
