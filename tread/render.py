"""Draw renders/tread.png: as printed, the core from above, a cut along the
core's middle through the cam, slide and ratchet, and standing on its tread.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder:

    python render.py --stl out/tread.stl --out renders/tread.png
"""
import argparse

import numpy as np
import pyvista as pv
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--stl", default="out/tread.stl")
p.add_argument("--out", default="renders/tread.png")
args = p.parse_args()

mesh = trimesh.load(args.stl)
parts = sorted(mesh.split(only_watertight=False), key=lambda q: -q.volume)
# The links are all the same; the other bodies make up the core.
med = np.median([q.volume for q in parts])
links = [q for q in parts if abs(q.volume - med) < 0.01 * med]
core = [q for q in parts if abs(q.volume - med) >= 0.01 * med]
colour = {id(q): c for q, c in zip(core, ["#e8a25a", "#d98b3a", "#c46f2a", "#a85a1f"])}
for i, l in enumerate(links):
    colour[id(l)] = "#fbe3c4" if i % 2 else "#f4d2a8"

# Standing on its tread: turned up on edge, bottom run on the desk.
stand = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
standing = [(q.copy().apply_transform(stand), colour[id(q)]) for q in parts]
lo = min(q.bounds[0][2] for q, _ in standing)
desk = pv.Plane(center=(0, 0, lo - 0.1), direction=(0, 0, 1), i_size=220, j_size=120)

views = [("As printed", [(q, colour[id(q)]) for q in parts], [(-60, -150, 170), (0, 0, 5), (0, 0, 1)], 1.15, None),
         ("The core from above: knob and cam (left), slide, ratchet (right)", [(q, colour[id(q)]) for q in core],
          [(0, 0, 200), (0, 0, 5), (0, 1, 0)], 1.25, None),
         ("Cut along the core's middle", None, [(0, -200, 8), (0, 0, 8), (0, 0, 1)], 1.3, None),
         ("Standing on its tread, ready to roll", standing, [(-90, -230, 60), (0, 0, lo + 30), (0, 0, 1)], 2.0, desk)]
pl = pv.Plotter(shape=(2, 2), window_size=(2000, 1400), off_screen=True, border=False)
for c, (title, ms, cam, zoom, extra) in enumerate(views):
    pl.subplot(c // 2, c % 2)
    pl.set_background("white")
    if ms is None:  # the cut: the core behind the plane y = 0, seen from the front
        ms = [(pv.wrap(q).clip(normal=(0, -1, 0), origin=(0, 0, 0), invert=True), colour[id(q)]) for q in core]
    for q, col in ms:
        q = pv.wrap(q)
        if q.n_points == 0:
            continue
        pl.add_mesh(q, color=col, specular=0.3, ambient=0.25)
    if extra is not None:
        pl.add_mesh(extra, color="#d9d4cc", ambient=0.4)
    pl.add_text(title, font_size=11, color="black", position="upper_edge")
    pl.camera_position = cam
    if c in (0, 1, 2, 3):
        pl.reset_camera()
    pl.camera.zoom(zoom)
pl.screenshot(args.out)
print("wrote", args.out)
