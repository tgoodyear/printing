"""Make the unicorn piggy bank's screw-in bottom cap fit, from your own download of the model.

The model is 3D4pets' "Unicorn Piggy Banks Collection" on MakerWorld (model 2961050), under
MakerWorld's Standard Digital File License, so its files aren't in this repository. Download
the 3MF from MakerWorld and point --source at it.

As downloaded, the cap (scaled to 80% in the project to match the bank) has the right thread
pitch and hand, but two things stop it fitting:

- The threads have no clearance: at nominal size the cap and the bank already touch. A
  printed hole comes out a little small and a printed outside a little large, so it binds.
- A ledge inside the opening stops the cap about 0.8 mm before it is flush, so the bank
  stands on the cap and rocks.

This script shrinks the cap's diameter to give the thread --clearance per side, leaving the
pitch alone, then finds how deep the cap goes before it hits the ledge and trims its outer
(grip-slot) face so it ends --recess below the base. It checks the result by screwing the cap
in: at every depth along the way there must be a turn of the cap where it clears the bank.

Writes <out-dir>/bank.stl and <out-dir>/lid.stl, both placed on the bed as printed, and
with --plot a cut through the seated cap before and after.

    python unicorn-piggy-bank/fix_lid.py --source ~/Downloads/unicorn.3mf
"""
import argparse
import re
import sys
import zipfile
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh

here = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("--source", required=True, help="the 3MF downloaded from MakerWorld")
p.add_argument("--out-dir", default=str(here / "out"))
p.add_argument("--clearance", type=float, default=0.3,
               help="radial thread clearance to add, mm per side")
p.add_argument("--recess", type=float, default=0.05,
               help="how far the seated cap's outer face sits inside the base, mm")
p.add_argument("--plot", help="write a cut through the seated cap, before and after, to this PNG")
a = p.parse_args()

STEP_DEG = 2  # rotations tried at each depth
CLEAR = 0.05  # mm^3 of overlap still counted as clear (mesh faceting)


def load(path):
    """Each build item of the 3MF as a trimesh, with its component and item transforms applied."""
    z = zipfile.ZipFile(path)
    main = z.read("3D/3dmodel.model").decode()

    def mat(s):
        v = list(map(float, s.split()))
        m = np.eye(4)
        m[:3, :3] = np.array(v[:9]).reshape(3, 3).T
        m[:3, 3] = v[9:]
        return m

    def mesh(part):
        t = z.read(part.lstrip("/")).decode()
        v = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', t), float)
        f = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', t), int)
        return trimesh.Trimesh(v, f)

    objects = {}
    for oid, body in re.findall(r'<object id="(\d+)"[^>]*>(.*?)</object>', main, re.S):
        c = re.search(r'p:path="([^"]+)" objectid="\d+"[^>]*transform="([^"]+)"', body)
        if c:
            objects[oid] = (c.group(1), mat(c.group(2)))
    items = []
    for oid, tr in re.findall(r'<item objectid="(\d+)"[^>]*transform="([^"]+)"', main):
        part, comp = objects[oid]
        m = mesh(part)
        m.apply_transform(mat(tr) @ comp)
        m.apply_translation([0, 0, -m.bounds[0, 2]])
        items.append(m)
    if len(items) != 2:
        sys.exit(f"expected two parts (bank and cap) in {path}, found {len(items)}")
    return sorted(items, key=lambda m: m.volume)  # cap, bank


def man(t):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                               tri_verts=np.asarray(t.faces, np.uint32)))


def tri(m):
    g = m.to_mesh()
    t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)
    t.merge_vertices()
    return t


lid, bank = load(a.source)
H = lid.bounds[1, 2]
lid.apply_translation(np.r_[-lid.bounds.mean(0)[:2], 0])
r_crest = np.hypot(*lid.vertices[:, :2].T).max()

# The opening: the hole in the bank's base nearest the cap's size, centred on the origin.
holes = []
for loop in bank.section(plane_origin=[0, 0, 0.1], plane_normal=[0, 0, 1]).discrete:
    xy = np.asarray(loop)[:, :2]
    x, y = xy[:-1].T
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cross = x * y1 - x1 * y
    c = np.array([((x + x1) * cross).sum(), ((y + y1) * cross).sum()]) / (3 * cross.sum())  # area centroid
    holes.append((abs(np.hypot(*(xy - c).T).mean() - r_crest), c))
centre = min(holes, key=lambda h: h[0])[1]
bank.apply_translation(np.r_[-centre, 0])
B = man(bank) ^ m3.Manifold.cylinder(H + 10, r_crest + 10, r_crest + 10, 128).translate((0, 0, -1))


def in_use(cap):
    """The cap turned over, grip face out: its first-layer face leads into the bank."""
    c = cap.copy()
    h = c.bounds[1, 2]
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    c.apply_translation([0, 0, h])
    return man(c), h


def best_turn(cap_m, h, depth):
    """(overlap mm^3, turn deg) for the turn that clears best with the leading face at depth."""
    at = cap_m.translate((0, 0, depth - h))
    return min(((at.rotate((0, 0, float(t))) ^ B).volume(), t) for t in range(0, 360, STEP_DEG))


def seat(cap_m, h, tol=CLEAR):
    """How deep the leading face goes before the cap can't turn clear, to 0.01 mm.

    tol is the overlap allowed; the downloaded cap already rubs along its whole thread, so it is
    measured with a looser tol that only the ledge exceeds.
    """
    d = h - 3.0
    for step in (0.1, 0.01):
        while best_turn(cap_m, h, d + step)[0] <= tol:
            d += step
    return d


s = 1 - a.clearance / r_crest
cap = man(lid).scale((s, s, 1))
loose = tri(cap)
depth = seat(*in_use(loose))
height = min(H, depth - a.recess)
fixed = tri(cap ^ m3.Manifold.cube((4 * r_crest, 4 * r_crest, height)).translate((-2 * r_crest, -2 * r_crest, 0)))
print(f"cap: diameter {2 * r_crest:.2f} -> {2 * r_crest * s:.2f} mm, height {H:.2f} -> {height:.2f} mm")

old_m, old_h = in_use(lid)
old_seat = seat(old_m, old_h, tol=2.0)
print(f"as downloaded: threads overlap {best_turn(old_m, old_h, old_h - 3.0)[0]:.2f} mm^3 at best; "
      f"stops {old_h - old_seat:.2f} mm outside the base")

cap_m, h = in_use(fixed)
worst = max(best_turn(cap_m, h, d)[0] for d in np.arange(1.0, h + 1e-6, 0.25))
seated, turn = best_turn(cap_m, h, h + a.recess)
print(f"fixed: worst overlap screwing in {worst:.2f} mm^3, seated {a.recess:.2f} mm inside the base "
      f"with overlap {seated:.2f} mm^3")
if worst > CLEAR or seated > CLEAR:
    sys.exit("the fixed cap still binds")

out = Path(a.out_dir)
out.mkdir(parents=True, exist_ok=True)
bank.apply_translation(np.r_[-bank.bounds[0, :2], 0])
bank.export(out / "bank.stl")
fixed.export(out / "lid.stl")
print(f"wrote {out / 'bank.stl'} and {out / 'lid.stl'}")

if a.plot:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cut_bank = tri(B)  # the bank's base, centred on the opening
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2))
    for ax, (m, hh, d, title) in zip(axes, [
            (old_m, old_h, old_seat, f"As downloaded: stops {old_h - old_seat:.2f} mm outside the base"),
            (cap_m, h, h + a.recess, f"Fixed: {a.clearance:g} mm thread clearance, seats inside the base")]):
        t = best_turn(m, hh, d)[1]
        placed = tri(m.translate((0, 0, d - hh)).rotate((0, 0, float(t))))
        for part, colour in [(cut_bank, "#bbbbbb"), (placed, "#7B4BC4")]:
            for loop in part.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0]).discrete:
                loop = np.asarray(loop)
                ax.fill(loop[:, 0], loop[:, 2], color=colour, alpha=0.85, lw=0)
        ax.axhline(0, color="k", lw=0.8, ls="--")
        ax.set_xlim(r_crest - 12, r_crest + 8)
        ax.set_ylim(-2, H + 4)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("radius (mm)")
        ax.set_ylabel("height above the table (mm)")
    plt.tight_layout()
    plt.savefig(a.plot, dpi=130)
    print(f"wrote {a.plot}")
