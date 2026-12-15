"""Draw the roller pictures in renders/.

  section.png  v4 cut along its axis, fitted and squeezed for fitting
  compare.png  v3 (from git history) and v4 side by side, outside and cut in half

Needs the repo's requirements.txt plus requirements-render.txt (both at the repo root). Run from this folder:

    python render.py --out-dir renders
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="renders")
p.add_argument("--v3-commit", default="brass-stand-roller-v3", help="tag or commit holding the v3 build.py")
args = p.parse_args()


def load(src, cut):
    """Run a build.py up to its output step, with its default flags, and return its names."""
    ns = {"__name__": "roller"}
    argv, sys.argv = sys.argv, ["build.py"]
    try:
        exec(src.split(cut)[0], ns)
    finally:
        sys.argv = argv
    return ns


v4 = load((HERE / "build.py").read_text(), 'if __name__ == "__main__"')
v3_src = subprocess.check_output(["git", "-C", str(HERE), "show", f"{args.v3_commit}:brass-stand-roller/build.py"],
                                 text=True)
v3 = load(v3_src, "\nout = Path")
out = Path(args.out_dir)
out.mkdir(parents=True, exist_ok=True)


def section(path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    a, L = v4["a"], v4["L_relaxed"]
    fig, axs = plt.subplots(2, 1, figsize=(13, 7.2))
    cases = [(axs[0], a.preload, f"Fitted between arm tips {a.gap:.0f} mm apart (squeezed {a.preload:.0f} mm)"),
             (axs[1], a.travel, f"Fitting: left pin in its hole, squeezed {a.travel:.0f} mm; the right pin clears "
                                f"its arm by {a.gap - (L - a.travel + a.pin_len):.0f} mm")]
    for ax, s, title in cases:
        for x0, x1 in [(-30, 0), (a.gap, a.gap + 30)]:
            ax.add_patch(Rectangle((x0, -6.5), x1 - x0, 13, fc="#d9b44a", alpha=0.45, ec="none"))
            ax.add_patch(Rectangle((x0, -4.4), x1 - x0, 8.8, fc="white", alpha=0.7, ec="none"))
        parts = [(v4["body"](), "#9ecae1", "body"), (v4["cap"](), "#fdae6b", "cap"),
                 (v4["plunger"]().rotate((180, 0, 0)).translate((0, 0, L - s)), "#a1d99b", "plunger")]
        for m, col, lab in parts:
            for i, poly in enumerate(m.rotate((90, 0, 0)).slice(0).to_polygons()):
                ax.add_patch(Polygon([(-y, x) for x, y in poly], closed=True, fc=col, ec="k", lw=0.4,
                                     label=lab if i == 0 else None))
        d = v4["diag"]
        z0, z1 = v4["END"] + d, L - s - (v4["SOLID"] + d)
        ax.add_patch(Rectangle((z0, -v4["SPRING_W"] / 2), z1 - z0, v4["SPRING_W"], fc="none", ec="m", hatch="////",
                               lw=0.6, label="spring"))
        ax.set_xlim(-25, a.gap + 25)
        ax.set_ylim(-21, 21)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("mm")
    axs[0].legend(loc="upper center", fontsize=8, ncol=4)
    plt.tight_layout()
    plt.savefig(path, dpi=110)


def compare(path):
    import pyvista as pv
    from manifold3d import Manifold

    def to_pv(m):
        g = m.to_mesh()
        f = np.asarray(g.tri_verts)
        return pv.PolyData(np.asarray(g.vert_properties)[:, :3], np.hstack([np.full((len(f), 1), 3), f]).ravel())

    def spring_at(ns, free, z0, z1):
        """The spring along the axis, squeezed to fill z0..z1."""
        m = ns["spring"](free).translate((0, 0, -ns["SPRING_T"] / 2)).rotate((0, -90, 0))
        lo, hi = m.bounding_box()[2], m.bounding_box()[5]
        return m.translate((0, 0, -lo)).scale((1, 1, (z1 - z0) / (hi - lo))).translate((0, 0, z0))

    def assembly(ns, version):
        a, L = ns["a"], ns["L_relaxed"]
        s = a.preload
        parts = [(ns["body"](), "#7fb3d5", "body")]
        if version == 4:
            parts.append((ns["cap"](), "#f0a04b", "cap"))
        parts.append((ns["plunger"]().rotate((180, 0, 0)).translate((0, 0, L - s)), "#82c785", "plunger"))
        if version == 3:
            free = round((ns["B"] - ns["LIP"] - ns["HEAD_LEN"]) - ns["END"] + 3, 1)
            z0, z1 = ns["END"], L - s - ns["Ls"]
        else:
            free, d = ns["spring_free"], ns["diag"]
            z0, z1 = ns["END"] + d, L - s - (ns["SOLID"] + d)
        parts.append((spring_at(ns, free, z0, z1), "#c77dbb", "spring"))
        arm = Manifold.cylinder(18, 6.5, 6.5, 64) - Manifold.cylinder(20, 4.4, 4.4, 64).translate((0, 0, -1))
        parts += [(arm.translate((0, 0, -18)), "#c9a23a", "arm"), (arm.translate((0, 0, a.gap)), "#c9a23a", "arm")]
        return [(to_pv(m).rotate_y(90, point=(0, 0, 0), inplace=False), col, name) for m, col, name in parts]

    titles = {
        (0, 0): f"v3: {v3['OD']:.0f} mm body, snap-finger plunger",
        (0, 1): f"v4: {v4['OD']:.0f} mm body, telescoping plunger, screw-on cap",
        (1, 0): "v3 cut in half",
        (1, 1): "v4 cut in half",
    }
    pl = pv.Plotter(shape=(2, 2), window_size=(2000, 1100), off_screen=True, border=False)
    for c, parts in enumerate([assembly(v3, 3), assembly(v4, 4)]):
        for r in range(2):
            pl.subplot(r, c)
            pl.set_background("white")
            for mesh, col, name in parts:
                if r == 0 and name == "spring":
                    continue  # hidden inside the body
                if r == 1:
                    mesh = mesh.clip_closed_surface(normal=(0, -1, 0), origin=(0, 0, 0))
                pl.add_mesh(mesh, color=col, specular=0.3, ambient=0.25)
            pl.add_text(titles[(r, c)], font_size=11, color="black", position="upper_edge")
            pl.camera_position = [(61, 260, 120), (60, 0, 0), (0, 0, 1)]
            pl.camera.zoom(1.3)
    pl.link_views()
    pl.screenshot(path)


section(out / "section.png")
compare(out / "compare.png")
print(f"wrote {out / 'section.png'} and {out / 'compare.png'}")
