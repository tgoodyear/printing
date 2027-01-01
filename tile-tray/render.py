"""Draw renders/tile-tray.png: a tray with tiles in it, and three stacked.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder, after build.py:

    python render.py --out renders/tile-tray.png
"""
import argparse
import sys

import numpy as np
import pyvista as pv
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--stl", default="out/tray.stl")
p.add_argument("--out", default="renders/tile-tray.png")
p.add_argument("--thick", type=float, default=6.0, help="thickness of a tile")
a = p.parse_args()

sys.argv = ["build.py", "--out-dir", "out"]     # for its tile layout; nothing is written
import build  # noqa: E402

COLOURS = "#2f9e6e", "#e0457b", "#3d7fd9", "#d9482b", "#8a4fc9", "#f08a24", "#35b5c4"
tray = trimesh.load(a.stl)


def tiles(counts):
    parts = []
    for (name, shape), n, first in zip(build.TILES.items(), counts, range(9)):
        for i in range(n):
            t = build.grow(build.flat(shape), -.3).extrude(a.thick - .4)
            t = t.translate((-build.S / 2, -build.S / 2, build.a.floor + .05 + i * a.thick)).to_mesh()
            parts.append((trimesh.Trimesh(t.vert_properties[:, :3], t.tri_verts), COLOURS[(first + n - 1 - i) % 7], .6))
    return parts


stack = []
for i, colour in enumerate(("#2456c9", "#e23b2e", "#f5cf1d")):
    m = tray.copy()
    m.apply_translation((0, 0, i * build.H))
    stack.append((m, colour, .2))
views = [([(tray, "#f5cf1d", .2)] + tiles((7, 9, 8, 6, 9, 7, 8)), (-84, 56), 720, (0, -6, 20)),
         (stack, (-50, 24), 860, (0, 0, 95))]

pl = pv.Plotter(shape=(1, 2), window_size=(2400, 1200), off_screen=True, border=False)
for c, (parts, (azimuth, up), away, look) in enumerate(views):
    pl.subplot(0, c)
    pl.set_background("#eceae6")
    for m, colour, shine in parts:
        pl.add_mesh(pv.wrap(m).compute_normals(split_vertices=True, feature_angle=30), color=colour,
                    smooth_shading=True, ambient=.45, diffuse=.6, specular=shine, specular_power=18)
    az, el = np.radians(azimuth), np.radians(up)
    pl.camera_position = [(look[0] + away * np.cos(el) * np.cos(az), look[1] + away * np.cos(el) * np.sin(az),
                           look[2] + away * np.sin(el)), look, (0, 0, 1)]
    pl.camera.view_angle = 27
pl.enable_anti_aliasing("ssaa")
pl.screenshot(a.out)
print("wrote", a.out)
