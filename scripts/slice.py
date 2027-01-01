"""Slice a project's parts onto one plate with the Bambu Studio command line.

Each project lists its print settings in slice.json:

    {
      "materials": ["pla", "petg"],
      "parts": ["body", "plunger", "spring"],
      "process": {"wall_loops": "4", "sparse_infill_density": "100%"}
    }

Every part goes on the same plate with the same settings, so pick settings that suit the most
demanding part. "parts" names files in <project>/out/ without ".stl"; leave it out to use
every STL there. "support_blockers" maps a part to an STL in out/ that keeps supports out of
that part, for example a thread that supports would clog:

    "support_blockers": {"bank": "bank-support-blocker"}

"centre": true puts a project's only part in the middle of the bed, for one that nearly fills
it: Bambu Studio's own arranging keeps a margin and turns such a part away.

For each material this writes <project>/sliced/<project>-<material>.gcode.3mf,
which opens in Bambu Studio ready to send or print.

The base profiles are Bambu Studio's own system presets for the printer, read from the app
bundle with their "inherits" chains and "include" templates resolved, then the project's
overrides applied on top.
One plate, because the CLI fails to slice a project 3mf it has reloaded, so per-part settings
on a shared plate can't be done from here.

    python scripts/slice.py --project brass-stand-roller
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from presets import flat

p = argparse.ArgumentParser()
p.add_argument("--project", required=True)
p.add_argument("--studio", default="/Applications/BambuStudio.app",
               help="Bambu Studio app bundle")
p.add_argument("--machine", default="Bambu Lab X2D 0.4 nozzle")
p.add_argument("--process", default="0.20mm Standard @BBL X2D")
p.add_argument("--bed", default="Textured PEI Plate")
p.add_argument("--nozzle", choices=["left", "right"], default="left",
               help="nozzle to print with, for filament loaded on that side. The right nozzle "
                    "prints slower and can't reach the leftmost 20.5 mm of the plate")
p.add_argument("--material", help="slice only this one of slice.json's materials; default: all of them")
a = p.parse_args()

FILAMENTS = {
    "pla": "Bambu PLA Pure @BBL X2D 0.4 nozzle",
    "petg": "Bambu PETG HF @BBL X2D 0.4 nozzle",
    "silk": "Bambu PLA Silk+ @BBL X2D 0.4 nozzle",
}

studio = Path(a.studio).resolve()
binary = studio / "Contents/MacOS/BambuStudio"
root = Path(__file__).resolve().parent.parent
project = (root / a.project).resolve()
slug = project.name  # "brass-stand-roller/" from tab completion still names files cleanly
spec = json.loads((project / "slice.json").read_text())
blockers = spec.get("support_blockers", {})
centre = spec.get("centre", False)
names = spec.get("parts") or sorted(f.stem for f in (project / "out").glob("*.stl")
                                    if f.stem not in blockers.values())
stls = [project / "out" / f"{n}.stl" for n in names]
stls += [project / "out" / f"{n}.stl" for n in blockers.values()]
missing = [str(s) for s in stls if not s.exists()]
if missing:
    sys.exit(f"missing parts: {', '.join(missing)}")
if centre and len(names) != 1:
    sys.exit("centre is for a project with one part")


def assemble_list(path):
    """Bambu Studio's assemble list, used when a part has a support blocker, the plate goes on
    the right nozzle or the part is centred. A blocker goes in as a volume of its part's object.
    The list keeps each STL's own coordinates, so a blocker written alongside its part stays where
    it was put. The plate is arranged after, unless the part is centred."""
    objects = []
    middle = [float(v) / 2 for v in bed[2].split("x")] if centre else [0.0, 0.0]
    at = {"pos_x": middle[:1], "pos_y": middle[1:], "pos_z": [0.0]}
    for i, n in enumerate(names, start=1):
        objects.append({"path": str(project / "out" / f"{n}.stl"), "count": 1, "filaments": [1],
                        "assemble_index": [i], **at})
        if n in blockers:
            objects.append({"path": str(project / "out" / f"{blockers[n]}.stl"), "count": 1,
                            "filaments": [1], "subtype": "support_blocker", "assemble_index": [i], **at})
    plate = {"plate_name": slug, "need_arrange": not centre, "objects": objects}
    if a.nozzle == "right":
        # Without a manual map the slicer puts the one filament on the left nozzle.
        plate["plate_params"] = {"filament_map_mode": "Manual", "filament_map": "2"}
    path.write_text(json.dumps({"plates": [plate]}))


if a.material and a.material not in spec["materials"]:
    sys.exit(f"{a.material} isn't one of {slug}'s materials: {', '.join(spec['materials'])}")
materials = [a.material] if a.material else spec["materials"]

unknown = [n for n in blockers if n not in names]
if unknown:
    sys.exit(f"support_blockers name parts not on the plate: {', '.join(unknown)}")

out_dir = project / "sliced"
out_dir.mkdir(exist_ok=True)
failed = []
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    machine = tmp / "machine.json"
    preset = flat(studio, "machine", a.machine)
    bed = preset["printable_area"]
    machine.write_text(json.dumps(preset))
    proc = tmp / "process.json"
    proc.write_text(json.dumps(flat(studio, "process", a.process,
                                    {"curr_bed_type": a.bed, **spec.get("process", {})},
                                    f"{a.process} ({slug})")))
    for material in materials:
        fil = tmp / f"{material}.json"
        fil.write_text(json.dumps(flat(studio, "filament", FILAMENTS[material])))
        name = f"{slug}-{material}.gcode.3mf"
        if blockers or centre or a.nozzle == "right":
            assemble_list(tmp / "assemble.json")
            source = ["--load-assemble-list", str(tmp / "assemble.json")]
        else:
            source = ["--arrange", "1", *map(str, stls)]
        r = subprocess.run(
            [str(binary), "--slice", "0", "--orient", "0",
             "--load-settings", f"{machine};{proc}", "--load-filaments", str(fil),
             "--outputdir", str(out_dir), "--export-3mf", name, *source],
            cwd=tmp, capture_output=True, text=True)
        result = out_dir / "result.json"  # the CLI's run summary, not a print file
        summary = json.loads(result.read_text()) if result.exists() else {}
        result.unlink(missing_ok=True)
        for loose in out_dir.glob("plate_*.gcode"):  # the CLI also leaves the bare G-code
            loose.unlink()
        if r.returncode:
            failed.append(name)
            print(f"FAIL {name}: {summary.get('error_string', f'exit {r.returncode}')}")
        else:
            # The slicer exits 0 on these too, for example when a part has floating regions.
            warnings = [w for w in (s.get("warning_message") for s in summary.get("sliced_plates", [])) if w]
            print(f"{'WARN' if warnings else 'ok  '} {name} ({len(names)} parts: {', '.join(names)})")
            for w in warnings:
                print("     the slicer says: " + " ".join(w.split()))
if failed:
    sys.exit(1)
