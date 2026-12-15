"""Print-in-place planetary gear fidget with herringbone teeth.

A sun gear, three planets and a ring gear print as one plate, already
meshed, with a small gap between every pair of teeth. Spin the sun with a
finger in its hole, or hold the sun and turn the ring.

Two things keep the planets in. The herringbone (V) teeth lock the gears to
each other along the axis. The herringbone alone was not enough: the first
print's planets popped out of the ring, which flexes. So the planets' ends
are also chamfered at 45 degrees, and the ring has a matching lip at the top
and bottom that reaches inside the planets' tooth tips. To get out, a planet
would have to move --capture mm towards the sun, and the sun's teeth stop it
well before that. Both slopes are 45 degrees, so they print without support.

The helices follow the gears' own motion: at every height each gear is its
flat profile turned by the angle it would turn through if the sun turned by
the sun's twist at that height, with the planets' carrier held still. So
the gears mesh the same way at every layer.

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--module", type=float, default=1.5, help="gear module (pitch diameter / teeth)")
p.add_argument("--sun", type=int, default=15, help="sun teeth")
p.add_argument("--planet", type=int, default=12, help="planet teeth")
p.add_argument("--planets", type=int, default=3)
p.add_argument("--height", type=float, default=15.0)
p.add_argument("--helix", type=float, default=40.0, help="helix angle of the herringbone, degrees")
p.add_argument("--pressure", type=float, default=25.0, help="pressure angle, degrees")
p.add_argument("--gap", type=float, default=0.35, help="gap between meshing tooth flanks and between parts")
p.add_argument("--capture", type=float, default=2.5,
               help="how far the ring's lips reach inside the planets' tooth tips (the 45 degree chamfer on the planets' ends)")
p.add_argument("--rim", type=float, default=7.0, help="ring wall outside its tooth roots")
p.add_argument("--hole", type=float, default=10.0, help="finger hole through the sun")
a = p.parse_args()

M, NS, NP = a.module, a.sun, a.planet
NR = NS + 2 * NP
if (NS + NR) % a.planets:
    raise SystemExit(f"(sun + ring) = {NS + NR} teeth must divide by {a.planets} planets to space them evenly")
PA = np.radians(a.pressure)
H = a.height
RS, RP, RR = M * NS / 2, M * NP / 2, M * NR / 2
CD = RS + RP                     # sun to planet centre distance
RING_OD = 2 * (RR + 1.25 * M + a.rim)
SEG = 24                         # points per involute flank
CHAMFER = 0.8                    # top and bottom edges of the ring and the finger hole


def involute(rb, r):
    """Angle along the involute from the base circle out to radius r."""
    t = np.sqrt(max((r / rb) ** 2 - 1, 0))
    return t - np.arctan(t)


def gear(n, add, ded):
    """Outline of an external spur gear: n involute teeth, addendum add, dedendum ded (in module units)."""
    rp = M * n / 2
    rb = rp * np.cos(PA)
    ra, rf = rp + add * M, rp - ded * M
    # Half the tooth's angular width at the pitch circle, then the involute measured from there.
    half = np.pi / (2 * n) + involute(rb, rp)
    rs = np.linspace(max(rb, rf), ra, SEG)
    pts = []
    for k in range(n):
        c = 2 * np.pi * k / n
        flank = [(r, c - half + involute(rb, r)) for r in rs]
        other = [(r, c + half - involute(rb, r)) for r in rs[::-1]]
        if rf < rb:  # radial flank below the base circle, down to the root
            flank = [(rf, c - half)] + flank
            other = other + [(rf, c + half)]
        pts += flank + other
    xy = [(r * np.cos(t), r * np.sin(t)) for r, t in pts]
    return CrossSection([xy]).simplify(1e-4)


def circle(r, n=180):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return CrossSection([list(zip(r * np.cos(t), r * np.sin(t)))])


# Flat profiles, each with half the gap taken off every flank.
g = a.gap / 2
SUN = gear(NS, 1.0, 1.25).offset(-g) - circle(a.hole / 2)
PLANET = gear(NP, 1.0, 1.25).offset(-g)
# A ring gear's tooth spaces have the shape of an external gear's teeth, with
# addendum and dedendum swapped.
RING = circle(RING_OD / 2) - gear(NR, 1.25, 1.0).offset(g)

# Sun's twist at mid-height for the helix angle, and each gear's share of it.
TWIST_S = np.degrees((H / 2) * np.tan(np.radians(a.helix)) / RS)
RATIO = {"sun": 1.0, "planet": -NS / NP, "ring": -NS / NR}


def herringbone(cs, ratio):
    """Extrude a profile H tall, turning by ratio * sun twist up to mid-height and back."""
    t = TWIST_S * ratio
    lower = Manifold.extrude(cs, H / 2, 24, t)
    upper = lower.mirror((0, 0, 1)).translate((0, 0, H))
    return lower + upper


def centred(angles, areas):
    """Middle of the longest run of clear (no overlap) angles, wrapping round one tooth's pitch."""
    clear = np.asarray(areas) < 1e-6
    if not clear.any():
        return None, min(areas)
    n = len(angles)
    step = angles[1] - angles[0]
    best_len, best_mid = 0, None
    for i in range(n):
        if clear[i] and not clear[i - 1]:
            j = i
            while clear[j % n] and j - i < n:
                j += 1
            if j - i > best_len:
                best_len, best_mid = j - i, angles[0] + (i + (j - i - 1) / 2) * step
    if best_mid is None:  # clear all the way round
        best_mid = angles[0]
    return best_mid, 0.0


def meshing_phase(fixed, moving, centre, steps=360):
    """Turn of the moving gear (degrees, one planet tooth's pitch searched) centred in its clear range."""
    ds = np.linspace(0, 360 / NP, steps, endpoint=False)
    return centred(ds, [(fixed ^ moving.rotate(d).translate(centre)).area() for d in ds])


# Place the planets: each at its angle round the sun, turned to mesh with the sun.
planet_at = []
for k in range(a.planets):
    ang = 2 * np.pi * k / a.planets
    centre = (CD * np.cos(ang), CD * np.sin(ang))
    d, area = meshing_phase(SUN, PLANET, centre)
    if d is None:
        raise SystemExit(f"planet {k} cannot mesh with the sun (overlap {area:.3f} mm2)")
    planet_at.append((centre, d))


def ring_phase(steps=360):
    """Turn of the ring (one ring tooth's pitch searched) centred in the range that clears every planet."""
    planets = CrossSection()
    for centre, d in planet_at:
        planets += PLANET.rotate(d).translate(centre)
    rs = np.linspace(0, 360 / NR, steps, endpoint=False)
    return centred(rs, [(RING.rotate(r) ^ planets).area() for r in rs])


RING_TURN, ring_area = ring_phase()
if RING_TURN is None:
    raise SystemExit(f"the ring cannot mesh with the planets (overlap {ring_area:.3f} mm2); "
                     f"check that (sun + ring) / planets is a whole number")


def chamfer_ring(m):
    """Take the sharp edges off the ring's outside and the sun's finger hole, top and bottom."""
    r, c = RING_OD / 2, CHAMFER
    cut = Manifold.revolve(CrossSection([[(r - c, -0.01), (r + 1, -0.01), (r + 1, c), ]]), 180) + \
        Manifold.revolve(CrossSection([[(r + 1, H - c), (r + 1, H + 0.01), (r - c, H + 0.01)]]), 180)
    return m - cut


def chamfer_hole(m):
    r, c = a.hole / 2, CHAMFER
    cut = Manifold.revolve(CrossSection([[(0, -0.01), (r + c, -0.01), (r, c), (0, c)]]), 180) + \
        Manifold.revolve(CrossSection([[(0, H - c), (r, H - c), (r + c, H + 0.01), (0, H + 0.01)]]), 180)
    return m - cut


# Capture: a planet's tooth tips sit at TIP from its own axis, so no part of
# it is ever further than CD + TIP from the ring's axis. Chamfering the
# planet's ends 45 degrees, down to TIP - capture at the faces, lets a lip on
# the ring reach in to CD + TIP - capture, one gap clear of the chamfer
# (measured square to the 45 degree faces, hence sqrt 2 across).
TIP = RP + M - g
ROOT = RR + 1.25 * M + g         # the ring's tooth roots
C = a.capture
LIP = CD + TIP - C + a.gap * np.sqrt(2)
# How far the planet reaches outwards at its worst turn: the tips only reach
# TIP when one points straight out, and between two tips it reaches less.
# The lip must overlap that least reach by OVERLAP.
OVERLAP = 0.5
pts = np.asarray(PLANET.to_polygons()[0])
REACH = min(max(pts @ (np.cos(t), np.sin(t))) for t in np.linspace(0, 2 * np.pi / NP, 90))
c_min = TIP - REACH + a.gap * np.sqrt(2) + OVERLAP
c_max = min(TIP - RP + M, H / 3)     # no deeper than the teeth, and a third of the height
if c_min >= c_max:
    raise SystemExit(f"no --capture works for these gears: it would need at least {c_min:.2f} mm for the lips "
                     f"to overlap the planets, and at most {c_max:.2f} mm")
if not c_min <= C < c_max:
    raise SystemExit(f"--capture must be from {c_min:.2f} to under {c_max:.2f} mm: from the least that overlaps "
                     f"the planets by {OVERLAP} mm at their worst turn, to the tooth depth or a third of the height")
if LIP >= ROOT:
    raise SystemExit("--capture is too small for the lips to reach inside the ring's tooth roots")
LIP_OUT = min(ROOT + 0.5, RING_OD / 2)
if LIP_OUT - LIP > H / 2:  # each 45 degree lip rises as far as it reaches in
    raise SystemExit(f"the lips would be {LIP_OUT - LIP:.2f} mm tall, more than half the --height; "
                     f"raise --capture or --height")


def end_cones(r0, r1, over=0.0):
    """Two 45 degree rings, at the bottom and top: from radius r0 at the face out to r1.

    over extends them past the faces, for a clean cut.
    """
    d = r1 - r0
    bottom = CrossSection([[(r0, -over), (r1, -over), (r1, d)]])
    top = CrossSection([[(r1, H - d), (r1, H + over), (r0, H + over)]])
    return Manifold.revolve(bottom, 180) + Manifold.revolve(top, 180)


sun_teeth = herringbone(SUN, RATIO["sun"])
ring_teeth = herringbone(RING.rotate(RING_TURN), RATIO["ring"])
sun = chamfer_hole(sun_teeth)
# The lip fills the ring's tooth spaces from LIP out, sloping back to the roots.
# The lips stay within the ring's faces and inside its outside diameter.
ring = chamfer_ring(ring_teeth + end_cones(LIP, LIP_OUT))
planet_cut = end_cones(TIP - C, TIP + 1, over=0.01)
planets = [(herringbone(PLANET.rotate(d), RATIO["planet"]) - planet_cut).translate((cx, cy, 0))
           for (cx, cy), d in planet_at]

# Check the assembly turning: at several sun angles, with the carrier held
# still, no two parts may overlap at any height.
def section(theta, z):
    """Every part's cross-section at height z with the sun turned by theta degrees."""
    tw = TWIST_S * (z / (H / 2) if z <= H / 2 else (H - z) / (H / 2))
    s = SUN.rotate(theta + tw)
    ps = [PLANET.rotate(d + (theta + tw) * RATIO["planet"]).translate(c) for c, d in planet_at]
    r = RING.rotate(RING_TURN + (theta + tw) * RATIO["ring"])
    return s, ps, r


worst = 0.0
for theta in np.linspace(0, 360 / NS, 7):
    for z in np.linspace(0, H, 9):
        s, ps, r = section(theta, z)
        for i, pl in enumerate(ps):
            worst = max(worst, (s ^ pl).area(), (r ^ pl).area())
            for other in ps[i + 1:]:
                worst = max(worst, (pl ^ other).area())
if worst > 1e-3:
    raise SystemExit(f"parts overlap by {worst:.4f} mm2 while turning")

# The same near the ends, on the finished solids with their lips and
# chamfers: turn each one as the assembly turns and slice it, and check that
# every pair still clears with each side grown by just under half the gap.
grow = max(a.gap / 2 - 0.05, 0.0)  # never shrink the slices, or a small gap could hide a collision
ends = [0.2, C / 2, C - 0.2, H - C + 0.2, H - C / 2, H - 0.2]
for theta in np.linspace(0, 360 / NS, 7):
    s3 = sun.rotate((0, 0, theta))
    r3 = ring.rotate((0, 0, theta * RATIO["ring"]))
    p3 = [pl.translate((-cx, -cy, 0)).rotate((0, 0, theta * RATIO["planet"])).translate((cx, cy, 0))
          for pl, ((cx, cy), _) in zip(planets, planet_at)]
    for z in ends:
        ss, rs = s3.slice(z).offset(grow), r3.slice(z).offset(grow)
        for i, pl in enumerate(p3):
            pz = pl.slice(z).offset(grow)
            for other, name in [(ss, "sun"), (rs, "ring")]:
                if (other ^ pz).area() > 1e-3:
                    raise SystemExit(f"planet {i} comes closer than the gap to the {name} at z={z:.2f}, "
                                     f"sun turned {theta:.1f} deg")

# The solid parts must match the profiles: compare a slice of each one, before
# its chamfers, with its profile turned by the expected twist.
for name, solid, ratio, cs in [("sun", sun_teeth, 1.0, SUN), ("ring", ring_teeth, RATIO["ring"], RING.rotate(RING_TURN))]:
    z = H / 4
    expect = cs.rotate(TWIST_S * ratio * 0.5)
    diff = (solid.slice(z) ^ expect).area() / expect.area()
    if abs(diff - 1) > 0.01:
        raise SystemExit(f"{name} slice at z={z} differs from its profile ({diff:.3f})")

# Every pair still clears with each side grown by just under half the gap, so
# no two parts sit closer than about the gap.
s0, ps0, r0 = section(0, 0)
for i, pl in enumerate(ps0):
    for other, name in [(s0, "sun"), (r0, "ring")]:
        if (other.offset(grow) ^ pl.offset(grow)).area() > 1e-3:
            raise SystemExit(f"planet {i} sits closer than the gap to the {name}")

if __name__ == "__main__":
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bodies = [sun, ring, *planets]
    whole = Manifold()
    for b in bodies:
        assert len(b.decompose()) == 1
        whole += b
    assert len(whole.decompose()) == len(bodies), "parts touch"
    g3 = whole.to_mesh()
    t = trimesh.Trimesh(g3.vert_properties[:, :3], g3.tri_verts)
    assert t.is_watertight
    t.export(out / "fidget.stl")
    print(f"fidget.stl  {len(bodies)} separate bodies, {np.round(t.extents, 1)} mm, {t.volume / 1000:.1f} cm3")
    print(f"sun {NS}, planets {a.planets} x {NP}, ring {NR} teeth; module {M}; ring OD {RING_OD:.1f}")
    print(f"gear ratio ring:sun {NR / NS:.2f}; sun twists {TWIST_S:.1f} deg to mid-height")
    print(f"turning check: worst overlap {worst:.5f} mm2; ring turned {RING_TURN:.2f} deg to mesh")
    print(f"capture: planet ends chamfered {C:.1f} mm; ring lips reach in to r = {LIP:.2f}; "
          f"planets reach out to {CD + REACH:.2f} at their worst turn, {CD + TIP:.2f} at a tip")
