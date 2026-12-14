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

The access code (on the printer's LAN Only screen) comes from the
BAMBU_ACCESS_CODE environment variable, or with --keyvault VAULT/SECRET from
Azure Key Vault through the az command line.

The FTPS upload and the project_file command follow greghesp/ha-bambulab
(MIT), pybambu/bambu_client.py and pybambu/utils.py.
"""
import argparse
import ftplib
import json
import os
import re
import ssl
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import paho.mqtt.client as mqtt

p = argparse.ArgumentParser()
p.add_argument("--project", required=True)
p.add_argument("--material", default="pla", help="which sliced plate to print, as named in slice.json")
p.add_argument("--printer", default=os.environ.get("BAMBU_PRINTER"),
               help="printer host name or address; default: the BAMBU_PRINTER environment variable")
p.add_argument("--serial", default=os.environ.get("BAMBU_SERIAL"),
               help="printer serial number (MQTT topic); default: BAMBU_SERIAL, else read from the printer's certificate")
p.add_argument("--keyvault", help="read the access code from Azure Key Vault, as VAULT/SECRET")
p.add_argument("--slot", type=int, help="AMS slot to print from (unit * 4 + tray); default: the first loaded with the material on the sliced nozzle's side")
p.add_argument("--external", action="store_true", help="print from the external spool on the sliced nozzle's side instead of the AMS")
p.add_argument("--remote-dir", default="", help="folder on the printer's storage to upload into, e.g. cache")
p.add_argument("--status", action="store_true", help="show the printer's state and AMS trays, then stop")
p.add_argument("--no-start", action="store_true", help="upload the plate but don't start it")
p.add_argument("--timelapse", action="store_true")
p.add_argument("--no-bed-leveling", action="store_true")
a = p.parse_args()
if not a.printer:
    p.error("set BAMBU_PRINTER or pass --printer HOST")

root = Path(__file__).resolve().parent.parent
project = (root / a.project).resolve()
slug = project.name
plate = project / "sliced" / f"{slug}-{a.material}.gcode.3mf"


def access_code():
    code = os.environ.get("BAMBU_ACCESS_CODE")
    if code:
        return code
    if a.keyvault:
        vault, _, secret = a.keyvault.partition("/")
        r = subprocess.run(["az", "keyvault", "secret", "show", "--vault-name", vault, "--name", secret,
                            "--query", "value", "-o", "tsv"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        sys.exit(f"could not read {a.keyvault} from Key Vault: {r.stderr.strip()}")
    sys.exit("set BAMBU_ACCESS_CODE or pass --keyvault VAULT/SECRET")


CODE = access_code()


def insecure_tls():
    # The printer's certificate is self-signed by Bambu and names the serial, not the host.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def serial_from_cert():
    """The printer's MQTT certificate names its serial number as the subject's common name."""
    import socket
    with socket.create_connection((a.printer, 8883), timeout=10) as raw:
        with insecure_tls().wrap_socket(raw) as tls:
            der = tls.getpeercert(binary_form=True)
    # The issuer's CN comes first and the subject's last: take the last commonName (OID 2.5.4.3).
    # Each is the OID, then a UTF8String or PrintableString tag, a short length and the text.
    names = []
    for m in re.finditer(rb"\x06\x03\x55\x04\x03[\x0c\x13]([\x01-\x7f])", der):
        names.append(der[m.end():m.end() + m.group(1)[0]])
    if not names:
        sys.exit("pass --serial: the printer's certificate has no common name")
    return names[-1].decode()


class Printer:
    """MQTT session: keeps the latest merged 'print' report."""

    def __init__(self):
        self.state = {}
        self.got = threading.Event()
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"printing-repo-{os.getpid()}")
        self.c.username_pw_set("bblp", CODE)
        self.c.tls_set_context(insecure_tls())
        self.c.on_connect = self._connect
        self.c.on_message = self._message
        self.connected = threading.Event()
        if not a.serial:
            a.serial = serial_from_cert()
        self.c.connect(a.printer, 8883, keepalive=30)
        self.c.loop_start()
        if not self.connected.wait(10):
            sys.exit(f"no MQTT connection to {a.printer}:8883 (LAN Only mode on? access code right?)")

    def _connect(self, client, userdata, flags, rc, props=None):
        if rc != 0:
            print(f"MQTT refused: {rc}", file=sys.stderr)
            return
        client.subscribe(f"device/{a.serial}/report")
        self.connected.set()

    def _message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return
        if "print" in data:
            # Only a full report (msg 0) answers pushall; incremental ones (msg 1) carry
            # just the fields that changed (ha-bambulab pybambu/models.py), and merging one
            # would replace nested parts such as "ams" with a fragment. Keep full reports only.
            if data["print"].get("command") == "push_status" and data["print"].get("msg", 0) == 0:
                self.state = data["print"]
                self.got.set()

    def publish(self, payload):
        self.c.publish(f"device/{a.serial}/request", json.dumps(payload), qos=1).wait_for_publish(10)

    def refresh(self, wait=10):
        self.got.clear()
        self.publish({"pushing": {"sequence_id": "0", "command": "pushall"}})
        if not self.got.wait(wait):
            sys.exit("the printer did not report its state")
        return self.state

    def close(self):
        self.c.loop_stop()
        self.c.disconnect()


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


pr = Printer()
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

mapping, mapping2, where = choose(trays(check_idle()), want=None if a.external else mapping)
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
    if s.get("print_error"):
        pr.close()
        sys.exit(f"printer reports error {s['print_error']} (hms: {s.get('hms')})")
    if s.get("gcode_state") in ("PREPARE", "RUNNING") and s.get("subtask_name") == name:
        print(f"printing: {s['gcode_state']}, about {s.get('mc_remaining_time', '?')} min left")
        pr.close()
        sys.exit(0)
pr.close()
sys.exit(f"the printer did not start within 60 s; last state {s.get('gcode_state')}")
