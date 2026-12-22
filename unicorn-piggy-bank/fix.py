"""Fix the unicorn piggy bank's bottom cap and sharp edges, from your own download of the model.

The model is 3D4pets' "Unicorn Piggy Banks Collection" on MakerWorld (model 2961050), under
MakerWorld's Standard Digital File License, so its files aren't in this repository. Download
the 3MF from MakerWorld and point --source at it.

As downloaded, the cap (scaled to 80% in the project to match the bank) has the right thread
pitch and hand, but two things stop it fitting:

- The threads have no clearance: at nominal size the cap and the bank already touch. A
  printed hole comes out a little small and a printed outside a little large, so it binds.
- A ledge inside the opening stops the cap about 0.75 mm before it is flush, so the bank
  stands on the cap and rocks.

This script shrinks the cap's diameter to give the thread --clearance per side, leaving the
pitch alone, then finds how deep the cap goes before it hits the ledge and trims its outer
(grip-slot) face so it ends --recess below the base. It checks the result by screwing the cap
in: at every depth along the way there must be a turn of the cap where it clears the bank.

The bank needs supports outside, but the designer's reply to a review says supports left in
the thread grooves stop the cap going in, and supports from the build plate also grow up
through the opening into the hollow. So this also writes a support blocker covering the
opening and the hollow, for slice.py to attach to the bank.

Reviews also say the bottom edge is sharp enough to cut a hand and the eyelashes stick out in
sharp points. The script rounds both with a morphological opening: it shrinks the solid by
--base-radius or --lash-radius, grows it back by the same amount, and cuts away what that
removed. That rounds edges and thin tips to that radius, each round meeting the faces beside
it within about 10 degrees of tangent, and leaves smooth surfaces where they were. It works on
a voxel grid (one upward ray per column says which cubes are inside) with exact distances to
the mesh near the surface. The base is rounded below --base-height, clear of the opening so the
thread is untouched. The lashes are found as the two biggest patches of the mesh thinner than
1.2 mm; the cut is full within 1 mm of them. At the edge of each rounded area the cut fades
out over two radii.

Writes <out-dir>/bank.stl, lid.stl and bank-support-blocker.stl, placed on the bed as
printed. --plot-dir writes lid-section.png, a cut through the seated cap before and after, and
rounded.png, the lashes and base before and after (needs requirements-render.txt).

It needs a few GB of memory and about 10 minutes on 24 cores, most of it the screw-in check.

    python unicorn-piggy-bank/fix.py --source ~/Downloads/unicorn.3mf
"""
import argparse
import re
import sys
import zipfile
from pathlib import Path

import igl
import manifold3d as m3
import numpy as np
import trimesh
from scipy import ndimage
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skimage import measure

here = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("--source", required=True, help="the 3MF downloaded from MakerWorld")
p.add_argument("--out-dir", default=str(here / "out"))
p.add_argument("--clearance", type=float, default=0.3,
               help="radial thread clearance to add, mm per side")
p.add_argument("--recess", type=float, default=0.05,
               help="how far the seated cap's outer face sits inside the base, mm")
p.add_argument("--base-radius", type=float, default=1.0,
               help="radius to round the bottom edge and thin hair tips to, mm (0 to skip)")
p.add_argument("--base-height", type=float, default=10.0,
               help="how far up from the table the base rounding reaches, mm")
p.add_argument("--lash-radius", type=float, default=0.5,
               help="radius to round the eyelashes to, mm (0 to skip)")
p.add_argument("--plot-dir", help="folder to write lid-section.png and rounded.png to")
a = p.parse_args()

STEP_DEG = 2  # rotations tried at each depth
CLEAR = 0.05  # mm^3 of overlap still counted as clear (mesh faceting)
BLOCKER = 2.5  # how far the support blocker reaches past the thread, mm
KEEP = BLOCKER + 0.7  # base rounding stays this far outside the thread crest, mm
THIN = 1.2  # mm: thinner than this counts as a lash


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


def voxels(t, lo, hi, h):
    """Occupancy of t on a grid of cubes of side h over [lo, hi): one upward ray per column,
    filled between pairs of hits."""
    xs, ys, zs = (np.arange(lo[i] + h / 2, hi[i], h) for i in range(3))
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    # small offsets keep the rays off mesh edges and vertices
    o = np.c_[X.ravel() + 1.234e-4, Y.ravel() + 2.345e-4, np.full(X.size, t.bounds[0, 2] - 1.0)]
    loc, ray, _ = t.ray.intersects_location(o, np.tile([0, 0, 1.0], (len(o), 1)), multiple_hits=True)
    order = np.lexsort((loc[:, 2], ray))
    ray, zh = ray[order], loc[order, 2]
    first = np.searchsorted(ray, np.arange(len(o)))
    last = np.searchsorted(ray, np.arange(len(o)), side="right")
    occ = np.zeros((len(xs), len(ys), len(zs)), bool)
    odd = []
    for i in np.where(last > first)[0]:
        z = zh[first[i]:last[i]]
        z = z[np.r_[True, np.diff(z) > 1e-6]]  # one hit where a ray crosses a shared edge
        if len(z) % 2:
            odd.append(divmod(i, len(ys)))
            continue
        col = occ[i // len(ys), i % len(ys)]
        for z0, z1 in z.reshape(-1, 2):
            col[(zs > z0) & (zs < z1)] = True
    # A ray that grazes the surface can count one crossing too many or too few. Such a column
    # takes the majority of its eight neighbours, so it doesn't leave a pinhole in the solid.
    for a, b in odd:
        around = occ[max(a - 1, 0):a + 2, max(b - 1, 0):b + 2].reshape(-1, len(zs))
        occ[a, b] = around.sum(0) * 2 > len(around) - 1
    if odd:
        print(f"  {len(odd)} columns crossed the surface an odd number of times; filled from their neighbours")
    return occ, xs, ys, zs


def rounding_cut(t, lo, hi, r, h, mask):
    """A solid to subtract from t: what an opening of radius r removes inside [lo, hi), only
    where mask(x, y, z) is true (x, y, z broadcast over the grid), fading out over the last 2r
    inside the mask's edge.

    The grid says which side of the surface each cube is on; distances near the surface are
    measured exactly, to the mesh and then to the shrunk solid's surface. Distances measured
    between filled and empty cubes alone are off by up to a cube, which leaves a round too small
    and meeting the faces beside it at an angle.
    """
    pad = 2 * r + 4 * h
    lo, hi = np.asarray(lo, float) - pad, np.asarray(hi, float) + pad
    occ, xs, ys, zs = voxels(t, lo, hi, h)
    m = np.broadcast_to(mask(xs[:, None, None], ys[None, :, None], zs[None, None, :]), occ.shape)

    def at(idx):
        return np.ascontiguousarray(np.c_[xs[idx[0]], ys[idx[1]], zs[idx[2]]], dtype=float)

    def dist(points, v, f):
        sq, _, _ = igl.point_mesh_squared_distance(points, np.ascontiguousarray(v, dtype=float),
                                                    np.ascontiguousarray(f, dtype=np.int64))
        return np.sqrt(sq).astype(np.float32)

    # Signed distance to the surface, < 0 inside: exact from r + 3h deep to 2h outside, and
    # beyond that only the side matters.
    deep = ndimage.distance_transform_edt(occ, sampling=h) > r + 3 * h
    far = ndimage.distance_transform_edt(~occ, sampling=h) > 2 * h
    d = np.where(occ, -(r + 3 * h), 2 * h).astype(np.float32)
    band = np.nonzero(~deep & ~far)
    d[band] = np.where(occ[band], -1, 1) * dist(at(band), t.vertices, t.faces)
    del deep
    if not (d < -r).any():
        sys.exit(f"nothing within the rounding grid is thicker than {2 * r} mm")
    # The shrunk solid is where d < -r. Its surface, left open where it meets the grid's edge,
    # gives the distance D to it; the opened solid is D <= r.
    v, f, _, _ = measure.marching_cubes(d + r, 0.0, spacing=(h, h, h))
    v += np.array([xs[0], ys[0], zs[0]])
    field = np.full(occ.shape, -r, np.float32)  # > 0 where the opening removes material
    field[far] = 2 * h
    near = np.nonzero(~far & m & (d >= -r))
    field[near] = dist(at(near), v, f) - r
    del far, d
    # A cut lying on a face it should leave alone would skim it in slivers, so the cut stays a
    # tenth of a cube outside the opened solid. Each round then meets the faces beside it within
    # about 10 degrees of tangent.
    field -= 0.1 * h
    # Where the mask ends, the cut fades out over 2r, the new surface rising back to the old,
    # rather than stopping in a step.
    inside = ndimage.distance_transform_edt(m, sampling=h).astype(np.float32)
    field -= 2 * r * np.clip(1 - inside / (2 * r), 0.0, 1.0)
    del inside
    field[~m] = -1.0
    print(f"  grid {occ.shape} at {h} mm: removes about {(occ & (field > 0)).sum() * h ** 3:.1f} mm^3")
    v, f, _, _ = measure.marching_cubes(np.pad(field, 1, constant_values=-1.0), 0.0, spacing=(h, h, h))
    return man(trimesh.Trimesh(v + np.array([xs[0], ys[0], zs[0]]) - h, f[:, ::-1]))


def lashes(t):
    """Faces in each of the two biggest patches thinner than THIN, above the opening."""
    c, n = t.triangles_center, t.face_normals
    k = np.where(c[:, 2] > H + 1)[0]
    start = c[k] - n[k] * 0.01
    hit, ray, _ = t.ray.intersects_location(start, -n[k], multiple_hits=False)
    thick = np.full(len(k), np.inf)
    thick[ray] = np.linalg.norm(hit - start[ray], axis=1)
    pts = c[k[thick < THIN]]
    tree = cKDTree(pts)
    _, label = connected_components(tree.sparse_distance_matrix(tree, 2.0), directed=False)
    sizes = np.bincount(label)
    return [pts[label == i] for i in np.argsort(sizes)[::-1][:2]]


def support_blocker(placed, shift):
    """Where supports must not go: the opening, up through the bank, and the whole hollow.

    Supports from the build plate reach up through the opening into the hollow, which is wider
    than the opening, and fill the thread grooves on the way; neither can be cleaned out well.
    The hollow is the air left once the outside air is flooded in from the grid's edge, with
    the opening plugged and gaps narrower than 6 mm (the coin slot) closed; of what's left, the
    biggest pocket is the hollow, and the rest are crevices in the hair. It is grown 1 mm so the
    blocker covers the inside surface.
    """
    h, pad, gap = 0.5, 8.0, 3.0
    lo, hi = placed.bounds[0] - pad, placed.bounds[1] + pad
    occ, xs, ys, zs = voxels(placed, lo, hi, h)
    x0, y0 = shift[:2]  # the opening's centre, once the bank is placed
    plug = ((np.hypot(xs[:, None, None] - x0, ys[None, :, None] - y0) < r_crest + KEEP)
            & (zs[None, None, :] < H + 0.5))
    solid = occ | plug
    grown = ndimage.distance_transform_edt(~solid, sampling=h) <= gap
    closed = (ndimage.distance_transform_edt(grown, sampling=h) > gap) | solid
    air, _ = ndimage.label(~closed)
    pockets, _ = ndimage.label(~occ & ~plug & (air != air[0, 0, 0]))
    sizes = np.bincount(pockets.ravel())[1:]
    hollow = pockets == np.argmax(sizes) + 1
    print(f"hollow: {hollow.sum() * h ** 3 / 1000:.0f} cm^3")
    cover = ndimage.distance_transform_edt(~hollow, sampling=h) <= 1.0
    v, f, _, _ = measure.marching_cubes(np.pad(cover.astype(np.float32), 1), 0.5, spacing=(h, h, h))
    inside = man(trimesh.Trimesh(v + np.array([xs[0], ys[0], zs[0]]) - h, f[:, ::-1]))
    tube = m3.Manifold.cylinder(placed.bounds[1, 2], r_crest + BLOCKER, r_crest + BLOCKER, 128).translate((x0, y0, 0))
    return tri(inside + tube)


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
    measured with a looser tol that only the ledge exceeds. Exits if the cap goes 3 mm past its
    own height without meeting the ledge, as a cap shrunk past the ledge's edge would.
    """
    d = h - 3.0
    for step in (0.1, 0.01):
        while best_turn(cap_m, h, d + step)[0] <= tol:
            d += step
            if d > h + 3.0:
                sys.exit("the cap passes the ledge without stopping; try a smaller --clearance")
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

original = bank.copy()
rounded = man(bank)
if a.lash_radius:
    for patch in lashes(bank):
        print(f"lashes at {patch.mean(0).round(1)}: {len(patch)} thin faces")
        near = cKDTree(patch)
        # cut fully within 1 mm of the lash, then fade out over 2r; the grid must reach as far,
        # before rounding_cut's own padding
        reach = 1.0 + 2 * a.lash_radius
        rounded -= rounding_cut(bank, patch.min(0) - reach, patch.max(0) + reach, a.lash_radius, 0.06,
                                lambda x, y, z: near.query(np.stack(np.broadcast_arrays(x, y, z), -1).reshape(-1, 3),
                                                           distance_upper_bound=reach)[0].reshape(np.broadcast(x, y, z).shape) < reach)
if a.base_radius:
    keep = r_crest + KEEP
    print("base")
    rounded -= rounding_cut(bank, np.r_[bank.bounds[0, :2], 0.0], np.r_[bank.bounds[1, :2], a.base_height],
                            a.base_radius, 0.15,
                            lambda x, y, z: (z < a.base_height) & (np.hypot(x, y) > keep))
if a.lash_radius or a.base_radius:
    if rounded.status() != m3.Error.NoError:
        sys.exit(f"rounding left a broken mesh: {rounded.status()}")
    near_opening = m3.Manifold.cylinder(H + 2, r_crest + KEEP, r_crest + KEEP, 256).translate((0, 0, -1))
    if ((man(bank) ^ near_opening) - (rounded ^ near_opening)).volume() > 1e-3:
        sys.exit("rounding changed the opening")
    print(f"rounding removed {man(bank).volume() - rounded.volume():.1f} mm^3")
    bank = tri(rounded)

out = Path(a.out_dir)
out.mkdir(parents=True, exist_ok=True)
shift = np.r_[-bank.bounds[0, :2], 0]
bank.apply_translation(shift)
bank.export(out / "bank.stl")
fixed.export(out / "lid.stl")
blocker = support_blocker(bank, shift)
blocker.export(out / "bank-support-blocker.stl")
print(f"wrote bank.stl, lid.stl and bank-support-blocker.stl in {out}")

if a.plot_dir:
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
    plots = Path(a.plot_dir)
    plots.mkdir(parents=True, exist_ok=True)
    plt.savefig(plots / "lid-section.png", dpi=130)

    import pyvista as pv
    pv.OFF_SCREEN = True
    before, after = pv.wrap(original.copy().apply_translation(shift)), pv.wrap(bank)  # bank is placed already
    spots = []
    for patch in (lashes(original) if a.lash_radius else [])[:1]:
        c = patch.mean(0) + shift
        spots.append(("eyelashes", c, np.r_[np.sign(c[0] - bank.bounds.mean(0)[0]), -1.0, 0.2], 40))
    if a.base_radius:
        front = bank.vertices[bank.vertices[:, 2] < 0.5]
        c = front[front[:, 1].argmin()] + [0, 0, 3]
        spots.append(("bottom edge", c, np.r_[0.3, -1.0, 0.25], 55))
    if spots:  # nothing to show with both radii at 0
        view = pv.Plotter(shape=(len(spots), 2), window_size=(1400, 700 * len(spots)))
        for row, (name, c, d, dist) in enumerate(spots):
            for col, (m, when) in enumerate([(before, "as downloaded"), (after, "rounded")]):
                view.subplot(row, col)
                view.add_mesh(m, color="#9b72d4", smooth_shading=True)
                view.camera_position = [tuple(c + d / np.linalg.norm(d) * dist), tuple(c), (0, 0, 1)]
                view.add_text(f"{name}, {when}", font_size=12)
        view.screenshot(str(plots / "rounded.png"))
    print(f"wrote {'lid-section.png and rounded.png' if spots else 'lid-section.png'} in {plots}")
