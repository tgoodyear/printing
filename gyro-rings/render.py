"""Draw renders/gyro.png: the gyro as printed, from above, and with its rings turned.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder:

    python render.py --stl out/gyro.stl --out renders/gyro.png
"""
import argparse

import numpy as np
import pyvista as pv
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--stl", default="out/gyro.stl")
p.add_argument("--out", default="renders/gyro.png")
p.add_argument("--turn", type=float, default=50.0, help="degrees each ring is turned on its pivots in the third view")
args = p.parse_args()

mesh = trimesh.load(args.stl)
# Outer ring first; the pivot axes alternate x, y, x, ... from the outside in.
parts = sorted(mesh.split(only_watertight=False), key=lambda q: -np.linalg.norm(q.vertices[:, :2], axis=1).max())
centre = np.array([0, 0, mesh.bounds[1][2] / 2])
turned, pose = [], np.eye(4)
for k, part in enumerate(parts):
    if k:
        axis = [1, 0, 0] if (k - 1) % 2 == 0 else [0, 1, 0]
        pose = pose @ trimesh.transformations.rotation_matrix(np.radians(args.turn), axis, centre)
    turned.append(part.copy().apply_transform(pose))

colours = ["#f5b971", "#e8a25a", "#f0c48c", "#d98f45", "#fbd5a5"]
views = [("As printed", parts, [(70, -110, 95), (0, 0, 5), (0, 0, 1)], 1.3, False),
         ("From above", parts, [(0, 0, 200), (0, 0, 5), (0, 1, 0)], 1.3, True),
         ("Rings turned on their pivots", turned, [(90, -120, 70), (0, 0, 5), (0, 0, 1)], 1.2, False)]
pl = pv.Plotter(shape=(1, 3), window_size=(2400, 800), off_screen=True, border=False)
for c, (title, ms, cam, zoom, flat) in enumerate(views):
    pl.subplot(0, c)
    pl.set_background("white")
    for i, part in enumerate(ms):
        pl.add_mesh(pv.wrap(part), color=colours[i % len(colours)], specular=0.3, ambient=0.25)
    pl.add_text(title, font_size=11, color="black", position="upper_edge")
    pl.camera_position = cam
    if flat:
        pl.enable_parallel_projection()
    pl.reset_camera()
    pl.camera.zoom(zoom)
pl.screenshot(args.out)
print("wrote", args.out)
