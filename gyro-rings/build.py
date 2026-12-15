"""Print-in-place gyroscope fidget: nested rings on cone pivots.

Each ring is a band cut from a hollow sphere, so it can turn right over
inside the ring around it without touching. Two cone pins on each ring's
outside sit in cone sockets in the next ring out, on opposite sides; the
pivot axes alternate between x and y from one ring to the next. The core is
a solid disc with a finger hole. Hold the outer ring and flick the others.

A pin can only leave its socket if the ring round it stretches by the
pin's depth in the socket, so nothing falls out. The parts are all thick:
no teeth, no thin walls. Every slope is 45 degrees or steeper, so it prints
flat with no supports.

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--outer", type=float, default=36.0, help="outside radius of the outer ring")
p.add_argument("--wall", type=float, default=4.0, help="each ring's wall thickness")
p.add_argument("--gap", type=float, default=0.5, help="gap between rings, and round the pins in their sockets")
p.add_argument("--rings", type=int, default=3, help="rings between the outer ring and the core")
p.add_argument("--height", type=float, default=12.0)
p.add_argument("--pin", type=float, default=3.0, help="radius of each cone pin where it leaves its ring")
p.add_argument("--hole", type=float, default=8.0, help="finger hole through the core")
a = p.parse_args()

H, G, W, B = a.height, a.gap, a.wall, a.pin
S = G * np.sqrt(2)               # a 45 degree socket this much further along the axis is G clear all round
SEG = 256
N = a.rings + 2                  # outer ring, the rings, the core
R_OUT = [a.outer - k * (W + G) for k in range(N)]
if R_OUT[-1] - a.hole / 2 < W:
    raise SystemExit("the core is too small for the hole: raise --outer or lower --rings")
if B + S >= G + W - 0.6:
    raise SystemExit("--pin is too big for the wall: the socket would break through")
if B + S >= H / 2 - 0.8:
    raise SystemExit("--pin is too big for the height")
# A sphere's surface leans further from vertical towards its poles; at
# height z off the centre it is asin(z / r) off vertical. Keep every sphere
# (the smallest is the core's) within 45 degrees at the faces.
if H / 2 > R_OUT[-1] / np.sqrt(2):
    raise SystemExit(f"--height over {np.sqrt(2) * R_OUT[-1]:.1f} mm would overhang the core's sphere "
                     f"more than 45 degrees; lower --height or --rings, or raise --outer")
CENTRE = (0, 0, H / 2)
SLAB = Manifold.cube((4 * a.outer, 4 * a.outer, H), center=True).translate(CENTRE)


def band(r_out, r_in):
    """A sphere shell cut to the slab 0 <= z <= H; r_in 0 gives a solid disc."""
    shell = Manifold.sphere(r_out, SEG)
    if r_in > 0:
        shell -= Manifold.sphere(r_in, SEG)
    slab = Manifold.cube((3 * r_out, 3 * r_out, H), center=True)
    return (shell ^ slab).translate(CENTRE)


def cone(tip, base, base_r):
    """A 45 degree cone along +x: tip at x = tip, widening to base_r at x = base."""
    length = tip - base
    c = Manifold.cylinder(length, base_r, 0.0, 96)        # along +z from z = 0
    return c.rotate((0, 90, 0)).translate((base, 0, 0))


def on_axis(m, axis):
    """Both ends: m and m turned half round, then turned onto the axis (0 = x, 1 = y)."""
    both = m + m.rotate((0, 0, 180))
    return both.rotate((0, 0, 90 * axis)).translate(CENTRE)


bodies = []
for k in range(N):
    r_in = R_OUT[k] - W if k < N - 1 else 0.0
    body = band(R_OUT[k], r_in)
    if k == N - 1:
        body -= Manifold.cylinder(H + 2, a.hole / 2, a.hole / 2, 96).translate((0, 0, -1))
    bodies.append(body)

# Joint k joins ring k (outside) and ring k + 1 (inside), on axis k % 2.
AXIS = [k % 2 for k in range(N - 1)]
for k in range(N - 1):
    r = R_OUT[k + 1]
    # Pin: from inside ring k + 1's wall out to its tip, B beyond the surface.
    pin = cone(r + B, r - 1.5, B + 1.5)
    # Socket: the same cone moved S further out, so it clears the pin by G.
    socket = cone(r + B + S, r - 1.0, B + S + 1.0)
    bodies[k + 1] += on_axis(pin, AXIS[k]) ^ SLAB  # never below the bed or above the top
    bodies[k] -= on_axis(socket, AXIS[k])


def turned(m, axis, deg):
    """m turned about its pivot axis through the centre."""
    rot = (deg, 0, 0) if axis == 0 else (0, deg, 0)
    return m.translate(tuple(-c for c in CENTRE)).rotate(rot).translate(CENTRE)


def hit(m1, m2):
    return (m1 ^ m2).volume() > 1e-3


# Checks, joint by joint, the inner ring against the outer one:
# - it turns right over on its pivots without touching,
# - it clears by at least CLEAR in every direction at rest,
# - it can't move SHIFT along the pivot axis, across it, or up, so it can't come out.
CLEAR, SHIFT = 0.2, 1.0
# Every part must stand on the bed and stay within the slab, to print flat with no supports.
for k, b in enumerate(bodies):
    lo, hi = b.bounding_box()[2], b.bounding_box()[5]
    if lo < -1e-6 or hi > H + 1e-6:
        raise SystemExit(f"part {k} runs from z = {lo:.2f} to {hi:.2f}, outside 0 to {H}")
    if b.slice(0.05).area() < 1.0:
        raise SystemExit(f"part {k} does not stand on the bed: raise --outer or lower --height or --hole")
for k in range(N - 1):
    outer, inner, ax = bodies[k], bodies[k + 1], AXIS[k]
    for deg in range(15, 360, 15):
        if hit(outer, turned(inner, ax, deg)):
            raise SystemExit(f"ring {k + 1} touches ring {k} when turned {deg} deg")
    axis_v = np.array([1.0, 0, 0]) if ax == 0 else np.array([0, 1.0, 0])
    across_v = np.array([0, 1.0, 0]) if ax == 0 else np.array([1.0, 0, 0])
    for v in [axis_v, -axis_v, across_v, -across_v, np.array([0, 0, 1.0]), np.array([0, 0, -1.0])]:
        if hit(outer, inner.translate(tuple(v * CLEAR))):
            raise SystemExit(f"ring {k + 1} is closer than {CLEAR} mm to ring {k} along {v}")
    for v in [axis_v, across_v, np.array([0, 0, 1.0])]:
        if not hit(outer, inner.translate(tuple(v * SHIFT))):
            raise SystemExit(f"ring {k + 1} can move {SHIFT} mm along {v} inside ring {k}: not held")

if __name__ == "__main__":
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    whole = Manifold()
    for b in bodies:
        assert len(b.decompose()) == 1
        whole += b
    assert len(whole.decompose()) == len(bodies), "parts touch"
    m = whole.to_mesh()
    t = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts)
    assert t.is_watertight
    t.export(out / "gyro.stl")
    print(f"gyro.stl  {len(bodies)} separate bodies, {np.round(t.extents, 1)} mm, {t.volume / 1000:.1f} cm3")
    print("ring outside radii " + ", ".join(f"{r:.1f}" for r in R_OUT) + f"; pins {2 * B:.0f} mm across, "
          f"{B - G:.1f} mm into their sockets")
