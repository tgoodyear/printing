"""Rebuild a project's parts and check them against the committed STLs.

Each project folder has a build.py that takes --out-dir and writes its STLs.
This script runs it into a temporary folder, then checks that every part is
watertight and in one piece, and that the committed STL in <project>/out/
matches the rebuilt one in volume and size. A print-in-place part holds several
separate bodies by design: list it under "print_in_place" in the project's
slice.json and only its bodies' count is checked against that entry.

    python scripts/check_parts.py --project brass-stand-roller
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--project", required=True, help="project folder, e.g. brass-stand-roller")
p.add_argument("--tolerance", type=float, default=0.002, help="allowed relative difference in volume and size")
a = p.parse_args()

root = Path(__file__).resolve().parent.parent
project = root / a.project
committed = project / "out"
failed = False
spec_file = project / "slice.json"
in_place = json.loads(spec_file.read_text()).get("print_in_place", {}) if spec_file.exists() else {}

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable, "build.py", "--out-dir", tmp], cwd=project, check=True)
    built = sorted(Path(tmp).glob("*.stl"))
    names = {f.name for f in built}
    for extra in sorted({f.name for f in committed.glob("*.stl")} - names):
        print(f"FAIL {extra}: committed but no longer built")
        failed = True
    for f in built:
        new = trimesh.load(f)
        problems = []
        if not new.is_watertight:
            problems.append("not watertight")
        bodies = len(new.split(only_watertight=False))
        want = in_place.get(f.stem, 1)
        if bodies != want:
            problems.append(f"{bodies} separate bodies, expected {want}" if want > 1 else "not one piece")
        old_path = committed / f.name
        if not old_path.exists():
            problems.append("missing from out/")
        else:
            old = trimesh.load(old_path)
            if abs(old.volume - new.volume) > a.tolerance * new.volume:
                problems.append(f"volume {old.volume:.0f} committed vs {new.volume:.0f} built")
            if np.any(np.abs(old.extents - new.extents) > a.tolerance * new.extents + 0.01):
                problems.append(f"size {np.round(old.extents, 2)} committed vs {np.round(new.extents, 2)} built")
        print(("FAIL " if problems else "ok   ") + f"{f.name}" + (": " + "; ".join(problems) if problems else ""))
        failed |= bool(problems)

if failed:
    print(f"Rebuild with: cd {a.project} && python build.py --out-dir out, then commit out/")
sys.exit(1 if failed else 0)
