"""Draw renders/fidget.png: the fidget from the side and from above.

Needs the repo's requirements.txt plus requirements-render.txt. Run from this folder:

    python render.py --stl out/fidget.stl --out renders/fidget.png
"""
import argparse

import pyvista as pv
import trimesh

p = argparse.ArgumentParser()
p.add_argument("--stl", default="out/fidget.stl")
p.add_argument("--out", default="renders/fidget.png")
args = p.parse_args()

parts = sorted(trimesh.load(args.stl).split(only_watertight=False), key=lambda q: -q.volume)
colours = ["#f5b971", "#e8a25a", "#f0c48c", "#d98f45", "#fbd5a5"]
views = [("As printed", [(70, -110, 95), (0, 0, 6), (0, 0, 1)], 1.25, False),
         ("From above", [(0, 0, 200), (0, 0, 7), (0, 1, 0)], 1.35, True)]
pl = pv.Plotter(shape=(1, 2), window_size=(1800, 850), off_screen=True, border=False)
for c, (title, cam, zoom, flat) in enumerate(views):
    pl.subplot(0, c)
    pl.set_background("white")
    for i, part in enumerate(parts):
        pl.add_mesh(pv.wrap(part), color=colours[i % len(colours)], specular=0.3, ambient=0.25)
    pl.add_text(title, font_size=11, color="black", position="upper_edge")
    pl.camera_position = cam
    if flat:
        pl.enable_parallel_projection()
        pl.reset_camera()
    pl.camera.zoom(zoom)
pl.screenshot(args.out)
print("wrote", args.out)
