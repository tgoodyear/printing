"""Draw renders/tread.png: as printed, the ratchet from above, a cut through one
wheel's axle, and standing on its tread.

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
# The four biggest bodies are the frame's two halves and the wheels; the halves
# stand taller, with the bar on top.
big = parts[:4]
halves = [q for q in big if q.extents[2] > 11]
wheels = [q for q in big if q.extents[2] <= 11]
links = parts[4:]
assert len(halves) == 2 and len(wheels) == 2
colour = {id(halves[0]): "#e8a25a", id(halves[1]): "#d98b3a"}
for w in wheels:
    colour[id(w)] = "#f5b971"
for i, l in enumerate(links):
    colour[id(l)] = "#fbe3c4" if i % 2 else "#f4d2a8"

# Standing on its tread: turned up on edge, bottom run on the desk.
stand = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
standing = [(q.copy().apply_transform(stand), colour[id(q)]) for q in parts]
lo = min(q.bounds[0][2] for q, _ in standing)
desk = pv.Plane(center=(0, 0, lo - 0.1), direction=(0, 0, 1), i_size=220, j_size=120)

WX = max(w.centroid[0] for w in wheels)
views = [("As printed", [(q, colour[id(q)]) for q in parts], [(-60, -150, 170), (0, 0, 5), (0, 0, 1)], 1.15, None),
         ("The ratchet between the wheels, from above", [(q, colour[id(q)]) for q in halves],
          [(0, 0, 120), (0, 0, 5), (0, 1, 0)], 2.6, None),
         ("Cut through a wheel's axle", None, [(WX - 10, -170, 6), (WX - 10, 0, 6), (0, 0, 1)], 1.0, None),
         ("Standing on its tread, ready to roll", standing, [(-90, -230, 60), (0, 0, lo + 30), (0, 0, 1)], 2.0, desk)]
pl = pv.Plotter(shape=(2, 2), window_size=(2000, 1400), off_screen=True, border=False)
for c, (title, ms, cam, zoom, extra) in enumerate(views):
    pl.subplot(c // 2, c % 2)
    pl.set_background("white")
    if ms is None:  # the cut: everything behind the plane y = 0, seen from the front
        ms = [(pv.wrap(q).clip(normal=(0, -1, 0), origin=(0, 0, 0), invert=True), colour[id(q)]) for q in parts]
    for q, col in ms:
        q = pv.wrap(q)
        if q.n_points == 0:
            continue
        pl.add_mesh(q, color=col, specular=0.3, ambient=0.25)
    if extra is not None:
        pl.add_mesh(extra, color="#d9d4cc", ambient=0.4)
    pl.add_text(title, font_size=11, color="black", position="upper_edge")
    pl.camera_position = cam
    if c in (0, 3):
        pl.reset_camera()
    pl.camera.zoom(zoom)
pl.screenshot(args.out)
print("wrote", args.out)
