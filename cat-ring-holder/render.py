"""Draw renders/cat-ring-holder.png: the cat in its printed colours from two sides, with two rings.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder:

    python render.py --plate mint-tray --out renders/cat-ring-holder.png
"""
import argparse

import numpy as np
import pyvista as pv
import trimesh

from build import TAIL, curve
from colour_plate import FILAMENTS, LOOKS, pieces

p = argparse.ArgumentParser()
p.add_argument("--plate", choices=LOOKS, default="mint-tray")
p.add_argument("--out", default="renders/cat-ring-holder.png")
p.add_argument("--grid", type=float, default=.35, help="grid spacing in mm, as in build.py")
a = p.parse_args()

tail = curve(TAIL)


def ring(z, bore=17.3, r=1.25):
    """A US size 7 band (17.3 mm inside) lying on the tail with its middle at height z."""
    i = int(np.argmin(np.abs(tail[:, 2] - z)))
    along = tail[i + 1] - tail[i - 1]
    along = along / np.linalg.norm(along) + [.10, .22, 0]
    m = trimesh.creation.torus(major_radius=bore / 2 + r, minor_radius=r, major_sections=96, minor_sections=24)
    m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], along / np.linalg.norm(along)))
    m.apply_translation(tail[i] + [0, -2, 0])
    return m


parts = pieces(a.plate, a.grid)
pl = pv.Plotter(shape=(1, 2), window_size=(1800, 1000), off_screen=True, border=False)
for c, azimuth in enumerate((-58, 28)):
    pl.subplot(0, c)
    pl.set_background("#d9d5ce")
    for colour, m in parts.items():
        silk = "Silk" in FILAMENTS[colour][0]
        pl.add_mesh(pv.wrap(m).compute_normals(split_vertices=True, feature_angle=50),
                    color=FILAMENTS[colour][1], smooth_shading=True, ambient=.25, diffuse=.75,
                    specular=.5 if silk else .06, specular_power=18)
    for z, metal in ((24, "#d4a94a"), (28, "#c8ccd2")):
        pl.add_mesh(pv.wrap(ring(z)), color=metal, smooth_shading=True, specular=.8)
    az, el, r = np.radians(azimuth), np.radians(25), 262
    pl.camera_position = [(r * np.cos(el) * np.cos(az), r * np.cos(el) * np.sin(az), 38 + r * np.sin(el)),
                          (0, 0, 38), (0, 0, 1)]
    pl.camera.view_angle = 25
pl.enable_anti_aliasing("ssaa")
pl.screenshot(a.out)
print("wrote", a.out)
