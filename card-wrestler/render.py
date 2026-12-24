"""Draw renders/card-wrestler.png: the figure in his printed colours, without a card, holding one,
from behind, and with his arms raised.

It also prints the volume the card and the parts share in each pose, which should be next to nothing.
Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder:

    python render.py --out renders/card-wrestler.png
"""
import argparse
import importlib.util
import shlex
import sys
from pathlib import Path

import pyvista as pv
import trimesh

from colour_plate import FILAMENTS, look

p = argparse.ArgumentParser()
p.add_argument("--out", default="renders/card-wrestler.png")
p.add_argument("--raise", dest="lift", type=float, default=25.0, help="arm angle for the last view, degrees")
p.add_argument("--colours", default="", help="pieces to recolour, as for colour_plate.py")
p.add_argument("--build", default="", help="flags for build.py, e.g. --build='--hat bolts'")
args = p.parse_args()

sys.argv = [sys.argv[0], *shlex.split(args.build)]      # build.py reads its flags when it's imported
spec = importlib.util.spec_from_file_location("build", Path(__file__).with_name("build.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
colour_of = look(args.colours)


def turn(m, angle):
    """Turn about the shoulders' axis."""
    return m.translate((0, 0, -b.SH_Z)).rotate((angle, 0, 0)).translate((0, 0, b.SH_Z))


def card():
    """The card in both slots, with the arms at rest."""
    w, h, t = b.a.card_width, 54.0, b.a.card_thick
    return b.box((-w / 2, b.HAND_Y - t / 2, b.HAND_Z - h / 2), (w / 2, b.HAND_Y + t / 2, b.HAND_Z + h / 2))


def pose(parts, angle):
    return {k: turn(m, angle) if k[0].startswith(("arm", "card")) else m for k, m in parts.items()}


def shared(fig):
    """mm3 shared by the card and each part, and by each arm and the body (its peg grips the socket)."""
    whole = {k: b.Manifold.batch_boolean([m for q, m in fig.items() if q[0] == k], b.OpType.Add)
             for k in ("body", "hat", "arm-right", "arm-left", "card")}
    pairs = [("card", k) for k in ("body", "hat", "arm-right", "arm-left")] + [("arm-right", "body"), ("arm-left", "body")]
    return ", ".join(f"{i}/{j} {(whole[i] ^ whole[j]).volume():.2f}" for i, j in pairs)


parts = b.parts()
parts[("card", "card")] = card()
rest, lifted = pose(parts, 0.0), pose(parts, args.lift)
print("at rest:", shared(rest))
print(f"raised {args.lift:g} degrees:", shared(lifted))

bare = {k: m for k, m in rest.items() if k[0] != "card"}
views = [("Without a card", bare, (70, 275, 40)), ("Holding a card", rest, (60, 275, 60)),
         ("From behind", rest, (-60, -275, 70)), (f"Arms raised {args.lift:g} degrees", lifted, (-170, 235, 80))]
pl = pv.Plotter(shape=(1, 4), window_size=(3000, 1000), off_screen=True, border=False)
for i, (title, fig, eye) in enumerate(views):
    pl.subplot(0, i)
    pl.set_background("#d9d5ce")
    for (part, piece), m in fig.items():
        if part == "pin":
            continue        # inside the head and the hat
        mesh = m.to_mesh()
        preset, shade = ("", "#2f7fd8") if part == "card" else FILAMENTS[colour_of[piece]]
        silk = "Silk" in preset
        pl.add_mesh(pv.wrap(trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts)),
                    color="#262626" if shade == "#000000" else shade, smooth_shading=True, split_sharp_edges=True,
                    ambient=.25, diffuse=.75, specular=.5 if silk else .1, specular_power=18,
                    opacity=.85 if part == "card" else 1)
    pl.add_text(title, font_size=13, color="#222222", position="upper_edge")
    pl.camera_position = [(eye[0], eye[1] + 8, eye[2] + 60), (0, 8, 60), (0, 0, 1)]
    pl.camera.view_angle = 31
pl.enable_anti_aliasing("ssaa")
Path(args.out).parent.mkdir(parents=True, exist_ok=True)
pl.screenshot(args.out)
print("wrote", args.out)
