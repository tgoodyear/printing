"""Build the cat ring holder: a sitting cat in a dish, with an upright tail that holds rings.

The cat is modelled as a signed distance field on a grid (negative inside, in mm), so its body
parts can be blended into each other, and turned into a mesh with marching cubes. z is up and
the cat faces -y. Run from this folder:

    python build.py --out-dir out

That writes cat-ring-holder.stl, the whole cat in one piece. colour_plate.py cuts the same field
into one mesh per colour, with the regions from fields().

The smooth union and the ellipsoid's distance follow Inigo Quilez's articles
(iquilezles.org/articles/smin and iquilezles.org/articles/distfunctions).
"""
import argparse
import sys
from pathlib import Path

import manifold3d
import numpy as np
import trimesh
from scipy import ndimage
from skimage.measure import marching_cubes

HEIGHT = 90      # top of the grid; the cat is about 84 mm tall
RADIUS = 46      # the dish's rim, before its edge is rounded
# The tail's centre line, from inside the body to the tip.
TAIL = [(0, 14, 7), (0, 27, 14), (0, 31.5, 30), (0, 29.5, 50), (0, 29, 66), (0, 33, 79)]


# Shapes: each gives its distance field over the grid P = (x, y, z).

def grid(lo, hi, h):
    axes = [np.arange(a, b + h, h, dtype=np.float32) for a, b in zip(lo, hi)]
    return np.meshgrid(*axes, indexing="ij")


def ellipsoid(P, centre, radii):
    q = [(p - c) / r for p, c, r in zip(P, centre, radii)]
    k0 = np.sqrt(sum(v * v for v in q))
    k1 = np.sqrt(sum((v / r) ** 2 for v, r in zip(q, radii)))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def cone(P, a, b, ra, rb):
    """A round-ended cone from a (radius ra) to b (radius rb)."""
    a, b = [float(v) for v in a], [float(v) for v in b]   # plain floats keep the grid in float32
    d = [q - p for p, q in zip(a, b)]
    t = np.clip(sum((p - x) * y for p, x, y in zip(P, a, d)) / sum(v * v for v in d), 0, 1)
    return np.sqrt(sum((p - (x + t * y)) ** 2 for p, x, y in zip(P, a, d))) - (ra + (rb - ra) * t)


def tube(P, pts, r0, r1):
    n = len(pts) - 1
    at = lambda i: r0 + (r1 - r0) * i / n
    out = cone(P, pts[0], pts[1], at(0), at(1))
    for i in range(1, n):
        out = np.minimum(out, cone(P, pts[i], pts[i + 1], at(i), at(i + 1)))
    return out


def curve(ctrl, n=60):
    """Points on a Catmull-Rom curve through the control points."""
    C = np.array(ctrl, float)
    C = np.vstack([2 * C[0] - C[1], C, 2 * C[-1] - C[-2]])
    out = []
    for i in range(1, len(C) - 2):
        p0, p1, p2, p3 = C[i - 1:i + 3]
        for t in np.linspace(0, 1, n // (len(C) - 3), endpoint=False):
            out.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                             + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return np.array(out + [C[-2]])


def join(a, b, k):
    """Union with the seam blended over about k mm."""
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def cut(a, b, k):
    """Intersection with the edge rounded over about k mm."""
    return -join(-a, -b, k)


# The cat.

def ears(P, centre, dx, w, h, hollows, thick=3.2, lean=.2):
    """Two rounded triangular ears, and a smaller triangle pressed into the front of each, once
    per depth in `hollows`. The base corners stay inside the head, so there's no ledge under them."""
    x, y, z = centre
    v = P[2] - z
    f = float(h / np.hypot(w, h))
    front = P[1] - y
    half = thick * (1.15 - .55 * np.clip(v / h, 0, 1))
    solid, pressed = [], [[] for _ in hollows]
    for s in (-1, 1):
        u = s * (P[0] - x) - dx - lean * np.maximum(v, 0)
        side = (np.abs(u) - w * (1 - np.maximum(v, 0) / h)) * f
        solid.append(cut(np.maximum(side, -v - 7) + 1.4, np.abs(front) - half + 1.4, 2.4) - 1.0)
        for out, depth in zip(pressed, hollows):
            out.append(np.maximum(np.maximum(side + 2.3, front + half - depth), 6.2 - v))
    return np.minimum(*solid), [np.minimum(*q) for q in pressed]


def face(P, centre, radii, dx=7, w=3.6, drop=2.1, depth=1.0, up=1):
    """Two closed eyes, `depth` mm into the face, and a small nose."""
    x, y, z = P
    lids = []
    for s in (-1, 1):
        u = (x - centre[0] - s * dx) / w
        line = np.abs(z - (centre[2] + up - drop * (1 - u * u))) * .8 - .5
        lids.append(np.maximum(line, (np.abs(u) - 1) * w))
    front = np.maximum(y - centre[1], -(ellipsoid(P, centre, radii) + depth))
    nose = ellipsoid(P, (centre[0], centre[1] - radii[1] * .965, centre[2] + up - 2.9), (1.8, 1.1, 1.2))
    return np.maximum(np.minimum(*lids), front), nose


def dish(P, radius, h=9, floor=2.6, wall=2.6):
    r, z = np.hypot(P[0], P[1]), P[2]
    side = lambda inset: r - (radius - inset - np.maximum(h - z, 0) * .75)
    outer = cut(side(0), z - h, 1.6)
    inner = cut(side(wall), floor - z, 3.0)
    return cut(outer, -inner, 1.2)


def fields(h, radius=RADIUS):
    """The grid, its corner, the whole cat, and the regions that can have a colour of their own.

    The eyes are a region only, not a groove: in one colour they don't show."""
    side = max(radius, RADIUS) + 2      # a smaller dish leaves the cat and its tail the same size
    lo = (-side, -side, -1.0)
    P = grid(lo, (side, side, HEIGHT), h)
    x, y, z = P
    head, head_r = (0, -6, 43), (17, 14, 13)

    body = join(ellipsoid(P, (0, 1, 9), (20.5, 20, 20)), ellipsoid(P, (0, -3, 24), (14.5, 13.5, 17)), 10)
    body = join(body, ellipsoid(P, head, head_r), 8)
    paws = []
    for s in (-1, 1):
        paws.append(ellipsoid(P, (s * 6.2, -19, 4), (5.2, 7.5, 5.0)))
        body = join(body, paws[-1], 2.5)
        body = join(body, ellipsoid(P, (s * 15, -4, 7), (8, 14, 10)), 4)

    # The collar is a raised band round the neck, a little lower in front.
    neck = body
    level = z - 31.2 - .10 * (y + 4)
    collar = cut(neck - 1.1, np.maximum(np.abs(level) - 1.7, -level - 1.7 + .9 * np.maximum(neck, 0)), .8)
    collar = np.maximum(collar, y - 18)
    bell = np.sqrt(x ** 2 + (y + 18.3) ** 2 + (z - 28.6) ** 2) - 3.0

    ear, (hollow, lining) = ears(P, (0, -5.5, 49), 8.4, 6.6, 15.5, hollows=(.8, 2.0))
    body = np.maximum(join(body, ear, 2.0), -hollow)
    body = join(body, tube(P, curve(TAIL), 6.2, 4.7), 5)
    body = join(join(body, collar, .6), bell, .1)
    eyes, nose = face(P, head, head_r)
    body = np.minimum(body, nose)
    whole = np.maximum(join(body, dish(P, radius), 1.6), -z)

    stripe = lambda a, b: np.maximum(np.abs(z - (a + b) / 2) - (b - a) / 2, 20 - y)
    regions = {
        "bell": bell - .05,
        "collar": np.maximum(np.maximum(neck - 1.2, -(neck + 1.0)), np.maximum(np.abs(level) - 1.75, y - 18)),
        "eyes": eyes,
        "nose": ellipsoid(P, (0, head[1] - head_r[1] * .93, head[2] - 1.9), (1.95, 2.6, 1.35)),
        "ears": np.maximum(lining, -hollow - .02),
        "paws": np.maximum(np.minimum(*paws) - .5, y + 14),
        "tail 1": stripe(76, 95),   # the tip, then three stripes down from it
        "tail 2": stripe(71, 76),
        "tail 3": stripe(66, 71),
        "tail 4": stripe(61, 66),
        "dish": np.maximum(-np.maximum(body, 2.6 - z), z - 9.8),
    }
    return P, lo, whole, regions


def mesh(d, h, lo):
    d = np.where(np.abs(d) < 2e-3, 2e-3, d)   # a value of zero on a grid point leaves a pinched mesh
    d = np.pad(d, 1, constant_values=5.0)
    v, f, _, _ = marching_cubes(d, 0, spacing=(h,) * 3)
    m = trimesh.Trimesh(v + np.array(lo) - h, f[:, ::-1])
    if m.volume < 0:
        m.invert()
    return m


def simplify(m, tolerance):
    """Fewer triangles, with the surface moved by at most `tolerance` mm."""
    s = manifold3d.Manifold(manifold3d.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32)))
    if s.status() != manifold3d.Error.NoError:
        sys.exit(f"the mesh isn't a clean solid: {s.status()}")
    out = s.simplify(tolerance).to_mesh()
    return trimesh.Trimesh(out.vert_properties[:, :3], out.tri_verts)


def check(P, whole, m, h):
    """Stop unless the cat is one solid that prints without supports and stands up."""
    if not m.is_watertight or len(m.split(only_watertight=False)) != 1:
        sys.exit("the cat isn't one watertight piece")
    # Every island in a grid layer has to rest on something in the layer below it.
    solid, z = whole < 0, P[2][0, 0]
    first = int(np.argmax(solid.any(axis=(0, 1))))
    for k in range(first + 1, solid.shape[2]):
        islands, n = ndimage.label(solid[:, :, k])
        resting = set(np.unique(islands[solid[:, :, k - 1]]))
        loose = [i for i in range(1, n + 1) if i not in resting]
        if loose:
            sys.exit(f"{len(loose)} part(s) start in mid-air at z = {z[k]:.1f} mm")
    steep = (m.face_normals[:, 2] < -np.sin(np.radians(55))) & (m.triangles_center[:, 2] > .4)
    area = m.area_faces[steep].sum()
    if area > 60:
        sys.exit(f"{area:.0f} mm2 leans out more than 55 degrees from vertical; it would need supports")
    foot = np.abs(m.vertices[m.vertices[:, 2] < .1][:, :2]).max()
    off = np.hypot(*m.center_mass[:2])
    if off > foot / 2:
        sys.exit(f"the weight is {off:.0f} mm off centre on a foot {foot:.0f} mm in radius; it could tip over")
    print(f"size {np.round(m.extents, 1)} mm, foot radius {foot:.0f} mm, weight {off:.1f} mm off centre, "
          f"{area:.0f} mm2 steeper than 55 degrees")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", default="out")
    p.add_argument("--radius", type=float, default=RADIUS, help="radius of the dish in mm")
    p.add_argument("--grid", type=float, default=.35, help="grid spacing in mm; smaller is smoother and slower")
    p.add_argument("--tolerance", type=float, default=.02, help="how far simplifying may move the surface, in mm")
    a = p.parse_args()
    P, lo, whole, _ = fields(a.grid, a.radius)
    m = simplify(mesh(whole, a.grid, lo), a.tolerance)
    check(P, whole, m, a.grid)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m.export(out / "cat-ring-holder.stl")
    print(f"wrote {out / 'cat-ring-holder.stl'}: {len(m.faces)} triangles, {m.volume / 1000:.1f} cm3")
