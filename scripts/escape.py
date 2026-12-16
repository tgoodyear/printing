"""Can a print-in-place part come out? Search for a way out, allowing for flex.

    python scripts/escape.py --project tread
    python scripts/escape.py --stl some.stl --need 1.0

For each kind of part in the plate's STL, and each neighbour within 1 mm of it,
a motion planner (OMPL's RRT-Connect) holds the neighbour still and searches
every combination of sliding and turning the part for a path that takes it
right away. Plastic bends, so the path may push into the neighbour a little:
FLEX is how far the two may overlap. The planner tries larger and larger FLEX
until the part gets out, and that is how firmly the neighbour holds it.

A project whose slice.json has a "retired" note (a design kept for the record
that is known to come apart) is skipped.

A part counts as held when at least one neighbour, on its own, holds it to at
least --need mm of flex. Holding against neighbours one at a time is the point:
a part caged only by several loose parts together (a wheel held in by the slack
links of a tread, a planet held between a sun and a flexing ring) gets out as
soon as they shift, so it doesn't count. The script exits 1 if any part isn't
held.

How overlap is measured: each part is rasterised at --step mm and every voxel
gets its depth below the surface. A neighbour may go FLEX / 2 into each part,
except where a wall is thin: there it may go no further than half way to the
wall's middle, so a thin wall can bend but a part can't pass through it. Each
pose is tested with points spread over both parts' surfaces.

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
p.add_argument("--seed", type=int, default=1)
a = p.parse_args()

from ompl import base as ob, geometric as og, util as ou  # noqa: E402  (after argparse, so --help is fast)

ou.setLogLevel(ou.LOG_WARN)
ou.RNG.setSeed(a.seed)
rng = np.random.default_rng(a.seed)
FLEX = [float(v) for v in a.flex.split(",")]
STRAIGHT = [d / np.linalg.norm(d) for d in
            np.array(np.meshgrid([-1, 0, 1], [-1, 0, 1], [-1, 0, 1])).reshape(3, -1).T if d.any()]
H = a.step


def load(path):
    """An STL from the working tree, or from git at --rev."""
    if not a.rev:
        return trimesh.load(path, force="mesh")
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip()
    rel = Path(path).resolve().relative_to(top)
    data = subprocess.run(["git", "show", f"{a.rev}:{rel}"], capture_output=True, check=True, cwd=top).stdout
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
        self.depth = ndimage.distance_transform_edt(occ) * H
        count = max(200, int(mesh.area / a.spacing ** 2))
        self.points, _ = trimesh.sample.sample_surface_even(mesh, count, seed=a.seed)
        self._solid = {}

    def solid(self, flex):
        """Voxels a neighbour may not reach when the two may overlap by flex."""
        if flex not in self._solid:
            half = flex / 2
            if half <= 0:
                s = self.depth > 0
            else:
                r = int(np.ceil(2 * half / H))
                wall = ndimage.maximum_filter(self.depth, size=2 * r + 1)   # about half the local wall thickness
                s = self.depth > np.minimum(half, wall / 2)
            self._solid[flex] = s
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
    reach = part.radius + other.radius + 2.0
    pb = other.points[np.linalg.norm(other.points - c, axis=1) < part.radius + 2.0]

    def clear(rot, t):
        if other.inside(pa @ rot.T + t, flex).any():
            return False
        return not (len(pb) and part.inside((pb - t) @ rot + c, flex).any())

    def valid(s):
        q = s.rotation()
        return clear(Rotation.from_quat([q.x, q.y, q.z, q.w]).as_matrix(), np.array([s.getX(), s.getY(), s.getZ()]))

    # Most ways out are straight lines: try 26 directions before planning.
    eye = np.eye(3)
    if not clear(eye, c):
        raise SystemExit(f"{part.name} already overlaps {other.name} by more than {flex} mm as printed")
    for d in STRAIGHT:
        if all(clear(eye, c + d * k) for k in np.arange(H / 2, reach + H, H / 2)):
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


def kinds(meshes):
    """Group bodies that are the same shape, so each kind is checked once."""
    groups = {}
    for i, m in enumerate(meshes):
        key = (round(m.volume, 0), tuple(np.round(np.sort(np.linalg.eigvalsh(m.moment_inertia)), -1)))
        groups.setdefault(key, []).append(i)
    return list(groups.values())


def check(stl):
    whole = load(stl)
    meshes = sorted(whole.split(only_watertight=False), key=lambda m: -m.volume)
    if len(meshes) < 2:
        print(f"{stl}: one body, nothing to check")
        return True
    parts = [Part(m, f"body {i}") for i, m in enumerate(meshes)]
    ok = True
    print(f"{stl}{' at ' + a.rev if a.rev else ''}: {len(parts)} bodies")
    for group in kinds(meshes):
        part = parts[group[0]]
        part.name = f"{len(group)} x body {group[0]} ({part.mesh.volume / 1000:.2f} cm3)"
        near = [j for j in range(len(parts)) if j != group[0] and
                part.man.min_gap(parts[j].man, 1.0) < 1.0]
        best, rows = 0.0, []
        for j in near:
            # Bisect for the smallest flex value at which the part gets out.
            lo, hi = -1, len(FLEX)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if escapes(part, parts[j], FLEX[mid], a.budget):
                    hi = mid
                else:
                    lo = mid
            held = FLEX[hi] if hi < len(FLEX) else None
            rows.append(f"    against body {j}: " +
                        (f"gets out at {held} mm flex" if held is not None else f"held past {FLEX[-1]} mm flex"))
            best = max(best, held if held is not None else float("inf"))
        verdict = "held" if best >= a.need else "NOT HELD"
        ok &= best >= a.need
        print(f"  {part.name}: {verdict} (best single neighbour: "
              f"{'more than ' + str(FLEX[-1]) if best == float('inf') else best} mm)")
        print("\n".join(rows))
        sys.stdout.flush()
    return ok


if a.project:
    spec = Path(a.project, "slice.json")
    retired = json.loads(spec.read_text()).get("retired") if spec.exists() else None
    if retired:
        print(f"{a.project}: retired, not checked: {retired}", flush=True)
        os._exit(0)
    stls = sorted(Path(a.project, "out").glob("*.stl"))
    if not stls:
        raise SystemExit(f"no STLs in {a.project}/out")
else:
    stls = [Path(a.stl)]
ok = all([check(s) for s in stls])
sys.stdout.flush()
# os._exit skips the OMPL bindings' noisy leak report at interpreter exit.
os._exit(0 if ok else 1)
