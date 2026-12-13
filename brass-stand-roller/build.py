"""Spring-loaded toilet paper roller for the brass stand (scan 2026-12-12).

The stand's top loop ends in two hollow brass arms whose open tips face each
other across the front opening, about 118 mm apart. The roller spans that gap
like a wall holder's roller: a tapered pin on each end goes into an arm's
hole, and a spring inside pushes the plunger out. Squeeze it shorter to fit
or remove it.

The pins taper, so they seat in any hole from about the tip diameter up to
the base diameter. The scan shows the left hole at about 8.5-9 mm. A hole
bigger than the base lets the pin go in fully, and then the end face rests
on the tube's end.

Parts (no supports):
  body.stl     tube with the fixed pin and a lip that keeps the plunger in;
               printed lip end down, pin up
  plunger.stl  sliding pin; its split tail snaps past the lip; printed tail
               down, pin up
  spring.stl   flat zigzag spring (PETG), printed flat

All sizes in mm. Run:

    python build.py --out-dir out --gap 118
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--gap", type=float, default=118.0, help="distance between the two arm-tip faces")
p.add_argument("--pin-len", type=float, default=7.0, help="how far each pin reaches into its hole")
p.add_argument("--pin-base", type=float, default=8.4, help="pin diameter at the end face")
p.add_argument("--pin-tip", type=float, default=5.0, help="pin diameter at its tip")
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
END_D = 16.0                    # end faces; they rest on the arm tubes (about 12.5 mm)
END = 4.0                       # solid end of the body, between face and bore
COLLAR = 4.0                    # solid end of the plunger
TAPER = 2.0                     # plunger collar down to the shaft, 45 degrees

L_relaxed = a.gap + a.preload   # end face to end face
# Plunger (own z: face at 0, head end at Ls) sits reversed in the body. Relaxed,
# its shoulder rests on the lip; squeezed, its collar taper meets the mouth.
Ls = a.travel + HEAD_LEN + LIP + COLLAR + TAPER
B = L_relaxed + LIP + HEAD_LEN - Ls


def revolve(pts):
    """Solid of revolution about z from a (r, z) outline."""
    return Manifold.revolve(CrossSection([pts]), SEG)


def pin():
    """Tapered pin pointing down -z from the end face at z=0, rounded tip."""
    r0, r1, L = a.pin_base / 2, a.pin_tip / 2, a.pin_len
    return revolve([(0, -L), (r1 - 0.6, -L), (r1, -L + 0.6), (r0, 0), (r0, 0.5), (0, 0.5)])


def body():
    outer = revolve([(0, 0), (END_D / 2, 0), (OD / 2, 6), (OD / 2, B), (0, B)])
    bore = revolve([(0, END), (BORE / 2, END), (BORE / 2, B - LIP), (LIP_ID / 2, B - LIP),
                    (LIP_ID / 2, B + 1), (0, B + 1)])
    mouth = revolve([(LIP_ID / 2, B - 0.8), (LIP_ID / 2 + 0.8, B + 0.01), (0, B + 0.01), (0, B - 0.8)])
    return outer - bore - mouth + pin()


def plunger():
    outer = revolve([(0, 0), (END_D / 2, 0), (END_D / 2, COLLAR), (SHAFT / 2, COLLAR + TAPER),
                     (SHAFT / 2, Ls - HEAD_LEN), (HEAD / 2, Ls - HEAD_LEN),
                     (HEAD / 2, Ls - 3), (SHAFT / 2 - 0.6, Ls), (0, Ls)])
    # Hollow, split tail: four fingers flex in to pass the lip.
    start = COLLAR + TAPER + 0.5
    split = Ls - start
    hollow = Manifold.cylinder(split + 1, 5.2, 5.2, SEG).translate((0, 0, start))
    slots = Manifold()
    for ang in (0, 90):
        slots += Manifold.cube((HEAD + 2, 3.0, split + 1)).translate((-(HEAD + 2) / 2, -1.5, start)).rotate((0, 0, ang))
    return outer - hollow - slots + pin()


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


def upside_down(m):
    """Flip so the end that was at the top of z sits on the bed."""
    m = m.rotate((180, 0, 0))
    return m.translate((0, 0, -m.bounding_box()[2]))


# Spring room in the relaxed roller, then free length with a little extra push.
room_relaxed = (B - LIP - HEAD_LEN) - END
spring_free = round(room_relaxed + 3, 1)

out = Path(a.out_dir)
out.mkdir(parents=True, exist_ok=True)
for name, m in [("body", upside_down(body())), ("plunger", upside_down(plunger())), ("spring", spring(spring_free))]:
    g = m.to_mesh()
    t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)
    assert t.is_watertight, name
    assert len(m.decompose()) == 1, f"{name} is not one piece"
    t.export(out / f"{name}.stl")
    print(f"{name:8s} size {np.round(t.extents, 1)} vol {t.volume / 1000:.1f} cm3")
squeezed = L_relaxed - a.travel
lo = squeezed + 2 * a.pin_len + 1   # pin tip to pin tip must pass between the arm faces
print(f"relaxed {L_relaxed:.0f} mm face-to-face, fully squeezed {squeezed:.0f}; "
      f"fits gaps about {lo:.0f}-{L_relaxed - 1:.0f} mm with the pins fully in, "
      f"and up to {L_relaxed + a.pin_len - 3:.0f} with at least 3 mm of pin in")
print(f"spring free {spring_free} mm, {spring.gaps} gaps of {spring.pitch - BEAM:.2f} mm; closes "
      f"{(3 + a.preload) / spring.gaps:.2f} mm/gap fitted, {(3 + a.travel) / spring.gaps:.2f} at full squeeze")
