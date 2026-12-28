"""Draw renders/paper-tray.png: three trays stacked with paper in them, and one as it prints.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder, after build.py:

    python render.py --out renders/paper-tray.png
"""
import argparse

import numpy as np
import pyvista as pv
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--stl", default="out/tray.stl")
p.add_argument("--out", default="renders/paper-tray.png")
p.add_argument("--step", type=float, default=40.0, help="--height in build.py: from one stacked tray to the next")
p.add_argument("--bed", type=float, default=256.0, help="the printer's bed")
a = p.parse_args()

COLOURS = "#96dcb9", "#8671cb", "#f7ada6"   # bottom to top
turn = trimesh.transformations.rotation_matrix

printing = trimesh.load(a.stl)
tray = printing.copy()                      # stand it on its floor, open front towards -y
tray.apply_transform(turn(-np.pi / 4, [0, 0, 1]))
tray.apply_transform(turn(np.pi / 2, [1, 0, 0]))
low, high = tray.bounds
tray.apply_translation((-(low[0] + high[0]) / 2, -high[1], -low[2]))


def letter(z, thick):
    """A pile of letter paper on a tray's floor, against the back."""
    m = trimesh.creation.box((279.4, 215.9, thick))
    m.apply_translation((0, -6.5 - 215.9 / 2, z + 4.05 + thick / 2))
    return m


stack = []
for i, (colour, thick) in enumerate(zip(COLOURS, (22, 10, 16))):
    m = tray.copy()
    m.apply_translation((0, 0, i * a.step))
    stack += [(m, colour, .5), (letter(i * a.step, thick), "#f4f2ec", .0)]
bed = trimesh.creation.box((a.bed, a.bed, 3))
bed.apply_translation((0, 0, -1.55))
views = [(stack, (-62, 24), 930, (-8, -112, 52)),
         ([(printing, COLOURS[2], .5), (bed, "#6b6762", .0)], (-78, 20), 900, (0, 0, 98))]

pl = pv.Plotter(shape=(1, 2), window_size=(2000, 1000), off_screen=True, border=False)
for c, (parts, (azimuth, up), away, look) in enumerate(views):
    pl.subplot(0, c)
    pl.set_background("#d9d5ce")
    for m, colour, shine in parts:
        pl.add_mesh(pv.wrap(m).compute_normals(split_vertices=True, feature_angle=30), color=colour,
                    smooth_shading=True, ambient=.25, diffuse=.75, specular=shine, specular_power=18)
    az, el = np.radians(azimuth), np.radians(up)
    pl.camera_position = [(look[0] + away * np.cos(el) * np.cos(az), look[1] + away * np.cos(el) * np.sin(az),
                           look[2] + away * np.sin(el)), look, (0, 0, 1)]
    pl.camera.view_angle = 25
pl.enable_anti_aliasing("ssaa")
pl.screenshot(a.out)
print("wrote", a.out)
