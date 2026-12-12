"""Spring-loaded toilet paper roller for the brass stand (scan 2026-12-12).

The stand's top loop ends in two arms whose tips face each other across the
front opening, about 120 mm apart. The roller spans that gap like a wall
holder's roller: a cup on each end slips over an arm tip, and a spring inside
pushes the plunger out. Squeeze it shorter to fit or remove it.

Parts (print vertically, cup end down, no supports):
  body.stl     tube with the fixed cup and a lip that keeps the plunger in
  plunger.stl  sliding cup; its split tail snaps past the lip
  spring.stl   printed coil spring (PETG); a bought ~15 mm OD spring also fits

All sizes in mm. Run:

    python build.py --out-dir out --gap 120
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--gap", type=float, default=120.0, help="tip-to-tip distance between the arm ends")
p.add_argument("--tube-dia", type=float, default=12.5, help="arm tube diameter (scan reads 10.5-13; cup is this + 2)")
p.add_argument("--cup-depth", type=float, default=4.5, help="how far each cup slides over its arm (less than tip-to-knob)")
p.add_argument("--travel", type=float, default=24.0, help="plunger stroke")
p.add_argument("--preload", type=float, default=6.0, help="how much shorter than relaxed the roller sits when fitted")
p.add_argument("--fit", type=float, default=0.3, help="radial play between sliding parts")
a = p.parse_args()

SEG = 128
OD = 26.0                       # body; roll cores are about 42 mm inside
BORE = 18.0
LIP_ID = 15.0
LIP = 3.0
SHAFT = LIP_ID - 2 * a.fit - 0.2  # plunger shaft passes the lip
HEAD = BORE - 1.0               # barb head: 1 mm catch on the lip, 0.5 radial play
HEAD_LEN = 8.0
CUP_ID = a.tube_dia + 2.0
CUP_OD = CUP_ID + 6.0
FLOOR = 3.0                     # between cup and bore

L_relaxed = a.gap + a.preload               # cup floor to cup floor
# Plunger (own z: cup floor at cup_depth, shoulder at Ls - HEAD_LEN) sits reversed in
# the body. Relaxed, its shoulder rests on the lip; squeezed, its cup meets the mouth.
Ls = a.travel + HEAD_LEN + LIP + a.cup_depth + FLOOR + 2
B = L_relaxed + LIP + HEAD_LEN + 2 * a.cup_depth - Ls


def revolve(pts):
    """Solid of revolution about z from a (r, z) outline."""
    return Manifold.revolve(CrossSection([pts]), SEG)


def body():
    z0 = a.cup_depth + FLOOR    # bore starts here
    outer = revolve([(0, 0), (CUP_OD / 2, 0), (OD / 2, z0 + 2), (OD / 2, B), (0, B)])
    cup = revolve([(0, -1), (CUP_ID / 2 + 0.8, -1), (CUP_ID / 2, 1), (CUP_ID / 2, a.cup_depth - 1),
                   (CUP_ID / 2 - 1, a.cup_depth), (0, a.cup_depth)])
    bore = revolve([(0, z0), (BORE / 2, z0), (BORE / 2, B - LIP), (LIP_ID / 2, B - LIP),
                    (LIP_ID / 2, B + 1), (0, B + 1)])
    mouth = revolve([(LIP_ID / 2, B - 0.8), (LIP_ID / 2 + 0.8, B + 0.01), (0, B + 0.01), (0, B - 0.8)])
    return outer - cup - bore - mouth


def plunger():
    cup_h = a.cup_depth + FLOOR
    outer = revolve([(0, 0), (CUP_OD / 2, 0), (CUP_OD / 2, cup_h), (SHAFT / 2, cup_h + 2),
                     (SHAFT / 2, Ls - HEAD_LEN), (HEAD / 2, Ls - HEAD_LEN),
                     (HEAD / 2, Ls - 3), (SHAFT / 2 - 0.6, Ls), (0, Ls)])
    cup = revolve([(0, -1), (CUP_ID / 2 + 0.8, -1), (CUP_ID / 2, 1), (CUP_ID / 2, a.cup_depth - 1),
                   (CUP_ID / 2 - 1, a.cup_depth), (0, a.cup_depth)])
    # Hollow, split tail: four fingers flex in to pass the lip.
    split = Ls - (a.cup_depth + FLOOR) - 1.5
    hollow = Manifold.cylinder(split + 1, 5.2, 5.2, SEG).translate((0, 0, Ls - split))
    slots = Manifold()
    for ang in (0, 90):
        slots += Manifold.cube((HEAD + 2, 3.0, split + 1)).translate((-(HEAD + 2) / 2, -1.5, Ls - split)).rotate((0, 0, ang))
    return outer - cup - hollow - slots


SPRING_W = 13.0   # across; with SPRING_T its diagonal (14.3) passes the 15 mm lip
SPRING_T = 6.0    # thickness; printed lying flat, so it bends within its layers
BEAM = 1.2        # 3 perimeters at 0.4
PITCH = 3.8
PAD = 2.5


def spring(free_len):
    """Flat serpentine spring: straight beams joined by U-bends, printed flat."""
    n = max(4, round((free_len - 2 * PAD + BEAM) / PITCH))  # gaps
    pitch = (free_len - 2 * PAD + BEAM) / n
    r_out = pitch / 2 + BEAM / 2
    half = SPRING_W / 2 - r_out          # beam centreline half-length
    shape = rect(0, -SPRING_W / 2, PAD, SPRING_W / 2) + rect(free_len - PAD, -SPRING_W / 2, free_len, SPRING_W / 2)
    xs = [PAD - BEAM / 2 + i * pitch for i in range(n + 1)]
    for x in xs:
        shape += rect(x - BEAM / 2, -half, x + BEAM / 2, half)
    for i in range(n):
        sgn = 1 if i % 2 == 0 else -1
        cx, cy = xs[i] + pitch / 2, sgn * half
        ring = circle(cx, cy, r_out) - circle(cx, cy, pitch / 2 - BEAM / 2)
        keep = rect(cx - r_out - 1, min(cy, cy + sgn * (r_out + 1)), cx + r_out + 1, max(cy, cy + sgn * (r_out + 1)))
        shape += ring ^ keep
    spring.gaps, spring.pitch = n, pitch
    return Manifold.extrude(shape, SPRING_T)


def rect(u0, v0, u1, v1):
    return CrossSection([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]])


def circle(u, v, r, n=64):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return CrossSection([list(zip(u + r * np.cos(t), v + r * np.sin(t)))])


# Spring room in the fitted roller, then free length with a little extra push.
room_relaxed = (B - LIP - HEAD_LEN) - (a.cup_depth + FLOOR)
spring_free = round(room_relaxed + 3, 1)

out = Path(a.out_dir)
out.mkdir(parents=True, exist_ok=True)
for name, m in [("body", body()), ("plunger", plunger()), ("spring", spring(spring_free))]:
    g = m.to_mesh()
    t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)
    assert t.is_watertight, name
    assert len(m.decompose()) == 1, f"{name} is not one piece"
    t.export(out / f"{name}.stl")
    print(f"{name:8s} size {np.round(t.extents, 1)} vol {t.volume / 1000:.1f} cm3")
lo = L_relaxed - a.travel + 2 * a.cup_depth + 1   # squeezed rim-to-rim must pass between the tips
print(f"relaxed {L_relaxed:.0f} mm cup-to-cup, fully squeezed {L_relaxed - a.travel:.0f}; "
      f"fits gaps about {lo:.0f}-{L_relaxed - 2:.0f} mm")
print(f"spring free {spring_free} mm, {spring.gaps} gaps of {spring.pitch - BEAM:.2f} mm; closes "
      f"{(3 + a.preload) / spring.gaps:.2f} mm/gap fitted, {(3 + a.travel) / spring.gaps:.2f} at full squeeze")
