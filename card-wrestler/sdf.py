"""A small signed-distance modeller: shapes blended into a sampled grid, then meshed.

A Field holds signed distances on a regular grid (negative inside). Each shape
is evaluated only inside its own bounding box, padded by the blend radius, and
merged into the grid with a smooth union (add) or smooth subtraction (cut).
Smooth blends are the polynomial smooth minimum from Inigo Quilez's distance
function articles (iquilezles.org/articles/smin); the round cone and ellipsoid
distances are from the same site (iquilezles.org/articles/distfunctions).

mesh() runs marching cubes on the grid and returns a manifold3d Manifold.
"""
import numpy as np
from manifold3d import Manifold, Mesh
from skimage.measure import marching_cubes

FAR = 1e3


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot(rx=0.0, ry=0.0, rz=0.0):
    """Rotation matrix, degrees, applied x then y then z."""
    cx, sx = np.cos(np.radians(rx)), np.sin(np.radians(rx))
    cy, sy = np.cos(np.radians(ry)), np.sin(np.radians(ry))
    cz, sz = np.cos(np.radians(rz)), np.sin(np.radians(rz))
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


class Shape:
    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, np.array(lo, float), np.array(hi, float)

    def mirror_x(self):
        """This shape and its mirror in x = 0 (the shape must lie on one side)."""
        f = self.f
        lo, hi = self.lo.copy(), self.hi.copy()
        m = max(abs(lo[0]), abs(hi[0]))
        lo[0], hi[0] = -m, m
        return Shape(lambda x, y, z: f(np.abs(x), y, z), lo, hi)

    def __and__(self, other):
        f, g = self.f, other.f
        return Shape(lambda x, y, z: np.maximum(f(x, y, z), g(x, y, z)),
                     np.maximum(self.lo, other.lo), np.minimum(self.hi, other.hi))


def local(x, y, z, c, R):
    dx, dy, dz = x - c[0], y - c[1], z - c[2]
    if R is None:
        return dx, dy, dz
    return (R[0, 0] * dx + R[1, 0] * dy + R[2, 0] * dz,
            R[0, 1] * dx + R[1, 1] * dy + R[2, 1] * dz,
            R[0, 2] * dx + R[1, 2] * dy + R[2, 2] * dz)


def sphere(c, r):
    c = np.array(c, float)
    return Shape(lambda x, y, z: np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) - r, c - r, c + r)


def ellipsoid(c, radii, R=None):
    c, r = np.array(c, float), np.array(radii, float)

    def f(x, y, z):
        px, py, pz = local(x, y, z, c, R)
        k0 = np.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2)
        k1 = np.sqrt((px / r[0] ** 2) ** 2 + (py / r[1] ** 2) ** 2 + (pz / r[2] ** 2) ** 2)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    e = r.max() if R is not None else r
    return Shape(f, c - e, c + e)


def cone(a, b, ra, rb):
    """Round cone: spheres of radius ra at a and rb at b, and the cone that joins them."""
    a, b = np.array(a, float), np.array(b, float)
    ba = b - a
    l2 = float(ba @ ba)
    rr = ra - rb
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def f(x, y, z):
        pax, pay, paz = x - a[0], y - a[1], z - a[2]
        yy = pax * ba[0] + pay * ba[1] + paz * ba[2]
        zz = yy - l2
        qx, qy, qz = pax * l2 - ba[0] * yy, pay * l2 - ba[1] * yy, paz * l2 - ba[2] * yy
        x2 = qx * qx + qy * qy + qz * qz
        y2 = yy * yy * l2
        z2 = zz * zz * l2
        k = np.sign(rr) * rr * rr * x2
        d_b = np.sqrt(x2 + z2) * il2 - rb
        d_a = np.sqrt(x2 + y2) * il2 - ra
        d_s = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + yy * rr) * il2 - ra
        return np.where(np.sign(zz) * a2 * z2 > k, d_b, np.where(np.sign(yy) * a2 * y2 < k, d_a, d_s))
    m = max(ra, rb)
    return Shape(f, np.minimum(a, b) - m, np.maximum(a, b) + m)


def capsule(a, b, r):
    return cone(a, b, r, r)


def chain(points, radii):
    """Round cones joining a run of points."""
    return [cone(points[i], points[i + 1], radii[i], radii[i + 1]) for i in range(len(points) - 1)]


def rbox(c, half, r=0.0, R=None):
    c, h = np.array(c, float), np.array(half, float)

    def f(x, y, z):
        px, py, pz = local(x, y, z, c, R)
        qx, qy, qz = np.abs(px) - h[0] + r, np.abs(py) - h[1] + r, np.abs(pz) - h[2] + r
        out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r
    e = np.linalg.norm(h) if R is not None else h
    return Shape(f, c - e, c + e)


def torus(c, big, small, R=None):
    """Torus round the local z axis."""
    c = np.array(c, float)

    def f(x, y, z):
        px, py, pz = local(x, y, z, c, R)
        return np.sqrt((np.sqrt(px * px + py * py) - big) ** 2 + pz * pz) - small
    e = big + small
    return Shape(f, c - e, c + e)


def ecyl(c, rx, ry, z0, z1, round_=0.0):
    """Upright elliptic cylinder from z0 to z1, edges rounded by round_ (approximate distance)."""
    c = np.array(c, float)
    m = min(rx, ry)

    def f(x, y, z):
        d = (np.sqrt(((x - c[0]) / rx) ** 2 + ((y - c[1]) / ry) ** 2) - 1.0) * m
        dz = np.maximum(z0 - z, z - z1)
        if round_ <= 0:
            return np.maximum(d, dz)
        q0, q1 = d + round_, dz + round_
        return np.sqrt(np.maximum(q0, 0) ** 2 + np.maximum(q1, 0) ** 2) + np.minimum(np.maximum(q0, q1), 0) - round_
    return Shape(f, (c[0] - rx, c[1] - ry, z0), (c[0] + rx, c[1] + ry, z1))


def halfspace(n, offset, lo, hi):
    """Keep n . p <= offset; lo and hi bound where it is applied."""
    n = np.array(n, float) / np.linalg.norm(n)
    return Shape(lambda x, y, z: n[0] * x + n[1] * y + n[2] * z - offset, lo, hi)


def flat(shapes):
    if isinstance(shapes, (list, tuple)):
        for s in shapes:
            yield from flat(s)
    else:
        yield shapes


class Field:
    def __init__(self, lo, hi, h):
        self.lo, self.h = np.array(lo, float), h
        self.n = np.ceil((np.array(hi, float) - self.lo) / h).astype(int) + 1
        self.d = np.full(tuple(self.n), FAR, np.float32)

    def _block(self, lo, hi):
        i0 = np.clip(np.floor((lo - self.lo) / self.h).astype(int), 0, self.n)
        i1 = np.clip(np.ceil((hi - self.lo) / self.h).astype(int) + 1, 0, self.n)
        if np.any(i1 <= i0):
            return None, None
        sl = tuple(slice(a, b) for a, b in zip(i0, i1))
        ax = [self.lo[k] + self.h * np.arange(i0[k], i1[k]) for k in range(3)]
        return sl, (ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :])

    def _apply(self, s, k, op):
        m = k + 2 * self.h
        sl, p = self._block(s.lo - m, s.hi + m)
        if sl is None:
            return
        d2 = np.broadcast_to(s.f(*p), self.d[sl].shape).astype(np.float32)
        self.d[sl] = op(self.d[sl], d2, k)

    def add(self, shapes, k=0.0):
        for s in flat(shapes):
            self._apply(s, k, smin)

    def cut(self, shapes, k=0.0):
        for s in flat(shapes):
            self._apply(s, k, lambda a, b, kk: smax(a, -b, kk))

    def mesh(self, tolerance=0.01):
        d = np.pad(self.d, 1, constant_values=FAR)     # close any surface that reaches the grid's edge
        d[d == 0] = 1e-4                               # a grid point exactly on the surface can leave the mesh open
        v, f, _, _ = marching_cubes(d, 0.0, spacing=(self.h,) * 3)
        v = (v + self.lo - self.h).astype(np.float32)
        m = Manifold(Mesh(vert_properties=v, tri_verts=f.astype(np.uint32)))
        if m.volume() < 0 or m.is_empty():
            m = Manifold(Mesh(vert_properties=v, tri_verts=f[:, ::-1].astype(np.uint32).copy()))
        if m.is_empty():
            raise SystemExit(f"meshing failed: {m.status()}")
        return m.simplify(tolerance)
