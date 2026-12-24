"""Slice the cat as one multi-colour plate for a two-nozzle Bambu Lab X2D.

The AMS colours print on the left nozzle and purple, on the external spool, on the right. Run
from this folder; it needs Bambu Studio, like scripts/slice.py:

    python colour_plate.py --plate mint-tray

It cuts the model from build.py into one mesh per colour and slices them together into
sliced/cat-ring-holder-<plate>.gcode.3mf. scripts/print.py sends that with one source per
filament, in the order of FILAMENTS below:

    python scripts/print.py --project cat-ring-holder --material mint-tray --slots 0,1,2,3,ext
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

from build import RADIUS, fields, mesh

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "scripts"))
from presets import flat  # noqa: E402

FILAMENTS = {   # colour: preset, shade in the preview, nozzle (1 left, 2 right)
    "apricot": ("Bambu PLA Pure @BBL X2D 0.4 nozzle", "#FFB673", 1),
    "mint": ("Bambu PLA Silk+ @BBL X2D 0.4 nozzle", "#96DCB9", 1),
    "pink": ("Bambu PLA Silk+ @BBL X2D 0.4 nozzle", "#F7ADA6", 1),
    "white": ("Bambu PLA Pure @BBL X2D 0.4 nozzle", "#FFFFFF", 1),
    "purple": ("Bambu PLA Silk+ @BBL X2D 0.4 nozzle", "#443089", 2),
}
STRIPES = {"tail 1": "pink", "tail 2": "apricot", "tail 3": "mint", "tail 4": "purple"}
FACE = {"eyes": "purple", "nose": "pink", "ears": "pink"}
LOOKS = {   # the cat's own colour, then the colour of each region that differs
    "mint-tray": ("white", {**FACE, **STRIPES, "dish": "mint", "collar": "pink", "bell": "apricot"}),
    "pink-tray": ("white", {**FACE, **STRIPES, "dish": "pink", "collar": "mint", "bell": "apricot"}),
    "apricot-tray": ("white", {**FACE, **STRIPES, "dish": "apricot", "collar": "mint", "bell": "pink"}),
    "apricot-cat": ("apricot", {**FACE, "dish": "mint", "collar": "purple", "bell": "white",
                                "paws": "white", "tail 1": "white"}),
}
SOLID_TAIL = (60.0, 85.0)   # solid infill here, the thin top of the tail


def pieces(look, h, radius=RADIUS):
    """One mesh per colour, which together fill the whole cat. Earlier regions win an overlap."""
    P, lo, whole, regions = fields(h, radius)
    base, colours = LOOKS[look]
    taken = np.full_like(whole, 1e3)
    parts = {}
    for name, region in regions.items():
        if name in colours:
            own = np.maximum(region, -taken)
            taken = np.minimum(taken, region)
            c = colours[name]
            parts[c] = np.minimum(parts[c], own) if c in parts else own
    parts[base] = np.minimum(parts[base], -taken) if base in parts else -taken
    out = {}
    for c, d in parts.items():
        m = mesh(np.maximum(whole, d), h, lo)
        # Specks under 2 mm3 are slivers where two colours meet.
        out[c] = trimesh.util.concatenate([b for b in m.split(only_watertight=False) if abs(b.volume) > 2])
    total, want = sum(m.volume for m in out.values()), mesh(whole, h, lo).volume
    if abs(total - want) > .002 * want:
        sys.exit(f"the colours add up to {total:.0f} mm3, the cat is {want:.0f}")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--plate", choices=LOOKS, default="mint-tray", help="which colours")
    p.add_argument("--radius", type=float, default=RADIUS, help="radius of the dish in mm, as in build.py")
    p.add_argument("--grid", type=float, default=.35, help="grid spacing in mm, as in build.py")
    p.add_argument("--studio", default="/Applications/BambuStudio.app", help="Bambu Studio app bundle")
    p.add_argument("--machine", default="Bambu Lab X2D 0.4 nozzle")
    p.add_argument("--process", default="0.20mm Standard @BBL X2D")
    a = p.parse_args()
    studio = Path(a.studio).resolve()
    if a.radius > 75:
        p.error("a dish over 75 mm in radius runs into the prime tower")

    spec = json.loads((here / "slice.json").read_text())
    process = {**spec["process"], "curr_bed_type": "Textured PEI Plate",
               "enable_prime_tower": "1", "wipe_tower_x": "185", "wipe_tower_y": "110"}
    out = here / "sliced" / f"cat-ring-holder-{a.plate}.gcode.3mf"
    out.parent.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        slot = {c: i for i, c in enumerate(FILAMENTS, start=1)}
        objects = []
        for c, m in sorted(pieces(a.plate, a.grid, a.radius).items()):
            m.export(tmp / f"{c}.stl")
            objects.append({"path": str(tmp / f"{c}.stl"), "count": 1, "filaments": [slot[c]],
                            "assemble_index": [1], "pos_x": [100.0], "pos_y": [128.0], "pos_z": [0.0]})
        solid = {"min_z": SOLID_TAIL[0], "max_z": SOLID_TAIL[1],
                 "range_params": {"layer_height": "0.2", "sparse_infill_density": "100%"}}
        nozzles = ",".join(str(n) for _, _, n in FILAMENTS.values())
        plate = {"plate_name": "cat-ring-holder", "need_arrange": False,
                 "plate_params": {"filament_map_mode": "Manual", "filament_map": nozzles},
                 "objects": objects,
                 "assembled_params": [{"assemble_index": 1, "height_ranges": [solid]}]}
        (tmp / "assemble.json").write_text(json.dumps({"plates": [plate]}))
        (tmp / "machine.json").write_text(json.dumps(flat(studio, "machine", a.machine)))
        (tmp / "process.json").write_text(json.dumps(
            flat(studio, "process", a.process, process, f"{a.process} (cat-ring-holder)")))
        loads = []
        for c, (preset, shade, _) in FILAMENTS.items():
            loads.append(str(tmp / f"{c}.json"))
            Path(loads[-1]).write_text(json.dumps(
                flat(studio, "filament", preset, {"filament_colour": shade}, f"{preset} {c}")))
        r = subprocess.run(
            [str(studio / "Contents/MacOS/BambuStudio"), "--slice", "0", "--orient", "0",
             "--load-settings", f"{tmp / 'machine.json'};{tmp / 'process.json'}",
             "--load-filaments", ";".join(loads), "--load-assemble-list", str(tmp / "assemble.json"),
             "--outputdir", str(tmp), "--export-3mf", out.name],
            cwd=tmp, capture_output=True, text=True)
        result = tmp / "result.json"
        summary = json.loads(result.read_text()) if result.exists() else {}
        if r.returncode:
            sys.exit(f"slicing failed: {summary.get('error_string', f'exit {r.returncode}')}")
        shutil.move(tmp / out.name, out)
    for pl in summary.get("sliced_plates", []):
        grams = [round(f.get("total_used_g", 0), 1) for f in pl.get("filaments", [])]
        print(f"{a.plate}: {pl['total_predication'] / 3600:.1f} h, grams by filament {grams}")
    print(f"wrote {out}")
