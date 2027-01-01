"""Plane-stress FE of the actual extruded spring outline, dimensions in mm, N."""

import numpy as np
import shapely as sh
import skfem as sk
import triangle
from scipy.sparse import diags
from scipy.spatial import cKDTree
from skfem.helpers import ddot, grad, mul, trace, transpose
from skfem.models.elasticity import linear_elasticity

seat = max(
    6.5 * np.cos(t) + 3 * np.sin(t) for t in (np.arange(32) + 0.5) * np.pi / 64
) / np.cos(np.pi / 128)
room = 123 - 12 - 2 * seat


def order(edges):
    """Walk a single closed perimeter without depending on the mesh index order."""
    adj = {}
    for i, j in edges:
        adj.setdefault(i, []).append(j)
        adj.setdefault(j, []).append(i)
    seq = [edges[0, 0], edges[0, 1]]
    while len(seq) < len(edges):
        i, j = adj[seq[-1]]
        seq.append(j if i == seq[-2] else i)
    assert len(set(seq)) == len(edges) and seq[0] in adj[seq[-1]]
    return np.array(seq)


def outline(t):
    f = t.faces[t.face_normals[:, 2] > 0.99]
    edges = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    e, count = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    p = t.vertices[order(e[count == 1]), :2]
    assert sh.Polygon(p).is_valid
    return p


def solve(t, area):
    """Linear predictor for each displacement step with aligned rigid pad faces."""
    p = outline(t)
    i = np.arange(len(p))
    grid = triangle.triangulate(
        {"vertices": p, "segments": np.c_[i, np.roll(i, -1)]}, f"pq27a{area}Q"
    )
    mesh = sk.MeshTri(grid["vertices"].T.copy(), grid["triangles"].T.copy())
    bas = sk.Basis(mesh, sk.ElementVector(sk.ElementTriP2()), intorder=2)
    K = (
        sk.asm(linear_elasticity(E * nu / (1 - nu**2), E / (2 * (1 + nu))), bas)
        * t.extents[2]
    )
    L = float(t.extents[0])
    x = bas.doflocs[0]
    right = x > L - 0.0001
    D = np.where((x < 0.0001) | right)[0]
    u = np.zeros(bas.N)
    u[bas.split_indices()[0]] = -right[bas.split_indices()[0]].astype(float)
    u = sk.solve(*sk.condense(K, np.zeros(bas.N), D=D, x=u))
    k = float(u @ (K @ u))
    assert (
        abs((K @ u)[bas.split_indices()[0][right[bas.split_indices()[0]]]].sum() + k)
        < 1e-6
    )
    ids = order(mesh.facets[:, mesh.boundary_facets()].T)
    # Use all quadratic boundary nodes, including edge midpoints.
    mids = bas.facet_dofs[:, mesh.boundary_facets()].T
    table = {
        tuple(sorted(pair)): pair2
        for pair, pair2 in zip(mesh.facets[:, mesh.boundary_facets()].T, mids)
    }
    bd = np.array(
        [
            [bas.nodal_dofs[:, a], table[tuple(sorted([a, b]))]]
            for a, b in zip(ids, np.roll(ids, -1))
        ]
    ).reshape(-1, 2)
    P = bas.doflocs[0, bd[:, 0]]
    q = np.c_[P, bas.doflocs[1, bd[:, 0]]]
    return {"bd": bd, "bas": bas, "u": u, "D": D, "q": q, "L": L}


def clearance(q, p):
    shape = sh.Polygon(p)
    # Nearest points separated by >3 mm of free boundary arc. Refine with segments.
    arc = np.r_[0, np.cumsum(np.linalg.norm(q - np.roll(q, -1, axis=0), axis=1))]
    i, j = cKDTree(p).query_pairs(1.25, output_type="ndarray").T
    dist = abs(arc[i] - arc[j])
    mask = (dist > 3) & (dist < arc[-1] - 3)
    i = i[mask]
    j = j[mask]
    lines = sh.linestrings(np.stack([p, np.roll(p, -1, axis=0)], axis=1))
    gap = (
        float(np.min(sh.distance(lines[i], lines[j]), initial=1.25))
        if shape.is_valid
        else -1.0
    )
    return gap


I = np.eye(2)[:, :, None, None]
E = 1800.0
nu = 0.36


def C(e):
    return E / (1 + nu) * (e + nu / (1 - nu) * I * trace(e))


def symmet(a):
    return (a + transpose(a)) * 0.5


@sk.BilinearForm
def jac(u, v, w):
    return 6 * (
        ddot(mul(grad(u), w.S), grad(v))
        + ddot(C(symmet(mul(transpose(w.F), grad(u)))), mul(transpose(w.F), grad(v)))
    )


@sk.LinearForm
def force(v, w):
    return 6 * ddot(w.P, grad(v))


def simulate(t, area, steps):
    """Solve the St Venant–Kirchhoff problem incrementally with unilateral walls.

    F is the deformation gradient and S the second Piola–Kirchhoff stress.
    The reported equivalent stress is a comparison metric for this material model.
    """
    r = solve(t, area)
    b = r["bas"]
    D = r["D"]
    free = np.setdiff1d(np.arange(b.N), D)
    u = r["u"].copy()
    ix = b.split_indices()[0]
    ix = ix[b.doflocs[0, ix] > r["L"] - 0.0001]
    result = []
    last = 0
    u *= 0
    wall_ids = r["bd"][:, 1]
    xids = r["bd"][:, 0]
    baseY = b.doflocs[1, wall_ids]
    baseX = b.doflocs[0, xids]

    def limit(rad):
        a = (np.arange(32) + 0.5) * np.pi / 64
        return min((rad * np.cos(np.pi / 128) - 3 * np.sin(a)) / np.cos(a))

    for d in steps:
        c = r["L"] - room + d
        u += r["u"] * (c - last)
        for _ in range(40):
            F = I + grad(b.interpolate(u))
            S = C((mul(transpose(F), F) - I) / 2)
            f = sk.asm(force, b, P=mul(F, S))
            # The straight cup wall conservatively extends to the flared entrance.
            y = baseY + u[wall_ids]
            x = baseX + u[xids]
            cup = x >= 36 - d - (4 + seat)
            ymax = np.where(cup, limit(7.5), limit(11))
            ov = np.maximum(0, abs(y) - ymax)
            stiff = 200
            reactions = stiff * ov
            f[wall_ids] += np.sign(y) * reactions
            if np.max(abs(f[free])) < 1e-6:
                break
            K = sk.asm(jac, b, F=F, S=S)
            penalty = np.zeros_like(f)
            penalty[wall_ids] = stiff * (ov > 0)
            K = K + diags(penalty)
            du = sk.solve(*sk.condense(K, -f, D=D))
            u += du * min(1, 0.3 / (np.max(abs(du)) + 1e-12))
        else:
            raise RuntimeError("no convergence")
        last = c
        vm = np.sqrt(S[0, 0] ** 2 + S[1, 1] ** 2 - S[0, 0] * S[1, 1] + 3 * S[0, 1] ** 2)
        w = b.dx.ravel()
        ii = vm.ravel().argsort()
        s995 = np.interp(0.995, np.cumsum(w[ii]) / w.sum(), vm.ravel()[ii])
        q = r["q"] + u[r["bd"]]
        # Check the envelope against both seats, bore and cup, allowing 2 microns
        # for the finite penalty stiffness. Also reject self-crossing outlines.
        x, y = q.T
        ang = (np.arange(32) + 0.5) * np.pi / 64
        rad = (abs(y[:, None]) * np.cos(ang) + 3 * np.sin(ang)).max(axis=1) / np.cos(
            np.pi / 128
        )
        assert (
            max(
                (rad - seat - x).max(),
                (rad - seat - (room - d - x)).max(),
                (rad - 11).max(),
                (rad[x >= 36 - d - 4 - seat] - 7.5).max(),
            )
            < 0.002
        )
        gap = clearance(r["q"], q)
        assert gap > 0
        if d == 5:
            fitted = q.copy()

        result.append(
            [
                d,
                -f[ix].sum(),
                s995,
                vm.max(),
                gap,
                max(abs(y)),
                max(abs(y - baseY)),
                reactions[cup].sum(),
                reactions[~cup].sum(),
                ov.max(),
            ]
        )
        print("Squeeze (mm)", d, "force (N)", round(result[-1][1], 4), flush=True)
    return np.array(result), fitted
