"""Slice one of the figure's plates in colour, for a two-nozzle Bambu Lab X2D.

It runs build.py to cut each part into one mesh per colour, puts a part's pieces
on the plate as a single object with a filament each, and slices that with the
Bambu Studio command line (like scripts/slice.py):

    python colour_plate.py --plate body
    python colour_plate.py --plate arms
    python colour_plate.py --plate hat

A plate can use four colours from the AMS, on the left nozzle, and one from the
external spool, on the right: black for the body and purple for the hat. It
prints which filament is which, in the order scripts/print.py wants them:

    python scripts/print.py --project card-wrestler --material body --slots 0,1,2,3,ext

If the body's print stops partway up, --body-from prints the rest as a piece to
glue on. Measure the part that printed, from the soles to its flat top:

    python colour_plate.py --plate body --body-from 75.2 --out sliced/card-wrestler-top.gcode.3mf
"""
import argparse
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Error, Manifold, Mesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from presets import flat  # noqa: E402

BASIC, SILK = "Bambu PLA Basic @BBL X2D 0.4 nozzle", "Bambu PLA Silk+ @BBL X2D 0.4 nozzle"
FILAMENTS = {   # colour: preset and shade, in the order they are numbered on a plate
    "apricot": (BASIC, "#FFB673"),
    "green": (SILK, "#96DCB9"),
    "pink": (SILK, "#F7ADA6"),
    "white": (BASIC, "#FFFFFF"),
    "purple": (SILK, "#443089"),
    "black": (BASIC, "#000000"),
}
LOOK = {   # the colour of each piece build.py cuts; main and trim are the hat's, frame and lens the shades'
    "skin": "apricot", "hair": "black", "mouth": "black", "teeth": "white", "tongue": "pink",
    "lens": "black", "frame": "white", "main": "purple", "trim": "green",
    "vest": "black", "vesttrim": "pink", "strap": "black", "belt": "white", "tape": "white",
    "trunks": "green", "boots": "pink",
}
PLATES = {"body": ["body"], "arms": ["arm-left", "arm-right"], "hat": ["hat", "pin", "gauge"], "pin": ["pin"]}

# Where each part sits on the 256 mm plate, clear of x = 20.5, the right nozzle's limit on the X2D.
PLACE = {"body": (128.0, 128.0), "arm-left": (40.0, 20.0), "arm-right": (175.0, 20.0),
         "hat": (205.0, 200.0), "pin": (205.0, 148.0), "gauge": (165.0, 150.0)}
PROCESS = {"curr_bed_type": "Textured PEI Plate", "brim_type": "outer_only", "brim_width": "5", "wall_loops": "3",
           "enable_prime_tower": "1", "wipe_tower_x": "100", "wipe_tower_y": "200",
           "enable_support": "1", "support_type": "tree(auto)", "support_on_build_plate_only": "1",
           "support_threshold_angle": "40"}


def look(changes):
    """LOOK with --colours applied, e.g. "trunks=pink,boots=green"."""
    out = dict(LOOK)
    for change in filter(None, changes.split(",")):
        piece, _, colour = change.partition("=")
        if piece not in LOOK or colour not in FILAMENTS:
            sys.exit(f"--colours: {change!r} should be one of {', '.join(LOOK)} = one of {', '.join(FILAMENTS)}")
        out[piece] = colour
    return out


def height_ranges(part, on_plate, face_layer, brim_layer, solid_legs, body_from):
    """A part's layer height and infill by height. The prime tower needs every part on a plate to share
    its layer heights, so the hat's finer layers go on the pin and the gauge too:
    - over the hat's brim, whose sides rise at 31 degrees: at 0.12 mm each layer reaches out 0.2 mm past
      the last, under half a line, and prints without supports;
    - over the head, where 0.2 mm steps show on the gently sloped parts of the face.
    The boots and legs are solid, which lowers the centre of mass so he stands steadier, and so is the pin."""
    layers, solid = [], []      # (from, to, layer height), (from, to)
    if "hat" in on_plate and brim_layer:
        layers.append((0.2, 11.0, brim_layer))
    if part == "body" and face_layer:
        layers.append((max(58.0 - body_from, 0.2), 105.5 - body_from, face_layer))
    if part == "body" and solid_legs > body_from + 0.2:
        solid.append((max(0.6 - body_from, 0.2), solid_legs - body_from))
    if part == "pin":
        solid.append((0.2, 11.0))
    cuts = sorted({z for span in layers + solid for z in span[:2]})
    out = []
    for lo, hi in zip(cuts, cuts[1:]):
        height = next((h for l, u, h in layers if l <= lo and hi <= u), None)
        dense = any(l <= lo and hi <= u for l, u in solid)
        if height or dense:
            params = {"layer_height": f"{height or 0.2:g}"}
            if dense:
                params["sparse_infill_density"] = "100%"
            out.append({"min_z": lo, "max_z": hi, "range_params": params})
    return out


def above(files, height, sliver=0.5):
    """The body's pieces cut flat at `height` and set down on the plate. A piece with less than `sliver` mm
    left above the cut goes: it would be a layer or two of colour on the glued face."""
    kept = []
    for f in files:
        m = trimesh.load(f)
        if m.bounds[1][2] < height + sliver:
            continue
        if m.bounds[0][2] < height:
            solid = Manifold(Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
            if solid.status() != Error.NoError:
                sys.exit(f"{f.name}: not a closed solid ({solid.status()}), so it can't be cut")
            cut = solid.trim_by_plane((0, 0, 1), height).to_mesh()
            m = trimesh.Trimesh(cut.vert_properties[:, :3], cut.tri_verts)
        m.apply_translation([0, 0, -height])
        m.export(f)
        kept.append(f)
    return kept


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plate", choices=PLATES, required=True,
                   help="what to print; the hat comes with its pin and a gauge to try it on")
    p.add_argument("--no-gauge", action="store_true", help="leave the gauge off the hat's plate")
    p.add_argument("--colours", default="", help="pieces to recolour, e.g. trunks=pink,boots=green")
    p.add_argument("--external", choices=FILAMENTS, help="the colour on the external spool; default: black if the plate uses it, else purple")
    p.add_argument("--build", default="", help="flags for build.py, e.g. --build='--hat bolts --mouth grin'")
    p.add_argument("--face-layer", type=float, default=0.12, help="layer height for the head; 0 for the process's own")
    p.add_argument("--brim-layer", type=float, default=0.12, help="layer height for the hat's brim; 0 for the process's own")
    p.add_argument("--solid-legs", type=float, default=26.0, help="print the body solid up to this height, mm; 0 for sparse infill throughout")
    p.add_argument("--body-from", type=float, default=0.0, help="print only the body above this height, mm, with a flat base to glue on")
    p.add_argument("--out", help="default: sliced/card-wrestler-<plate>.gcode.3mf")
    p.add_argument("--studio", default="/Applications/BambuStudio.app", help="Bambu Studio app bundle")
    p.add_argument("--machine", default="Bambu Lab X2D 0.4 nozzle")
    p.add_argument("--process", default="0.20mm Standard @BBL X2D")
    a = p.parse_args()
    if a.body_from < 0:
        p.error("--body-from is a height above the soles, so it can't be negative")
    if a.body_from and a.plate != "body":
        p.error("--body-from goes with --plate body")
    studio = Path(a.studio).resolve()

    colour_of = look(a.colours)
    parts = [q for q in PLATES[a.plate] if not (q == "gauge" and a.no_gauge)]
    out = Path(a.out or HERE / "sliced" / f"card-wrestler-{a.plate}.gcode.3mf").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    process = dict(PROCESS)
    if a.body_from:
        process["brim_type"] = "no_brim"      # the base is wide and flat, and a brim would leave a ridge at the seam

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run([sys.executable, "build.py", "--pieces-dir", str(tmp / "pieces"), *shlex.split(a.build)],
                       cwd=HERE, check=True, stdout=subprocess.DEVNULL)
        files = [f for f in sorted((tmp / "pieces").glob("*.stl")) if f.stem.rsplit("-", 1)[0] in parts]
        if a.body_from:
            files = above(files, a.body_from)
            if not files:
                p.error(f"--body-from {a.body_from:g} is above the top of the body")

        used = {colour_of[f.stem.rsplit("-", 1)[1]] for f in files}
        external = a.external or next((c for c in ("black", "purple") if c in used), None)
        ams = [c for c in FILAMENTS if c in used and c != external]
        if len(ams) > 4:
            sys.exit(f"this plate needs {', '.join(ams)} from the AMS, which holds four")
        order = ams + ([external] if external in used else [])
        nozzles = ",".join("2" if c == external else "1" for c in order)

        # Pieces with the same assemble_index become one object, so a piece that floats (the vest, the belt)
        # prints as part of its figure part and not as an object of its own.
        objects = []
        for f in files:
            part, piece = f.stem.rsplit("-", 1)
            x, y = PLACE[part]
            objects.append({"path": str(f), "count": 1, "filaments": [order.index(colour_of[piece]) + 1],
                            "assemble_index": [parts.index(part) + 1], "pos_x": [x], "pos_y": [y], "pos_z": [0.0]})
        settings = []
        for i, part in enumerate(parts, start=1):
            entry = {"assemble_index": i, "height_ranges": height_ranges(
                part, parts, a.face_layer, a.brim_layer, a.solid_legs, a.body_from)}
            if part == "hat":
                entry["print_params"] = {"enable_support": "0"}
            settings.append(entry)
        plate = {"plate_name": "card-wrestler", "need_arrange": False, "objects": objects, "assembled_params": settings,
                 # Without a manual map the slicer regroups filaments across the nozzles itself.
                 "plate_params": {"filament_map_mode": "Manual", "filament_map": nozzles}}
        (tmp / "assemble.json").write_text(json.dumps({"plates": [plate]}))
        (tmp / "machine.json").write_text(json.dumps(flat(studio, "machine", a.machine)))
        (tmp / "process.json").write_text(json.dumps(
            flat(studio, "process", a.process, process, f"{a.process} (card-wrestler)")))
        loads = []
        for c in order:
            preset, shade = FILAMENTS[c]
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
            notes = [l.split("] ", 2)[-1] for l in r.stdout.splitlines() if "slicing warnings" in l or "[error]" in l]
            sys.exit("\n".join([f"slicing failed: {summary.get('error_string', f'exit {r.returncode}')}", *notes[-10:]]))
        shutil.move(tmp / out.name, out)
    for pl in summary.get("sliced_plates", []):
        grams = {f["id"]: f.get("total_used_g", 0) for f in pl.get("filaments", [])}
        print(f"{a.plate}: {pl['total_predication'] / 3600:.1f} h, " + ", ".join(
            f"{i} {c}{' (external)' if c == external else ''} {grams.get(i, 0):.1f} g" for i, c in enumerate(order, start=1)))
    print("wrote", out)


if __name__ == "__main__":
    main()
