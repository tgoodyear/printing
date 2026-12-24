"""Card wrestler: a chunky cowboy wrestler who holds a gift card out in front.

An original character, sculpted from blended shapes (sdf.py) and meshed:
big head with wraparound shades, a horseshoe moustache, a strand-cut beard
and long hair down to his shoulders; a fringed vest with flames and
lettering, championship belt, trunks and laced boots with turned-down cuffs.

The parts:
- body: printed standing. A split peg sticks out of each shoulder face, and
  there is a socket in the top of the head for the hat's pin.
- arm-left, arm-right: each turns on its shoulder peg, which grips the round
  socket in the arm hard enough to hold a pose. A lip on the peg's tip clicks
  into a wider chamber at the end of the socket so the arm can't pull off.
  Each fist has a slot on its inner side. With both arms at the same angle
  the slots line up, and a card's short edges slide into them.
- hat: printed upright on its brim, which rolls up at the sides. --hat picks
  one of the designs in hats.py.
- pin: printed lying down. One end stays in the hat and the other clicks into
  the head, and a firm pull takes the hat off again.
- gauge: a block with the head's socket, to try the hat's fit on.

The figure stands on +z, faces +y, and its shoulders turn about the x axis.
Arms are written turned for printing: lying on their flat inner face, with the
socket and the card's slot opening onto the bed.

Each part is written whole, for printing in one colour. --pieces-dir also writes
it cut into one mesh per colour, which colour_plate.py slices.

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold, OpType

import hats
import sdf
import shades
import vest
from sdf import Field, capsule, chain, cone, ecyl, ellipsoid, rbox, rot, sphere, torus

p = argparse.ArgumentParser()
p.add_argument("--out-dir", help="write each part as one STL here")
p.add_argument("--pieces-dir", help="write each part's colour pieces here, as <part>-<piece>.stl")
p.add_argument("--tolerance", type=float, default=0.04, help="how far simplifying the parts in --out-dir may move their surface")
p.add_argument("--card-width", type=float, default=85.6, help="width of the card, ISO ID-1 by default")
p.add_argument("--card-thick", type=float, default=0.76, help="thickness of the card")
p.add_argument("--slot", type=float, default=1.2, help="width of the slot in each fist")
p.add_argument("--peg", type=float, default=4.0, help="radius of each shoulder socket")
p.add_argument("--squeeze", type=float, default=0.05, help="how much wider each peg is than its socket, for grip")
p.add_argument("--lip", type=float, default=0.15, help="how far the lip on each peg's tip stands proud")
p.add_argument("--mouth", choices=["shout", "grin", "smile", "stern", "snarl", "smirk"], default="stern", help="the mouth's expression")
p.add_argument("--heel", type=float, default=4.0, help="how far the boot soles reach further back, mm, for a steadier stance")
p.add_argument("--hat", choices=hats.STYLES, default="flames", help="which hat")
p.add_argument("--hat-size", type=float, default=0.82, help="the hat's size against its drawn 77 mm width; the pin's socket keeps its size")
p.add_argument("--shades", choices=shades.STYLES, default="glint", help="the pattern on the sunglasses' lenses")
p.add_argument("--forehead", type=float, default=4.0, help="how much higher the hat sits, for a taller forehead")
p.add_argument("--shorts", type=float, default=20.2, help="height of the trunks' hem, mm; the crotch is at about 23 and the boots end at 17.9")
p.add_argument("--hat-drop", type=float, default=2.0, help="how much deeper the head goes into the hat, so the hat sits lower on the same head")
p.add_argument("--gap", type=float, default=0.4, help="gap between arm and body")
p.add_argument("--res", type=float, default=0.25, help="grid spacing for the sculpted surfaces")
a = p.parse_args()

SEG = 96
G = a.gap
SH_Z = 56.0                  # shoulder axis height
BODY_X = 27.0                # each shoulder face of the body
ARM_IN = BODY_X + G          # each arm's flat inner face
PEG_LEN = 12.5               # peg from the shoulder face to its tip
ARM_CUT = 45.5               # each arm's outer side is cut flat here
HAND_Y, HAND_Z = 28.0, 32.0  # where the card's plane and middle sit with the arms at rest
HEAD = (0.0, 2.0, 84.0)      # centre of the head
hats.set_drop(a.hat_drop)
HAT_Z = 97.0 + a.forehead - a.hat_drop                 # underside of the hat's brim on the figure
HEAD_TOP = HAT_Z + hats.DOME + 1.0                     # top of the grids, over the dome that goes into the hat
PIN_Y = hats.CY * a.hat_size # the hat's pin
SLOT_BOTTOM = a.card_width / 2 + 0.5   # the slot runs 0.5 past the card's edge


def shape(f, lo, hi):
    return sdf.Shape(f, lo, hi)


# ---------------------------------------------------------------- body
vest_e = ellipsoid((0, -0.5, 51.0), (23.6, 15.6, 14.2))

VEST_LO, VEST_HI = (-25, -17, 36), (25, 17, 64)


def vest_f(x, y, z):
    """A shell over the chest, open at the front, its hem cut back at 45 degrees."""
    rn = np.sqrt((x / 23.6) ** 2 + ((y + 0.5) / 15.6) ** 2)
    hem = (39.5 + 23.6 * (rn - 0.76) - z) / np.sqrt(2)
    w = 8.0 + (62.5 - z) * 0.18
    opening = np.maximum(3.0 - y, np.abs(x) - w)
    return np.maximum(np.maximum(vest_e.f(x, y, z), z - 62.5), np.maximum(hem, -opening))


BODY = []      # the body's field, once it is sculpted
HAIR, KEEP, TEETH, MOUTH, TONGUE, LIPS = [], [], [], [], [], []   # shapes coloured as hair; shapes inside them that don't take it; the teeth


def body_field():
    F = Field((-BODY_X - 1, -26, -1), (BODY_X + 1, 28, HEAD_TOP), a.res)

    # Boots: sole, foot, shaft, turned-down cuff, laces.
    for s in (-1, 1):
        x = s * 10.5
        H = a.heel / 2                                                     # soles grow backward by --heel
        F.add([rbox((x, 3.5 - H, 2.2), (7.8, 12.0 + H, 2.2), 1.6)]
              + ([rbox((x, -6.0 - H, 3.6), (6.6, 3.0 + H, 3.6), 1.6)] if a.heel else [])   # a heel to carry the longer sole
              + [
               ellipsoid((x, 5.0, 5.0), (7.6, 11.2, 5.0)),
               cone((x, -1.0, 5.0), (x, -0.5, 16.0), 7.6, 7.4)], k=2.0)
        F.add(cone((x, -0.5, 14.0), (x, -0.5, 17.6), 8.2, 8.7), k=0.6)
        F.cut(torus((x, -0.5, 14.6), 8.4, 0.45), k=0.3)
        for z in (7.5, 10.0, 12.5):
            F.add([capsule((x - 2.6, 6.9, z - 1.0), (x + 2.6, 6.9, z + 1.0), 0.6),
                   capsule((x + 2.6, 6.9, z - 1.0), (x - 2.6, 6.9, z + 1.0), 0.6)], k=0.2)
        slab, core = rbox((x, 3.5 - H, 4.6), (8.4, 12.6 + H, 0.35)), rbox((x, 3.5 - H, 4.6), (7.0, 10.8 + H, 1.0), 1.5)
        F.cut(shape(lambda X, Y, Z, slab=slab, core=core: np.maximum(slab.f(X, Y, Z), -core.f(X, Y, Z)), slab.lo, slab.hi),
              k=0.2)                                                       # line where sole meets upper, on the surface only

    # Legs and knees.
    for s in (-1, 1):
        x = s * 10.3
        F.add([cone((x, -0.5, 17.0), (x, -0.5, 28.0), 7.4, 9.4),
               ellipsoid((x, 3.0, 20.0), (5.5, 4.5, 4.5))], k=2.5)

    # Trunks: down past the crotch to a hem round each leg that stands 0.6 mm out, its underside at 45 degrees,
    # with a stitch line above it.
    F.add(ellipsoid((0, 0, 31.0), (18.5, 12.5, 7.5)), k=3.0)
    for s in (-1, 1):
        def leg(x, y, z, cx=s * 10.3):
            out = np.hypot(x - cx, y + 0.5) - (7.4 + (z - 17.0) * 2.0 / 11.0)       # how far out from the leg
            proud = 0.6 - 1.2 * np.clip((z - a.shorts - 1.8) / 3.0, 0, 1)       # fading into the hip
            return np.maximum(np.maximum(out - proud, (a.shorts + out - z) / np.sqrt(2)), z - 28.0)
        F.add(shape(leg, (s * 10.3 - 11, -12, a.shorts - 1), (s * 10.3 + 11, 11, 29)), k=0.3)
        z = a.shorts + 1.7
        F.cut(torus((s * 10.3, -0.5, z), 8.0 + (z - 17.0) * 2.0 / 11.0, 0.35), k=0.15)

    # Torso: chest, belly, lats, pecs, abs.
    F.add([ellipsoid((0, 0, 51.0), (22.0, 14.0, 13.0)),
           ellipsoid((0, 1.0, 40.0), (17.5, 12.0, 9.0))], k=6.0)
    F.add([ellipsoid((s * 17.0, -3.0, 50.0), (7.0, 9.0, 10.0)) for s in (-1, 1)], k=5.0)
    F.add([ellipsoid((s * 9.0, 10.0, 54.5), (9.5, 5.0, 6.2), rot(0, 0, s * 8)) for s in (-1, 1)], k=3.0)
    F.add([ellipsoid((s * 3.7, 11.6, z), (3.2, 1.8, 1.9)) for s in (-1, 1) for z in (47.0, 43.2)], k=1.2)

    # Shoulders, traps and neck.
    F.add([ellipsoid((s * 22.0, -1.0, 57.0), (8.5, 9.5, 8.5)) for s in (-1, 1)], k=4.0)
    F.add([cone((0, -3.0, 63.0), (s * 21.0, -2.0, 58.5), 7.5, 6.0) for s in (-1, 1)], k=4.0)
    F.add(cone((0, 0.0, 58.0), (0, 1.0, 72.0), 12.0, 11.0), k=3.0)

    # Vest: a shell over the chest, open at the front, its hem cut back at 45 degrees and fringed.
    F.add(shape(vest_f, VEST_LO, VEST_HI), k=0.4)
    for t in np.arange(-180, 180, 7.5):
        tr = np.radians(t)
        cx, cy = 23.9 * np.sin(tr), -0.5 + 15.9 * np.cos(tr)
        if (cy > 3.0 and abs(cx) < 10.5) or abs(vest.arc(cx, cy)[1]) < vest.BACK + 2:     # none on the opening or the lettering
            continue
        sx, sy = np.sin(tr), np.cos(tr)
        F.cut(capsule((cx, cy, 46.5), (cx - 2.0 * sx, cy - 2.0 * sy, 39.0), 0.55), k=0.2)

    # The back of the vest, squared up into a panel for its lettering.
    def panel(x, y, z):
        rn = np.sqrt((x / vest.RX) ** 2 + ((y - vest.CY) / vest.RY) ** 2)
        side = (rn - 0.99) * vest.RY
        return np.maximum(np.maximum(side, np.maximum(y + 3.0, z - 58.0)), (40.4 + side + 1.4 - z) / np.sqrt(2))
    F.add(shape(panel, (-25, -17, 39), (25, -3, 58)), k=0.8)

    vest.emboss(F)          # before the belt, which lies over it

    # Belt: band with a 45 degree underside, centre plate with rim and star, side plates, studs.
    band_c = ecyl((0, 0.5, 0), 20.6, 14.6, 33.5, 40.0)

    def band_f(x, y, z):
        rn = np.sqrt((x / 20.6) ** 2 + ((y - 0.5) / 14.6) ** 2)
        return np.maximum(band_c.f(x, y, z), (33.5 + 20.6 * (rn - 0.93) - z) / np.sqrt(2))
    F.add(shape(band_f, (-21, -15, 32), (21, 16, 41)), k=0.5)
    plate = ellipsoid((0, 13.0, 37.0), (12.5, 5.5, 9.0))
    F.add(shape(lambda x, y, z: np.maximum(plate.f(x, y, z), (29.5 + (y - 12.0) - z) / np.sqrt(2)),
                (-13, 7, 28), (13, 19, 46)), k=0.6)
    F.cut(ellipsoid((0, 21.0, 37.0), (9.5, 3.6, 6.6)), k=0.5)        # recess inside the rim
    F.add(star((0, 17.2, 37.4), 5.0, 2.1, 1.4), k=0.3)
    for i in range(12):
        t = 2 * np.pi * i / 12
        if np.cos(t) > -0.7:      # none along the plate's sloped underside
            F.add(sphere((11.0 * np.sin(t), 16.1 - 1.6 * np.sin(t) ** 2, 37.0 + 7.8 * np.cos(t)), 0.8), k=0.3)
    for s in (-1, 1):
        F.add(ellipsoid((s * 14.2, 10.7, 36.8), (4.8, 2.6, 4.6), rot(0, 0, s * 40)), k=0.6)
        F.add(sphere((s * 14.6, 12.4, 36.8), 1.1), k=0.3)
        for t in (60, 85, 110, 140, 165):
            tr = np.radians(t)
            F.add(sphere((s * 21.0 * np.sin(tr), 0.5 + 14.9 * np.cos(tr), 36.8), 0.75), k=0.2)

    # Head: skull, jaw, cheeks, brow.
    F.add([ellipsoid(HEAD, (18.0, 17.0, 19.0)),
           ellipsoid((0, 6.0, 74.0), (15.0, 13.0, 10.0))], k=4.0)
    F.add([sphere((s * 9.0, 14.0, 80.0), 5.5) for s in (-1, 1)], k=3.0)
    F.add(capsule((-11.0, 15.4, 93.0), (11.0, 15.4, 93.0), 2.4), k=2.0)
    if a.forehead:      # carry the skull up, nearly upright at the front
        F.add(ellipsoid((0, 1.6, 87.0 + a.forehead), (18.0, 17.2, 18.0)), k=3.0)
    # Angry brows, low in the middle, showing between the shades and the hat.
    brows = [chain([(s * 1.5, 18.2, 93.2), (s * 6.0, 17.6, 94.6), (s * 11.5, 15.4, 95.8)], [1.5, 1.6, 1.1])
             for s in (-1, 1)]
    F.add(brows, k=0.8)
    HAIR.extend(brows)
    F.cut(capsule((0, 19.2, 95.6), (0, 18.6, 97.4), 0.5), k=0.4)      # frown line between the brows

    # Hair: a mass round the back of the head and long locks down to the shoulders.
    HAIR.append(ellipsoid((0, -4.0, 83.0), (20.3, 16.5, 21.0)))
    F.add(HAIR[-1], k=2.0)
    if a.forehead:
        HAIR.append(ellipsoid((0, -4.6, 84.0 + a.forehead), (20.3, 16.5, 20.0)))
        F.add(HAIR[-1], k=2.0)
    # Locks flow out and back from under the hat and end in points on the shoulders and back.
    for t, flare in ((62, 4.0), (78, 6.0), (96, 7.0), (116, 6.5), (138, 5.5), (160, 4.5), (180, 4.0)):
        for s in ((-1, 1) if t < 180 else (1,)):
            tr = np.radians(t)
            ux, uy = s * np.sin(tr), np.cos(tr)          # outward from the head's axis
            pts, rad = [], []
            for z, R0, r in ((95.0, 14.0, 5.0), (85.0, 16.8, 6.4), (74.0, 18.6, 6.4), (65.0, 19.6, 4.8), (59.0, 19.2, 1.8)):
                R = R0 + (R0 - 14.0) * (flare - 4.0) / 8.0
                x = ux * R * 1.12
                x = np.clip(x, -(BODY_X - 1.0 - r * 0.3), BODY_X - 1.0 - r * 0.3)
                pts.append((x, -4.0 + uy * R * 0.95, z))
                rad.append(r)
            HAIR.append(chain(pts, rad))
            F.add(HAIR[-1], k=2.5)
            for side in (-1.8, 0.0, 1.8):     # strand lines along each lock's outer face
                vx, vy = -uy * side, ux * side
                q = [(x + ux * (r - 0.2) + vx, y + uy * (r - 0.2) + vy, z) for (x, y, z), r in zip(pts[:-1], rad[:-1])]
                F.cut(chain(q, [0.4] * len(q)), k=0.2)

    # Beard: full round the jaw, coming to a point on the chest, cut into strands.
    beard = [ellipsoid((0, 8.0, 70.5), (16.5, 13.0, 9.0)), cone((0, 13.0, 70.0), (0, 15.0, 62.5), 7.0, 3.0)]
    F.add(beard, k=3.0)
    HAIR.extend(beard)
    for t in np.arange(-72, 73, 9):
        tr = np.radians(t)
        pts = []
        for el in (30, 8, -14, -34):
            er = np.radians(el)
            pts.append((16.7 * np.cos(er) * np.sin(tr), 8.0 + 13.2 * np.cos(er) * np.cos(tr),
                        70.5 + 9.2 * np.sin(er)))
        F.cut(chain(pts, [0.45, 0.5, 0.5, 0.4]), k=0.25)

    for u, v, z in ((-3.2, 13.6, 62.6), (0.0, 15.0, 61.2), (3.2, 13.6, 62.6)):   # tufts at the beard's point
        HAIR.append(cone((u * 1.2, v - 1.0, z + 5.0), (u, v, z), 2.6, 0.9))
        F.add(HAIR[-1], k=1.0)

    # Face: nose, horseshoe moustache, open shouting mouth with teeth and tongue.
    nose = [cone((0, 17.5, 87.0), (0, 21.0, 81.0), 2.0, 3.0),
            sphere((-2.6, 19.5, 80.6), 2.2), sphere((2.6, 19.5, 80.6), 2.2)]
    F.add(nose, k=1.5)
    KEEP.extend(nose)
    for s in (-1, 1):
        HAIR.append(chain([(0, 20.6, 78.6), (s * 5.5, 20.2, 78.2), (s * 9.8, 17.6, 74.0), (s * 10.8, 15.6, 67.5)],
                          [2.9, 3.0, 2.5, 1.9]))
        F.add(HAIR[-1], k=1.2)
    mouth(F)

    F.add(shades.frame_shape(a.shades), k=0.15)

    # The top of the head: a low dome of hair for the hat to sit on.
    F.cut(shape(lambda x, y, z: (HAT_Z + hats.dome(x, y, PIN_Y) - z) * 0.85, (-30, -30, HAT_Z - 8), (30, 30, HAT_Z + 30)))
    return F


def star(c, r_out, r_in, depth):
    """A five point star standing in the xz plane, raised toward +y."""
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        t = np.pi / 2 + i * np.pi / 5
        pts.append((r * np.cos(t), r * np.sin(t)))
    pts = np.array(pts)
    c = np.array(c, float)

    def f(x, y, z):
        return np.maximum(poly_dist(x - c[0], z - c[2], pts), np.abs(y - c[1]) - depth)
    return shape(f, c - (r_out, depth, r_out), c + (r_out, depth, r_out))


def poly_dist(px, py, pts):
    """Signed distance to a 2D polygon (negative inside)."""
    px, py = np.broadcast_arrays(px, py)
    d = np.full(px.shape, np.inf)
    s = np.ones(px.shape)
    for i in range(len(pts)):
        ax, ay = pts[i - 1]
        bx, by = pts[i]
        ex, ey = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1, c2, c3 = py >= ay, py < by, ex * wy > ey * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def cyl_x(x0, x1, r, y=0.0, z=SH_Z):
    return Manifold.cylinder(x1 - x0, r, r, SEG).rotate((0, 90, 0)).translate((x0, y, z))


def revolve(pts):
    return Manifold.revolve(CrossSection([np.array(pts, dtype=float)]), SEG)


def box(lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    return Manifold.cube(tuple(hi - lo)).translate(tuple(lo))


def shoulder_peg(s):
    """A peg on the shoulder face, split front to back so its halves flex sideways, in the print's layers."""
    x0, x1 = BODY_X, BODY_X + PEG_LEN
    r = a.peg + a.squeeze / 2
    peg = cyl_x(x0 - 1, x1 - 2.5, r)
    tip = revolve([(0, 0), (r + a.lip, 0), (r + a.lip, 1.2), (r - 0.3, 2.5), (0, 2.5)])
    peg += tip.rotate((0, 90, 0)).translate((x1 - 2.5, 0, SH_Z))
    peg -= box((x1 - 10, -0.8, SH_Z - 10), (x1 + 1, 0.8, SH_Z + 10))
    return peg if s > 0 else peg.mirror((1, 0, 0))


def largest(m):
    return max(m.decompose(), key=lambda q: q.volume())


def body():
    F = body_field()
    BODY.append(F)
    m = largest(F.mesh())
    m = largest(m.trim_by_plane((1, 0, 0), -BODY_X).trim_by_plane((-1, 0, 0), -BODY_X).trim_by_plane((0, 0, 1), 0))
    for s in (-1, 1):
        m += shoulder_peg(s)
    return m - hats.head_cut().translate((0, PIN_Y, HAT_Z))


# ---------------------------------------------------------------- arms
def arm_field():
    """The right arm in place, arms at rest: upper arm down, forearm forward."""
    DZ = HAND_Z - 38.0            # the forearm and fist were drawn with the card's middle at z 38
    F = Field((ARM_IN - 1, -14, 20 + DZ), (ARM_CUT + 4, 38, 68), a.res)
    # Deltoid, with a round pad behind the socket.
    F.add([ellipsoid((34.0, 0.0, 56.5), (10.0, 10.5, 10.0)),
           shape(lambda x, y, z: np.maximum(np.sqrt(y ** 2 + (z - SH_Z) ** 2) - 8.6,
                                            np.maximum(ARM_IN - 1 - x, x - 34.0)),
                 (ARM_IN - 1, -9, SH_Z - 9), (34, 9, SH_Z + 9))], k=2.5)
    # Upper arm: bicep and tricep.
    F.add([cone((37.5, 0.0, 53.0), (39.0, -1.0, 39.0 + DZ), 7.6, 6.4),
           ellipsoid((38.8, 3.6, 47.0 + DZ / 2), (6.6, 5.6, 7.6 - DZ / 2)),
           ellipsoid((38.6, -4.0, 48.0 + DZ / 2), (6.2, 4.6, 8.2 - DZ / 2))], k=3.0)
    F.cut(capsule((44.6, 7.8, 50.0), (44.0, 6.5, 43.0 + DZ), 0.5), k=0.6)   # line along the bicep's outer edge
    F.cut(chain([(31.0, 8.6, 50.0), (36.5, 9.0, 48.0), (42.5, 7.2, 50.5), (45.0, 4.0, 53.0)], [0.6] * 4), k=0.7)  # deltoid edge
    F.add(ellipsoid((40.6, 5.4, 46.5 + DZ / 2), (4.6, 3.4, 4.6)), k=2.0)                               # bicep peak
    # Elbow and forearm.
    F.add([sphere((39.2, -1.6, 38.6 + DZ), 6.3),
           cone((39.6, 0.0, 38.6 + DZ), (40.8, 19.5, 38.0 + DZ), 6.3, 5.1),
           ellipsoid((40.2, 7.5, 39.6 + DZ), (6.6, 8.0, 6.4))], k=3.0)
    F.cut(capsule((39.6, 3.0, 45.2 + DZ), (40.6, 14.0, 43.6 + DZ), 0.45), k=0.5)
    F.add(ellipsoid((41.6, 5.0, 43.0 + DZ), (4.2, 6.0, 3.6)), k=1.5)                                   # brachioradialis
    for pts in ([(43.6, 2.0, 38.5), (45.0, 7.0, 37.0), (45.4, 12.0, 38.6), (45.0, 15.0, 37.8)],
                [(45.0, 7.0, 37.0), (45.6, 10.0, 34.8)]):                                            # veins
        F.add(chain([(x, y, z + DZ) for x, y, z in pts], [0.55] * len(pts)), k=0.4)
    # Taped wrist.
    F.add(shape(lambda x, y, z: np.maximum(np.sqrt((x - 40.8) ** 2 + (z - 38.0 - DZ) ** 2) - 6.0,
                                           np.maximum(14.5 - y, y - 21.5)),
                (34.5, 14.5, 31.5 + DZ), (47, 21.5, 44.5 + DZ)), k=0.4)
    for y in (16.8, 19.2):
        F.cut(torus((40.8, y, 38.0 + DZ), 6.15, 0.35, rot(90, 0, 0)), k=0.15)
    # Fist: back of the hand outward, knuckles forward, fingers curling round onto the inner side, thumb on top.
    F.add(rbox((42.6, 26.5, 38.0 + DZ), (4.4, 5.6, 6.8), 3.0), k=2.0)
    for z in (42.9 + DZ, 39.7 + DZ, 36.5 + DZ, 33.3 + DZ):
        F.add(chain([(44.2, 31.4, z), (40.0, 33.2, z), (37.4, 30.4, z), (37.2, 25.6, z)], [2.2, 1.95, 1.85, 1.6]),
              k=0.5)
        F.add(sphere((44.4, 31.8, z), 2.2), k=0.6)
    F.add(chain([(42.0, 23.5, 45.0 + DZ), (41.4, 29.0, 45.6 + DZ), (39.2, 32.6, 44.6 + DZ)], [2.6, 2.3, 2.0]), k=0.8)
    F.cut(capsule((38.5, 28.6, 46.6 + DZ), (38.0, 32.0, 46.2 + DZ), 0.35), k=0.2)  # thumbnail edge
    return F


def arm():
    m = largest(arm_field().mesh())
    m = m.trim_by_plane((1, 0, 0), ARM_IN).trim_by_plane((-1, 0, 0), -ARM_CUT)
    tip = BODY_X + PEG_LEN
    m -= cyl_x(ARM_IN - 1, tip + 0.4, a.peg)
    m -= cyl_x(tip - 2.9, tip + 0.4, a.peg + a.lip + 0.3)
    hw = a.slot / 2
    m -= box((0, HAND_Y - hw, HAND_Z - 14), (SLOT_BOTTOM, HAND_Y + hw, HAND_Z + 14))
    return m


# ---------------------------------------------------------------- colours
def ellipsoid_m(c, r):
    return Manifold.sphere(1.0, SEG).scale(r).translate(c)


def mouth(F):
    """The mouth, by --mouth. MOUTH holds the cavity, TEETH and TONGUE their pieces."""
    def tooth_row(cx, cy, z, half, n, h=0.8, curve=0.0):
        """A row of teeth as one bar, with gaps 0.45 mm wide (wider than a 0.42 mm line) between them."""
        bar = rbox((cx, cy, z), (half, 1.4, h), 0.4)
        TEETH.append(bar)
        KEEP.append(bar)
        F.add(bar, k=0.2)
        step = 2 * half / n
        F.cut([rbox((cx - half + step * i, cy + 1.5, z), (0.225, 0.6, h + 0.2)) for i in range(1, n)])
    if a.mouth == "shout":
        cav = ellipsoid((0, 21.8, 73.2), (6.8, 6.8, 3.9))
        F.cut(cav, k=0.8)
        MOUTH.append(cav)
        tooth_row(0, 17.6, 75.6, 4.4, 4)
        TONGUE.append(ellipsoid((0, 17.5, 71.4), (4.0, 3.0, 1.6)))
        KEEP.append(TONGUE[-1])
        F.add(TONGUE[-1], k=0.5)
    elif a.mouth == "grin":
        # A big grin: a row of upper teeth on an arc that turns up at the corners, each tooth set along the
        # curve of the face so the outer ones stand as proud as the middle ones.
        arc = lambda x: (21.0 - x * x / 26.0, 74.4 + 0.045 * x * x)       # (y of the face's front, z of the smile) at x
        cav = [ellipsoid((x, arc(x)[0] + 2.6, arc(x)[1] + 0.4), (2.6, 4.2, 2.0)) for x in np.linspace(-8.4, 8.4, 9)]
        F.cut(cav, k=0.8)
        MOUTH.extend(cav)
        w = 1.75                                                            # tooth pitch; gaps of 0.45 mm between
        # A lower lip in the skin colour under the teeth, so the beard doesn't swallow the smile.
        lip = chain([(x, arc(x)[0] - 0.4, arc(x)[1] - 1.1) for x in np.linspace(-7.6, 7.6, 7)], [0.6, 0.9, 1.05, 1.1, 1.05, 0.9, 0.6])
        KEEP.append(lip)
        LIPS.append(lip)
        F.add(lip, k=0.4)
        for row, dz, h in ((0, 0.6, 1.0),):                               # one row: the upper teeth
            for x in np.arange(-6.5 + row * w / 2, 6.6 - row * w / 2, w):
                y, z = arc(x)
                t = rbox((x, y - 1.9, z + dz), ((w - 0.45) / 2, 1.4, h), 0.5)
                TEETH.append(t)
                KEEP.append(t)
                F.add(t, k=0.15)
    elif a.mouth in ("smile", "stern"):
        # Closed mouth just under the moustache: a dark mouth line over a lower lip, its corners turned up
        # for the smile; for the stern look, set flat and pressed, corners a touch down.
        bend = 0.05 if a.mouth == "smile" else -0.02
        arc = lambda x: (21.0 - x * x / 26.0, 75.0 + bend * x * x)
        line = chain([(x, arc(x)[0] - 0.1, arc(x)[1]) for x in np.linspace(-7.4, 7.4, 9)], [0.45, 0.55, 0.6, 0.65, 0.65, 0.65, 0.6, 0.55, 0.45])
        F.cut(line, k=0.3)
        MOUTH.append(line)
        lip = chain([(x, arc(x)[0] - 0.45, arc(x)[1] - 1.05 - 0.012 * x * x) for x in np.linspace(-5.6, 5.6, 25)],
                    [0.25 + 0.6 * np.sqrt(1 - (x / 5.7) ** 2) for x in np.linspace(-5.6, 5.6, 25)])
        KEEP.append(lip)
        LIPS.append(lip)
        F.add(lip, k=0.4)
    elif a.mouth == "snarl":
        # One side curled up showing teeth; the other side closed.
        cav = [ellipsoid((2.6, 21.4, 74.2), (5.6, 5.8, 2.6), rot(0, 18, 0))]
        F.cut(cav, k=0.6)
        MOUTH.extend(cav)
        tooth_row(2.8, 17.8, 75.0, 3.6, 3, h=0.7)
        tooth_row(2.4, 17.4, 73.4, 3.0, 2, h=0.6)
        F.cut(capsule((-6.0, 20.0, 73.6), (-1.0, 20.8, 74.0), 0.45), k=0.3)
    else:   # smirk: closed, one corner up
        F.cut(chain([(-5.6, 19.8, 74.4), (-2.0, 20.8, 74.2), (2.0, 20.9, 74.6), (5.6, 19.9, 76.4)], [0.45, 0.55, 0.55, 0.45]), k=0.3)


def body_regions():
    """Solids that pick out each colour on the body, highest priority first."""
    front = lambda rx, rz, z, y0, y1: Manifold.cylinder(y1 - y0, 1, 1, SEG).scale((rx, rz, 1)).rotate((-90, 0, 0)).translate((0, y0, z))
    plate = front(13.1, 9.6, 37.0, 6.0, 30.0)
    star_m = Manifold.extrude(CrossSection([hats.star_pts(5.3, 0.45, cy=37.4)[::-1]]), 20).rotate((90, 0, 0)).translate((0, 30, 0))
    well = front(9.4, 6.5, 37.0, 14.0, 30.0) - star_m         # the plate's recess, dark round the star
    bosses = Manifold()
    for s in (-1, 1):
        bosses += Manifold.sphere(5.6, SEG).translate((s * 14.2, 10.7, 36.8))
        for t in (60, 85, 110, 140, 165):
            tr = np.radians(t)
            bosses += Manifold.sphere(1.05, 32).translate((s * 21.0 * np.sin(tr), 0.5 + 14.9 * np.cos(tr), 36.8))
    belt = plate + bosses
    strap = (box((-30, -30, 33.3), (30, 30, 40.6)) - belt) + well
    # The vest colours the whole torso from the belt to just under the hair's tips, open down the front.
    def vest_colour(x, y, z):
        rn = np.sqrt((x / 23.6) ** 2 + ((y + 0.5) / 15.6) ** 2)
        hem = (39.5 + 23.6 * (rn - 0.76) - z) / np.sqrt(2)
        w = 8.0 + (62.5 - z) * 0.18
        opening = np.maximum(3.0 - y, np.abs(x) - w)
        e = ellipsoid((0, -0.5, 50.0), (31.0, 18.0, 30.0)).f(x, y, z)
        # The lettered panel on the back reaches further down than the hem.
        hem = np.where((y < -3.0) & (np.abs(vest.arc(x, y)[1]) < vest.BACK + 1.2), np.minimum(hem, 40.6 - z), hem)
        return np.maximum(np.maximum(e, np.maximum(z - 57.0, hem)), -opening)
    vf = Field((-29, -20, 35), (29, 20, 59), 0.3)
    vf.add(shape(vest_colour, (-29, -20, 35), (29, 20, 59)))
    cloth = largest(vf.mesh(0.02))
    # Its pattern, a layer of the body's surface.
    F = BODY[-1]
    cut, (x, y, z) = vest.grid(F)
    tf = Field(vest.LO, vest.HI, F.h)
    tf.lo = np.array([x[0, 0, 0], y[0, 0, 0], z[0, 0, 0]])
    tf.d = np.maximum(np.maximum(F.d[cut] - 0.3, -vest.DEEP - F.d[cut]), vest.pattern(x, y, z)).astype(np.float32)
    tf.d[[0, -1]] = tf.d[:, [0, -1]] = tf.d[:, :, [0, -1]] = 1.0
    tf.n = np.array(tf.d.shape)
    trim_m = Manifold.batch_boolean([m for m in tf.mesh(0.02).decompose() if m.volume() > 0.8], OpType.Add)      # no specks
    lf, ff = Field(shades.LO, shades.HI, a.res), Field(shades.LO, shades.HI, a.res)
    lf.add(shades.lens_shape(a.shades))
    frame = shades.frame_shape(a.shades)
    ff.add(shape(lambda x, y, z: frame.f(x, y, z) - 0.15, frame.lo, frame.hi))
    trunks, boots = box((-30, -30, a.shorts), (30, 30, 33.3)), box((-30, -30, -1), (30, 30, 17.9))
    regions = [("lens", lf.mesh()), ("frame", ff.mesh()), ("strap", strap), ("belt", belt), ("vesttrim", trim_m), ("vest", cloth), ("trunks", trunks), ("boots", boots)]
    grow = lambda s, d: shape(lambda X, Y, Z, s=s: s.f(X, Y, Z) - d, tuple(np.array(s.lo) - d), tuple(np.array(s.hi) + d))
    if TONGUE:
        tg = Field((-6, 12, 68), (6, 22, 76), a.res)
        tg.add([grow(s, 0.3) for s in sdf.flat(TONGUE)])
        regions.append(("tongue", tg.mesh(0.02)))
    if TEETH:   # ahead of the hair, so the teeth keep their colour inside the beard
        tf = Field((-8, 13, 69), (8, 22, 78), a.res)
        tf.add([shape(lambda X, Y, Z, s=s: s.f(X, Y, Z) - 0.3, tuple(np.array(s.lo) - 0.3), tuple(np.array(s.hi) + 0.3))
                for s in sdf.flat(TEETH)])
        regions.append(("teeth", tf.mesh(0.02)))
    if MOUTH:   # the mouth's inside, dark like the hair
        mf = Field((-11, 12, 68), (11, 26, 80), a.res)
        mf.add([grow(s, 0.6) for s in sdf.flat(MOUTH)], k=0.5)
        m = mf.mesh(0.02)
        if LIPS:   # the lip keeps the skin colour where it borders the mouth
            lf = Field((-11, 12, 68), (11, 26, 80), a.res)
            lf.add([grow(s, 0.4) for s in sdf.flat(LIPS)])
            m = m - lf.mesh(0.02)
        regions.append(("mouth", m))
    regions.append(("hair", hair_region()))
    return regions


def hair_region():
    """The hair, locks, beard, moustache and brows, grown 2 mm to take in the grooves between locks and their blends with the skin,
    less the nose, teeth and tongue. body_field() has to have run, to fill HAIR and KEEP."""
    grow = lambda s, d: shape(lambda X, Y, Z, s=s: s.f(X, Y, Z) - d, tuple(np.array(s.lo) - d), tuple(np.array(s.hi) + d))
    hf = Field((-BODY_X - 3, -33, 54), (BODY_X + 3, 25, HEAD_TOP), a.res)
    hf.add([grow(s, 2.0) for s in sdf.flat(HAIR)], k=0.5)
    kf = Field((-8, 12, 66), (8, 26, 90), a.res)
    kf.add([grow(s, 0.5) for s in sdf.flat(KEEP)], k=0.3)
    # Hair over the whole top, down to a rounded hairline over the forehead with a slight peak in the middle.
    top = 97.0 + a.forehead - 0.6
    cap = box((-30, -30, 88), (30, 30, top + 10))
    face = [(x, 89 + (top - 89) * (1 - (abs(x) / 15.2) ** 3) ** (1 / 3) - 1.1 * np.exp(-(x / 2.6) ** 2)) for x in np.linspace(-15.2, 15.2, 61)]
    skin = Manifold.extrude(CrossSection([[(-15.2, 80.0), (15.2, 80.0)] + face[::-1]]), 40).rotate((90, 0, 0)).translate((0, 44, 0))
    return hf.mesh(0.02) - kf.mesh(0.02) + (cap - skin)


def split(m, regions):
    """The part cut into colour pieces; what no region claims is skin."""
    out, taken = [], Manifold()
    for name, r in regions:
        piece = (m ^ r) - taken
        taken += r
        if not piece.is_empty():
            out.append((name, piece))
    out.append(("skin", m - taken))
    return out


def arm_regions():
    DZ = HAND_Z - 38.0
    tape = Manifold.cylinder(7.2, 6.45, 6.45, SEG).rotate((-90, 0, 0)).translate((40.8, 14.4, 38.0 + DZ))
    return [("tape", tape)]


def to_print_arm(pieces, side):
    """Lay the arm on its flat inner face, where the socket and slot open."""
    turn = (lambda m: m.mirror((1, 0, 0)).rotate((0, 90, 0))) if side == "left" else (lambda m: m.rotate((0, -90, 0)))
    whole = turn(Manifold.batch_boolean([p for _, p in pieces], OpType.Add))
    lo = whole.bounding_box()[:3]
    return [(n, turn(p).translate((-lo[0], -lo[1], -lo[2]))) for n, p in pieces]


# ---------------------------------------------------------------- output
def save(m, path):
    """Write the mesh, leaving out sealed specks and voids that blending left inside or on the surface."""
    mesh = m.to_mesh()
    t = trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts)
    t = trimesh.util.concatenate([q for q in t.split(only_watertight=False) if q.volume > 1.0])
    t.export(path)


def save_whole(m, path):
    """Write a part as one solid with fewer triangles."""
    save(largest(m.simplify(a.tolerance)), path)


def parts():
    """Colour pieces as assembled, arms at rest, for checks and renders: {(part, colour): Manifold}."""
    out = {("body", n): p for n, p in split(body(), body_regions())}
    for n, p in split(arm(), arm_regions()):
        out[("arm-right", n)] = p
        out[("arm-left", n)] = p.mirror((1, 0, 0))
    for n, p in hats.build(a.hat, a.res, a.hat_size):
        out[("hat", n)] = p.translate((0, 0, HAT_Z))
    out[("pin", "main")] = hats.pin().translate((0, PIN_Y, HAT_Z))
    return out


if __name__ == "__main__":
    if not (a.out_dir or a.pieces_dir):
        p.error("nothing to write: pass --out-dir or --pieces-dir")
    pieces = {"body": split(body(), body_regions())}
    arm_pieces = split(arm(), arm_regions())
    pieces["arm-right"] = to_print_arm(arm_pieces, "right")
    pieces["arm-left"] = to_print_arm(arm_pieces, "left")
    pieces["hat"] = hats.build(a.hat, a.res, a.hat_size)
    pieces["pin"] = [("main", hats.pin_to_print())]
    pieces["gauge"] = [("main", hats.gauge())]
    for folder, by_colour in ((a.out_dir, False), (a.pieces_dir, True)):
        if not folder:
            continue
        out = Path(folder)
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.stl"):
            f.unlink()
        for part, cut in pieces.items():
            if by_colour:
                for name, piece in cut:
                    save(piece, out / f"{part}-{name}.stl")
            else:
                save_whole(Manifold.batch_boolean([m for _, m in cut], OpType.Add), out / f"{part}.stl")
        print(f"wrote {folder}:", ", ".join(sorted(f.name for f in out.glob("*.stl"))))
