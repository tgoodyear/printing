"""Can a print-in-place part come out? Search for a way out, allowing for flex.

    python scripts/escape.py --project tread
    python scripts/escape.py --stl some.stl --need 1.0

For each part in the plate's STL, and each neighbour within 3 mm of it,
a motion planner (OMPL's RRT-Connect) holds the neighbour still and searches
every combination of sliding and turning the part for a path that takes it
right away. Plastic bends, so the path may push into the neighbour a little:
FLEX is how far the two may overlap. The planner tries larger and larger FLEX
until the part gets out, and that is how firmly the neighbour holds it.
By default it only answers the question that decides a pass, trying each
neighbour at --need mm and stopping at the first that holds; --profile bisects
the --flex values for every neighbour instead, which takes much longer.

A project whose slice.json has a "retired" note (a design kept for the record
that is known to come apart) is skipped.

A part counts as held when at least one neighbour, on its own, is shown to
hold it at --need mm of flex. Holding against neighbours one at a time is the point:
a part caged only by several loose parts together (a wheel held in by the slack
links of a tread, a planet held between a sun and a flexing ring) gets out as
soon as they shift, so it doesn't count. The script exits 1 if any part isn't
held.

How overlap is measured: each part is rasterised at --step mm and every voxel
gets its depth below the surface. Each pose is tested with points spread over
both parts' surfaces: none may be more than FLEX inside the other part, so the
two overlap by at most FLEX. Nor may any cross the core down the middle of
every wall, so a thin wall can be pushed into but not passed through.

Every part is checked, even where several are alike: two identical parts can
be held differently by what is round them.

A path the planner doesn't find in --budget seconds is taken as no path, so a
"held" result means held as far as the search could tell. Slicing problems,
such as parts fusing in the print, are out of its reach.

Uses the motion-planning approach of OMPL (https://ompl.kavrakilab.org,
Sucan, Moll and Kavraki, "The Open Motion Planning Library", IEEE Robotics &
Automation Magazine, 2012). Needs the ompl package (requirements-test.txt).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh
from matplotlib.path import Path as MplPath
from scipy import ndimage
from scipy.spatial.transform import Rotation

p = argparse.ArgumentParser()
src = p.add_mutually_exclusive_group(required=True)
src.add_argument("--project", help="check every STL in this project's out/ folder")
src.add_argument("--stl", help="check this STL")
p.add_argument("--rev", help="read the STL from this git revision instead of the working tree")
p.add_argument("--need", type=float, default=1.0, help="flex, in mm, that some single neighbour must hold each part to")
p.add_argument("--flex", default="0,0.25,0.5,0.75,1,1.5,2,3", help="flex values to try, in mm, smallest first; "
               "they are bisected, on the basis that more flex never makes getting out harder")
p.add_argument("--budget", type=float, default=20.0, help="seconds of search for each flex value")
p.add_argument("--step", type=float, default=0.2, help="voxel size, mm")
p.add_argument("--spacing", type=float, default=0.5, help="spacing of the test points on each surface, mm")
p.add_argument("--profile", action="store_true",
               help="for every neighbour, bisect --flex for how much flex it holds to, rather than stopping at "
                    "the first neighbour that holds the part at --need")
p.add_argument("--seed", type=int, default=1)
a = p.parse_args()

from ompl import base as ob, geometric as og, util as ou  # noqa: E402  (after argparse, so --help is fast)

ou.setLogLevel(ou.LOG_WARN)
ou.RNG.setSeed(a.seed)
rng = np.random.default_rng(a.seed)
# Always try --need itself, so a pass means it was shown to hold at exactly that flex.
FLEX = sorted(set([float(v) for v in a.flex.split(",")] + [a.need]))
# Straight lines (and two-move paths along them) to try before planning: the 26 grid directions and 100 more spread
# evenly over the sphere (a Fibonacci lattice); escape() adds the line through both centres.
_k = np.arange(100) + 0.5
_z, _phi = 1 - 2 * _k / 100, np.pi * (1 + 5 ** 0.5) * _k
STRAIGHT = [d / np.linalg.norm(d) for d in
            np.array(np.meshgrid([-1, 0, 1], [-1, 0, 1], [-1, 0, 1])).reshape(3, -1).T if d.any()] + \
    list(np.column_stack([np.sqrt(1 - _z ** 2) * np.cos(_phi), np.sqrt(1 - _z ** 2) * np.sin(_phi), _z]))
H = a.step


ROOT = Path(__file__).resolve().parent.parent


def git(*args, cwd):
    return subprocess.run(["git", *args], capture_output=True, check=True, cwd=cwd).stdout


def load(path):
    """An STL from the working tree, or from git at --rev (path relative to the repo for --project)."""
    if not a.rev:
        return trimesh.load(path, force="mesh")
    if a.project:
        top, rel = ROOT, Path(path).relative_to(ROOT)
    else:
        top = Path(git("rev-parse", "--show-toplevel", cwd=Path(path).resolve().parent).decode().strip())
        rel = Path(path).resolve().relative_to(top)
    data = git("show", f"{a.rev}:{rel.as_posix()}", cwd=top)
    with tempfile.NamedTemporaryFile(suffix=".stl") as f:
        f.write(data)
        f.flush()
        return trimesh.load(f.name, force="mesh")


class Part:
    """One body: a voxel grid of how deep each voxel is below the surface, and points on the surface."""

    def __init__(self, mesh, name):
        self.name = name
        self.mesh = mesh
        self.centre = mesh.bounding_box.centroid
        self.radius = float(np.linalg.norm(mesh.vertices - self.centre, axis=1).max())
        self.man = Manifold(Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                 tri_verts=np.asarray(mesh.faces, np.uint32)))
        lo, hi = mesh.bounds[0] - 2 * H, mesh.bounds[1] + 2 * H
        n = np.ceil((hi - lo) / H).astype(int) + 1
        self.origin = lo
        xs = lo[0] + H * np.arange(n[0])
        ys = lo[1] + H * np.arange(n[1])
        gx, gy = np.meshgrid(xs, ys, indexing="ij")
        pix = np.column_stack([gx.ravel(), gy.ravel()])
        occ = np.zeros(n, bool)
        for k in range(n[2]):
            z = lo[2] + H * k
            if not mesh.bounds[0][2] < z < mesh.bounds[1][2]:
                continue
            polys = self.man.slice(z).to_polygons()
            if not polys:
                continue
            # Even-odd: each outline flips what's inside it, so holes come out empty.
            layer = np.zeros(len(pix), bool)
            for q in polys:
                layer ^= MplPath(q).contains_points(pix)
            occ[:, :, k] = layer.reshape(n[0], n[1])
        feat = np.zeros((3,) + occ.shape, np.int32)
        dist = ndimage.distance_transform_edt(occ, return_indices=True, indices=feat)
        self.depth = dist * H
        # The core: the middle of every wall. Each voxel inside knows its nearest
        # surface voxel; across a wall's middle that jumps from one face to the
        # other, by about the wall's thickness, twice the depth there; on a sloping
        # face away from the middle it moves far less than the depth. Mark both
        # voxels either side of any jump of more than two voxels and more than
        # the depth: a sheet about two voxels thick with no gaps, which follows
        # tapered walls and leaves the rest of a wall free to be pushed into. However much
        # flex is allowed, nothing may cross it, so no part passes through a wall.
        # (Walls under about 0.4 mm thick get no core; FDM walls are thicker.)
        self.core = np.zeros(occ.shape, bool)
        for ax in range(3):
            lo_ = [slice(None)] * 3
            hi_ = [slice(None)] * 3
            lo_[ax], hi_[ax] = slice(0, -1), slice(1, None)
            lo_, hi_ = tuple(lo_), tuple(hi_)
            sq = np.sum((feat[(slice(None),) + lo_] - feat[(slice(None),) + hi_]).astype(np.int64) ** 2, axis=0)
            jump = (sq > 4) & (sq > np.maximum(dist[lo_], dist[hi_]) ** 2) & occ[lo_] & occ[hi_]
            # Only across a wall: the two voxels must look out through opposite
            # faces (directions to their nearest surfaces more than about 107 degrees
            # apart), not through two faces meeting at a corner of a thick block.
            dot = np.zeros(jump.shape)
            na = np.zeros(jump.shape)
            nb = np.zeros(jump.shape)
            for k in range(3):
                pos = np.arange(occ.shape[k]).reshape([-1 if j == k else 1 for j in range(3)])
                va = feat[k][lo_] - pos[lo_ if k == ax else tuple(slice(None) for _ in range(3))]
                vb = feat[k][hi_] - pos[hi_ if k == ax else tuple(slice(None) for _ in range(3))]
                dot += va * vb
                na += va * va
                nb += vb * vb
            jump &= dot < -0.3 * np.sqrt(na * nb)
            self.core[lo_] |= jump
            self.core[hi_] |= jump
        del feat, dist
        count = max(200, int(mesh.area / a.spacing ** 2))
        self.points, _ = trimesh.sample.sample_surface_even(mesh, count, seed=a.seed)
        self._solid = {}

    def solid(self, flex):
        """Voxels a neighbour may not reach when the two may overlap by flex."""
        if flex not in self._solid:
            self._solid[flex] = (self.depth > flex) | self.core
        return self._solid[flex]

    def inside(self, pts, flex):
        """Which of pts (in this part's own frame) are in its solid at flex."""
        idx = np.rint((pts - self.origin) / H).astype(int)
        ok = np.all((idx >= 0) & (idx < self.depth.shape), axis=1)
        out = np.zeros(len(pts), bool)
        i = idx[ok]
        out[ok] = self.solid(flex)[i[:, 0], i[:, 1], i[:, 2]]
        return out


def escapes(part, other, flex, budget):
    """Can part get right away from other, held still, if they may overlap by flex?"""
    c = part.centre
    pa = part.points - c                       # part's points, about its centre
    # Far enough that the two bounding spheres can't meet, from wherever their centres start.
    reach = np.linalg.norm(other.centre - c) + part.radius + other.radius + 2.0
    pb_all = other.points

    def clear(rot, t):
        if other.inside(pa @ rot.T + t, flex).any():
            return False
        # The neighbour's points that could be inside the part where it is now.
        pb = pb_all[np.linalg.norm(pb_all - t, axis=1) < part.radius + 2 * H]
        return not (len(pb) and part.inside((pb - t) @ rot + c, flex).any())

    def valid(s):
        q = s.rotation()
        return clear(Rotation.from_quat([q.x, q.y, q.z, q.w]).as_matrix(), np.array([s.getX(), s.getY(), s.getZ()]))

    # Most ways out are straight lines: try those first, starting with the line
    # through both centres (a planet slides in towards the sun, away from the ring)
    # and that line tipped up and down.
    eye = np.eye(3)
    if not clear(eye, c):
        raise SystemExit(f"{part.name} already overlaps {other.name} by more than {flex} mm as printed")
    axis = c - other.centre
    own = []
    if np.linalg.norm(axis) > 1e-6:
        axis = axis / np.linalg.norm(axis)
        for sign in (1, -1):
            for up in (0, 1, -1):
                d = sign * axis + up * np.array([0, 0, 1.0])
                if np.linalg.norm(d) > 1e-6:      # zero when the centres differ only along z
                    own.append(d / np.linalg.norm(d))
    def run(start, d):
        """How far the part can go from start along d before it hits; inf if it gets away.

        Away means the two bounding spheres no longer meet, counted from this
        run's own start, so a second move from a displaced point is held to it too."""
        far = np.linalg.norm(other.centre - start) + part.radius + other.radius + 2.0
        for k in np.arange(H / 2, far + H, H / 2):
            if not clear(eye, start + d * k):
                return k - H / 2
        return np.inf

    legs = [np.array(v, float) for v in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))]
    for d in own + STRAIGHT:
        far = run(c, d)
        if far == np.inf:
            return True
        # Two moves: stop every 2 mm along the way and try leaving along an axis,
        # as a planet does that slides into the middle of its ring and lifts out.
        for k in np.arange(2.0, far + 1e-9, 2.0):
            if any(run(c + d * k, leg) == np.inf for leg in legs):
                return True

    space = ob.SE3StateSpace()
    bounds = ob.RealVectorBounds(3)
    for i in range(3):
        bounds.setLow(i, c[i] - reach - 1)
        bounds.setHigh(i, c[i] + reach + 1)
    space.setBounds(bounds)
    # Weigh turning by the part's radius, so a step of 1 means about 1 mm of travel at its edge.
    space.setSubspaceWeight(1, part.radius)
    ss = og.SimpleSetup(space)
    ss.setStateValidityChecker(valid)
    si = ss.getSpaceInformation()
    si.setStateValidityCheckingResolution(min(0.5, 0.5 * H / space.getMaximumExtent()))
    start = space.allocState()
    start.setXYZ(*c)
    start.rotation().setIdentity()
    goals = ob.GoalStates(si)
    for axis in range(3):
        for sign in (1, -1):
            g = space.allocState()
            xyz = c.copy()
            xyz[axis] += sign * reach
            g.setXYZ(*xyz)
            g.rotation().setIdentity()
            if valid(g):           # skip goals that land inside the neighbour
                goals.addState(g)
    if goals.getStateCount() == 0:
        raise SystemExit(f"no place {reach:.0f} mm from {part.name} along x, y or z is clear of {other.name}")
    ss.setStartState(start)
    ss.setGoal(goals)
    ss.setPlanner(og.RRTConnect(si))
    ss.solve(budget)
    return ss.haveExactSolutionPath()


def check(stl):
    whole = load(stl)
    # Split with manifold3d, which keeps a hollow part (a shell round a sealed
    # cavity) as one body; trimesh would make its cavity a body of its own.
    bodies = Manifold(Mesh(vert_properties=np.asarray(whole.vertices, np.float32),
                           tri_verts=np.asarray(whole.faces, np.uint32))).decompose()
    meshes = sorted((trimesh.Trimesh(b.to_mesh().vert_properties[:, :3], b.to_mesh().tri_verts) for b in bodies),
                    key=lambda m: -m.volume)
    if len(meshes) < 2:
        print(f"{stl}: one body, nothing to check")
        return True
    parts = [Part(m, f"body {i}") for i, m in enumerate(meshes)]
    near = [[j for j in range(len(parts)) if j != i and parts[i].man.min_gap(parts[j].man, 3.0) < 3.0]
            for i in range(len(parts))]
    ok = True
    print(f"{stl}{' at ' + a.rev if a.rev else ''}: {len(parts)} bodies")
    for i, part in enumerate(parts):
        best, rows = None, []
        if not a.profile:
            # Just the verdict: try the closest-fitting neighbours first, stop at one that holds.
            for j in sorted(near[i], key=lambda j: part.man.min_gap(parts[j].man, 1.0)):
                if not escapes(part, parts[j], a.need, a.budget):
                    best = a.need
                    rows.append(f"    body {j} holds it at {a.need} mm flex")
                    break
                rows.append(f"    against body {j}: gets out at {a.need} mm flex")
            near_i = []
        else:
            near_i = near[i]
        for j in near_i:
            # Bisect for the largest flex at which the part is still held (FLEX[lo])
            # and the smallest at which it gets out (FLEX[hi]).
            lo, hi = -1, len(FLEX)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if escapes(part, parts[j], FLEX[mid], a.budget):
                    hi = mid
                else:
                    lo = mid
            holds = FLEX[lo] if lo >= 0 else None
            out = f"gets out at {FLEX[hi]} mm" if hi < len(FLEX) else f"no way out found up to {FLEX[-1]} mm"
            rows.append(f"    against body {j}: holds to {holds if holds is not None else '-'} mm flex, {out}")
            if holds is not None and (best is None or holds > best):
                best = holds
        held = best is not None and best >= a.need
        ok &= held
        how = (f"best single neighbour holds to {best if best is not None else 'no'} mm flex; need {a.need}"
               if a.profile else ("a neighbour holds it" if held else "no single neighbour holds it") +
               f" at {a.need} mm flex")
        print(f"  {part.name}, {part.mesh.volume / 1000:.2f} cm3: {'held' if held else 'NOT HELD'} ({how})")
        print("\n".join(rows))
        sys.stdout.flush()
    return ok


if a.project:
    spec = ROOT / a.project / "slice.json"
    retired = json.loads(spec.read_text()).get("retired") if spec.exists() else None
    if retired:
        print(f"{a.project}: retired, not checked: {retired}", flush=True)
        os._exit(0)
    if a.rev:  # the STLs that were in the project at that revision
        names = git("ls-tree", "--name-only", f"{a.rev}:{a.project}/out", cwd=ROOT).decode().split()
        stls = sorted(ROOT / a.project / "out" / n for n in names if n.endswith(".stl"))
    else:
        stls = sorted((ROOT / a.project / "out").glob("*.stl"))
    if not stls:
        raise SystemExit(f"no STLs in {a.project}/out")
else:
    stls = [Path(a.stl)]
ok = all([check(s) for s in stls])
sys.stdout.flush()
# os._exit skips the OMPL bindings' noisy leak report at interpreter exit.
os._exit(0 if ok else 1)
