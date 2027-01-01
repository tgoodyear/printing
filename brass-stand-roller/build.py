"""Spring-loaded toilet paper roller for the brass stand (scan 2026-12-12).

The stand's top loop ends in two hollow brass arms whose open tips face each
other across the front opening, about 118 mm apart. The roller spans that gap
like a wall holder's roller: a round pin on each end goes into an arm's
hole, and a spring inside pushes the plunger out. Squeeze it shorter to fit
or remove it.

Version 4 is two telescoping tubes. The plunger is a cup that slides inside
the body's bore on a guide at least 48 mm long, and a screw-on cap with a lip keeps it in.
Half the roll's weight goes through the plunger end; the guide and the cap's
lip carry it on solid walls, so nothing thin bends under it. Version 3's
plunger had a split tail that snapped past a lip, and with the roller fitted
the lip bore on that split section; one of its fingers cracked.

The pins are straight cylinders with a short chamfer at the tip. A side load
on a straight pin pushes square against the hole wall, so it cannot squeeze
the spring and walk the pin out the way a tapered pin can.

Parts (no supports):
  body.stl     tube with the fixed pin, a threaded open end; printed open end
               down, pin up
  plunger.stl  sliding cup with the other pin; printed open end down, pin up
  cap.stl      threaded ring whose lip stops the plunger; printed lip down
  spring.stl   flat zigzag spring, printed flat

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
p.add_argument("--pin-len", type=float, default=10.0, help="how far each pin reaches into its hole")
p.add_argument("--pin-d", type=float, default=7.5, help="pin diameter")
p.add_argument("--pin-chamfer", type=float, default=1.0, help="45 degree lead-in chamfer at the pin tip")
p.add_argument("--travel", type=float, default=20.0, help="plunger stroke; with one pin in its hole, the other must clear its arm")
p.add_argument("--preload", type=float, default=5.0, help="how much shorter than relaxed the roller sits when fitted")
p.add_argument("--spring-profile", choices=("v4", "petg-30"), default="v4",
               help="stock v4 or experimental higher-preload PETG spring")
p.add_argument("--spring-pitch", type=float, help="target beam spacing, overrides the spring profile")
p.add_argument("--spring-squeeze", type=float, help="extra free spring length, overrides the spring profile")
p.add_argument("--fit", type=float, default=0.4, help="radial play between sliding parts")
p.add_argument("--thread-fit", type=float, default=0.4, help="radial play in the cap's thread")
a = p.parse_args()

# Only the active bends change width. Keep the end pads and their cone seats fixed.
pitch, squeeze, FLEX_W = (3.3, 6.0, 12.8) if a.spring_profile == "petg-30" else (3.0, 4.0, 13.0)
if a.spring_pitch is None:
    a.spring_pitch = pitch
if a.spring_squeeze is None:
    a.spring_squeeze = squeeze

SEG = 128
OD = 30.0                       # body; roll cores are about 42 mm inside
BORE = 22.0
GUIDE = BORE - 2 * a.fit        # plunger's sliding guide
SHAFT = 18.4                    # plunger where it passes the cap's lip
LIP_ID = SHAFT + 2 * a.fit      # catches the guide by (GUIDE - LIP_ID) / 2 = 1.0 per side
LIP = 3.0
CUP = 15.0                      # plunger's hollow; the spring's diagonal is 14.3
END_D = 16.0                    # end faces; they rest on the arm tubes (about 13 mm)
END = 4.0                       # solid body end at the axis, below the bore's cone
SOLID = 8.0                     # solid plunger end at the axis, below its cup's cone
PITCH_T, DEPTH_T, LEN_T = 3.0, 1.2, 10.0   # cap thread: 45-degree flanks, 3.3 turns
CAP_OD = 36.0

L_relaxed = a.gap + a.preload   # end face to end face
B = 84.0                        # body length: face to the threaded end; the cap's lip sits on it
# Relaxed, the plunger's guide shoulder rests on the lip (body z = B).
SHOULDER = L_relaxed - B        # plunger: face to shoulder
# Plunger length: squeezed by the stroke and 2 more, its open end (chamfered to
# GUIDE/2 - 0.6) meets the body's cone. The longer the plunger, the longer its guide.
Ls = L_relaxed - (a.travel + 2) - (END + GUIDE / 2 - 0.6)


def revolve(pts):
    """Solid of revolution about z from a (r, z) outline."""
    return Manifold.revolve(CrossSection([pts]), SEG)


def pin():
    """Straight pin pointing down -z from the end face at z=0, chamfered tip."""
    r, c, L = a.pin_d / 2, a.pin_chamfer, a.pin_len
    return revolve([(0, -L), (r - c, -L), (r, -L + c), (r, 0.5), (0, 0.5)])


def thread(r_crest, z0, length, extra=0.0):
    """Single-start right-hand thread solid, 45-degree flanks, from z0 up by length.

    Its cross-section's radius runs once round the thread profile per turn, and the
    twisted extrusion turns that into a helix. extra grows it radially (for the
    cap's cavity).
    """
    n = 360
    fl = DEPTH_T / PITCH_T                   # each flank's share of the pitch
    flat = (1 - 2 * fl) / 2
    pts = []
    for i in range(n):
        f = i / n
        if f < flat:
            h = 0.0
        elif f < flat + fl:
            h = (f - flat) / fl
        elif f < 2 * flat + fl:
            h = 1.0
        else:
            h = 1 - (f - 2 * flat - fl) / fl
        r = r_crest - DEPTH_T + DEPTH_T * h + extra
        t = 2 * np.pi * f
        pts.append((r * np.cos(t), r * np.sin(t)))
    turns = length / PITCH_T
    m = Manifold.extrude(CrossSection([pts]), length, int(turns * 48), 360 * turns)
    # Turn it so its phase depends only on height: the body's thread and the cap's
    # cavity start at different heights but must line up.
    return m.rotate((0, 0, 360 * z0 / PITCH_T)).translate((0, 0, z0))


def body():
    outer = revolve([(0, 0), (END_D / 2, 0), (OD / 2, 7), (OD / 2, B - LEN_T), (0, B - LEN_T)])
    # Thread, with its first turn cut back at 45 degrees so it starts clean.
    lead = revolve([(0, B - LEN_T - 1), (OD / 2 + 1, B - LEN_T - 1), (OD / 2 + 1, B - 2.2),
                    (OD / 2 - DEPTH_T, B), (0, B)])
    threaded = thread(OD / 2, B - LEN_T - 0.5, LEN_T + 0.5) ^ lead
    threaded += Manifold.cylinder(LEN_T, OD / 2 - DEPTH_T + 0.01, OD / 2 - DEPTH_T + 0.01, SEG).translate((0, 0, B - LEN_T))
    bore = revolve([(0, END), (BORE / 2, END + BORE / 2), (BORE / 2, B - 0.6), (BORE / 2 + 0.6, B),
                    (BORE / 2 + 0.6, B + 1), (0, B + 1)])
    return outer + threaded - bore + pin()


def cap():
    """Threaded ring, in body coordinates: thread over z B-LEN_T..B, lip above B."""
    z0, z1 = B - LEN_T, B + LIP
    ring = Manifold.cylinder(z1 - z0, CAP_OD / 2, CAP_OD / 2, SEG).translate((0, 0, z0))
    cavity = thread(OD / 2, z0 - 1.5, LEN_T + 1.5, extra=a.thread_fit)
    entry = revolve([(0, z0 - 0.01), (OD / 2 + a.thread_fit + 0.8, z0 - 0.01), (OD / 2 + a.thread_fit - 0.4, z0 + 1.2),
                     (0, z0 + 1.2)])
    hole = revolve([(0, z0 - 1), (LIP_ID / 2, z0 - 1), (LIP_ID / 2, z1 - 0.6), (LIP_ID / 2 + 0.6, z1 + 0.01),
                    (0, z1 + 0.01)])
    grips = Manifold()
    for i in range(20):
        t = 2 * np.pi * i / 20
        grips += Manifold.cylinder(z1 - z0 + 2, 0.9, 0.9, 24).translate((CAP_OD / 2 * np.cos(t), CAP_OD / 2 * np.sin(t), z0 - 1))
    return ring - cavity - entry - hole - grips


def plunger():
    """In its own z: end face at 0, open end at Ls."""
    outer = revolve([(0, 0), (END_D / 2, 0), (SHAFT / 2, SHAFT / 2 - END_D / 2), (SHAFT / 2, SHOULDER),
                     (GUIDE / 2, SHOULDER), (GUIDE / 2, Ls - 0.6), (GUIDE / 2 - 0.6, Ls), (0, Ls)])
    # The cup's mouth flares so a spring that bows in the body's bore slides back in.
    cup = revolve([(0, SOLID), (CUP / 2, SOLID + CUP / 2), (CUP / 2, Ls - 1.5), (CUP / 2 + 1.5, Ls + 0.01),
                   (CUP / 2 + 1.5, Ls + 1), (0, Ls + 1)])
    return outer - cup + pin()


SPRING_W = 13.0   # across; with SPRING_T its diagonal (14.3) fits the plunger's 15 mm cup
SPRING_T = 6.0    # thickness; printed lying flat, so it bends within its layers
BEAM = 1.2        # 3 perimeters at 0.4
PAD = 2.5


def spring(free_len):
    """Flat serpentine spring: straight beams joined by U-bends, printed flat."""
    n = max(4, round((free_len - 2 * PAD + BEAM) / a.spring_pitch))  # gaps
    pitch = (free_len - 2 * PAD + BEAM) / n
    r_out = pitch / 2 + BEAM / 2
    half = FLEX_W / 2 - r_out          # beam centreline half-length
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


# The spring's corners sit on the cones at the ends of the body's bore and the
# plunger's cup, at the radius of its diagonal.
diag = float(np.hypot(SPRING_W, SPRING_T)) / 2
room_relaxed = (L_relaxed - (SOLID + diag)) - (END + diag)
spring_free = round(room_relaxed + a.spring_squeeze, 1)
# Squeezed, the plunger stops when its open end (chamfered to GUIDE/2 - 0.6)
# meets the body's cone.
stop = L_relaxed - Ls - (END + GUIDE / 2 - 0.6)

if __name__ == "__main__":
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = [("body", upside_down(body())), ("plunger", upside_down(plunger())), ("cap", upside_down(cap())),
             ("spring", spring(spring_free))]
    for name, m in parts:
        g = m.to_mesh()
        t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)
        assert t.is_watertight, name
        assert len(m.decompose()) == 1, f"{name} is not one piece"
        t.export(out / f"{name}.stl")
        print(f"{name:8s} size {np.round(t.extents, 1)} vol {t.volume / 1000:.1f} cm3")
    if DEPTH_T - a.thread_fit < 0.6:
        raise SystemExit(f"the cap's thread overlaps the body's by only {DEPTH_T - a.thread_fit:.2f} mm; use a smaller --thread-fit")
    if (GUIDE - LIP_ID) / 2 < 0.6:
        raise SystemExit(f"the cap's lip catches the plunger's guide by only {(GUIDE - LIP_ID) / 2:.2f} mm per side; use a smaller --fit")
    if stop < a.travel + 2 - 1e-6:
        raise SystemExit(f"the plunger stops after {stop:.1f} mm, but fitting needs {a.travel} and 2 to spare")
    if (L_relaxed - stop) - (B + LIP) < 3:
        raise SystemExit("fully squeezed, the plunger's end face would reach the cap")
    # The spring's gaps must not close at the plunger's hard stop.
    closing_room = spring.gaps * (spring.pitch - BEAM)
    needed = a.spring_squeeze + stop
    if closing_room < needed:
        raise SystemExit(f"spring bottoms out: its gaps close {closing_room:.1f} mm in all but the stop needs "
                         f"{needed:.1f}; use a larger --spring-pitch or less --travel")
    # Fitting: one pin goes fully into its hole, then the roller is squeezed until
    # the other pin's tip clears its arm (1 mm spare), lined up and let go.
    need = L_relaxed + a.pin_len + 1 - a.gap
    if need > a.travel:
        raise SystemExit(f"fitting needs {need:.0f} mm of squeeze but the stroke is {a.travel}")
    lo = L_relaxed + a.pin_len + 1 - a.travel
    print(f"relaxed {L_relaxed:.0f} mm face-to-face; fitting takes {need:.0f} mm of squeeze, the stroke is "
          f"{a.travel:.0f} and the hard stop {stop:.1f}; fits gaps about {lo:.0f}-{L_relaxed - 1:.0f} mm with the pins fully in")
    print(f"plunger guide overlap with the body: {B - (L_relaxed - Ls):.0f} mm relaxed; "
          f"shaft showing between cap and end face when fitted: {a.gap - (B + LIP):.0f} mm")
    print(f"spring free {spring_free} mm, {spring.gaps} gaps of {spring.pitch - BEAM:.2f} mm; closes "
          f"{(a.spring_squeeze + a.preload) / spring.gaps:.2f} mm/gap fitted, "
          f"{(a.spring_squeeze + a.preload + a.pin_len) / spring.gaps:.2f} with one pin pushed out of its hole, "
          f"{needed / spring.gaps:.2f} at the hard stop")
