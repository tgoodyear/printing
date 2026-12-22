"""Slice a project's parts onto one plate with the Bambu Studio command line.

Each project lists its print settings in slice.json:

    {
      "materials": ["pla", "petg"],
      "parts": ["body", "plunger", "spring"],
      "process": {"wall_loops": "4", "sparse_infill_density": "100%"}
    }

Every part goes on the same plate with the same settings, so pick settings that suit the most
demanding part. "parts" names files in <project>/out/ without ".stl"; leave it out to use
every STL there. For each material this writes <project>/sliced/<project>-<material>.gcode.3mf,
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

p = argparse.ArgumentParser()
p.add_argument("--project", required=True)
p.add_argument("--studio", default="/Applications/BambuStudio.app",
               help="Bambu Studio app bundle")
p.add_argument("--machine", default="Bambu Lab X2D 0.4 nozzle")
p.add_argument("--process", default="0.20mm Standard @BBL X2D")
p.add_argument("--bed", default="Textured PEI Plate")
a = p.parse_args()

FILAMENTS = {
    "pla": "Bambu PLA Pure @BBL X2D 0.4 nozzle",
    "petg": "Bambu PETG HF @BBL X2D 0.4 nozzle",
    "silk": "Bambu PLA Silk+ @BBL X2D 0.4 nozzle",
}

studio = Path(a.studio).resolve()
profiles = studio / "Contents/Resources/profiles/BBL"
binary = studio / "Contents/MacOS/BambuStudio"
root = Path(__file__).resolve().parent.parent
project = (root / a.project).resolve()
slug = project.name  # "brass-stand-roller/" from tab completion still names files cleanly
spec = json.loads((project / "slice.json").read_text())
names = spec.get("parts") or sorted(f.stem for f in (project / "out").glob("*.stl"))
stls = [project / "out" / f"{n}.stl" for n in names]
missing = [str(s) for s in stls if not s.exists()]
if missing:
    sys.exit(f"missing parts: {', '.join(missing)}")


def index(kind):
    out = {}
    for f in (profiles / kind).glob("*.json"):
        try:
            d = json.loads(f.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if "name" in d:
            out[d["name"]] = d
    return out


META = {"name", "inherits", "include", "instantiation", "type", "from", "setting_id"}


def resolve(idx, name):
    """A preset with its "inherits" chain and its "include" templates merged in.

    The X2D machine preset takes its start, end, layer-change, timelapse and
    filament-change G-code from "include"d template presets (Bambu Studio reads
    the key in PresetBundle.cpp). Without them the CLI falls back to generic
    G-code that never loads filament from the AMS or picks an extruder.
    """
    d = idx[name]
    merged = resolve(idx, d["inherits"]) if d.get("inherits") else {}
    for inc in d.get("include", []):
        merged.update({k: v for k, v in resolve(idx, inc).items() if k not in META})
    merged.update(d)
    merged.pop("include", None)
    return merged


def flat(kind, name, overrides=None):
    d = resolve(index(kind), name)
    d.pop("inherits", None)
    for k, v in (overrides or {}).items():
        old = d.get(k)
        d[k] = [v] * len(old) if isinstance(old, list) else v
    if overrides:
        d["from"] = "User"
        d["name"] = f"{name} ({slug})"
        d.pop("setting_id", None)
    return d


out_dir = project / "sliced"
out_dir.mkdir(exist_ok=True)
failed = []
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    machine = tmp / "machine.json"
    machine.write_text(json.dumps(flat("machine", a.machine)))
    proc = tmp / "process.json"
    proc.write_text(json.dumps(flat("process", a.process,
                                    {"curr_bed_type": a.bed, **spec.get("process", {})})))
    for material in spec["materials"]:
        fil = tmp / f"{material}.json"
        fil.write_text(json.dumps(flat("filament", FILAMENTS[material])))
        name = f"{slug}-{material}.gcode.3mf"
        r = subprocess.run(
            [str(binary), "--slice", "0", "--arrange", "1", "--orient", "0",
             "--load-settings", f"{machine};{proc}", "--load-filaments", str(fil),
             "--outputdir", str(out_dir), "--export-3mf", name, *map(str, stls)],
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
            print(f"ok   {name} ({len(stls)} parts: {', '.join(names)})")
if failed:
    sys.exit(1)
