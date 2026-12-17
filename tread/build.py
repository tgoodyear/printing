"""Print-in-place tread: a loop of links running round a solid core.

Roll it along the desk or your palm like a tank track, or hold the core by
its finger holes and push the tread round with your thumb. It has no end.

Every part prints flat at the full height T:
- Links. Each has a socket ring at one end and a bead on a neck at the
  other; the bead sits in the next link's ring. The bead is a cylinder
  with 45 degree ends, and the ring's lips close over those ends, so
  neighbouring links hold each other up and down as well as along the
  loop. The ring's mouth is cut to the neck's sweep over the bend range
  only, so the tread bends inward round the ends but not outward. That
  makes a straight run of tread stiff when it's pushed in.
- The core, a flat stadium with a 45 degree V ridge all round its edge.
  Each link's foot has a V groove that slides on the ridge. (Versions 1 to
  3 ran the tread on two wheels. A wheel could tip on its axle and its
  bar flexed, so the tread came off.)
- The core is two halves on a ratchet slide. Each joint can stretch by its
  gap, so the loop as printed is slack, and a slack loop can peel off any
  ridge (tread/hold.py shows it, for a ridge as deep as 6 mm). Pull the
  halves apart after printing; the ratchet holds them, with the tread tight.

All sizes in mm. Run:

    python build.py --out-dir out

and tread/hold.py for the check that the tightened tread can't come off.
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, JoinType, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--height", type=float, default=10.0, help="height of every part, which is the tread's width")
p.add_argument("--pitch", type=float, default=13.0, help="distance between joints")
p.add_argument("--wrap", type=int, default=7, help="links round each end")
p.add_argument("--straight", type=int, default=7, help="links along each straight")
p.add_argument("--gap", type=float, default=0.4, help="gap between parts, square to every face")
p.add_argument("--bead", type=float, default=3.4, help="radius of each joint's bead")
p.add_argument("--neck", type=float, default=2.4, help="width of the neck from a link to its bead")
p.add_argument("--rim", type=float, default=4.0, help="depth of the core's V ridge")
p.add_argument("--hole", type=float, default=9.0, help="radius of the finger hole in each end of the core")
p.add_argument("--travel", type=float, default=15.0, help="how far the ratchet lets the halves be pulled apart")
p.add_argument("--click", type=float, default=4.0, help="spacing of the ratchet's teeth")
p.add_argument("--tooth", type=float, default=2.0, help="depth of the ratchet's teeth")
p.add_argument("--tooth-gap", type=float, default=0.3, help="gap round the ratchet's teeth")
p.add_argument("--arm", type=float, default=16.0, help="length of each ratchet arm")
p.add_argument("--rise", type=float, default=5.0, help="how far the cam pushes the halves apart, beyond the ratchet")
p.add_argument("--cam", type=float, default=4.5, help="the cam's smallest radius")
p.add_argument("--boss", type=float, default=4.0, help="how far the left half stands above the tread round the cam")
p.add_argument("--knob", type=float, default=8.0, help="radius of the knob that turns the cam")
p.add_argument("--over", type=float, default=4.0, help="bend allowed beyond the bend round the ends, degrees")
a = p.parse_args()

T, P, G, K, M = a.height, a.pitch, a.gap, a.wrap, a.straight
S = G * np.sqrt(2)                 # a 45 degree face moved this far sideways clears its twin by G
SEG = 128
RK = a.bead                        # bead radius, mid-height
RKE = RK - 1.6                     # bead radius at its ends
TB = RK - RKE                      # height of each 45 degree end
RR = RK + G + 1.7                  # socket ring's outside radius
WN = a.neck
VD = a.rim                         # V depth
Z0 = (T - 2 * VD) / 2              # the V starts this far above the bed
BEND = 360.0 / (2 * K)             # bend at each joint round an end
LO, HI = -3.0, BEND + a.over       # each joint's bend range
RP = P / (2 * np.sin(np.radians(BEND / 2)))   # pitch radius round the ends
H_IN = RR + VD + S + 0.8           # joint centre to the inside face of a foot
# Core radius, inside the V. Round an end each foot lies square to its link,
# not to the core, which brings one corner of its groove G closer to the
# ridge than on a straight; take another S off.
RB = RP - H_IN - 2 * S
D = M * P                          # distance between the centres of the core's ends
PAD = (2.0, RR + 2.5)              # tread pad, from and to, outward of the joint
PAD_W = P - 1.2
FOOT_W = 7.0
if Z0 < 0.8:
    raise SystemExit("--rim is too deep for --height")
if P < 2 * RR + 1.5:
    raise SystemExit(f"--pitch must be at least {2 * RR + 1.5:.1f} so neighbouring rings clear")
if RKE - WN / 2 < 0.4:
    raise SystemExit("--neck is too wide for the bead's ends")
for name in ("travel", "click", "tooth", "tooth_gap", "arm", "hole", "rise", "cam", "boss", "knob"):
    v = getattr(a, name)
    if not (np.isfinite(v) and v > 0):
        raise SystemExit(f"--{name.replace('_', '-')} must be positive")


def xs_poly(pts):
    return CrossSection([np.array(pts, dtype=float)])


def revolve(pts):
    return Manifold.revolve(xs_poly(pts), SEG)


def prism_x(pts_yz, length):
    """A 2D outline in (y, z) run along x, centred on x = 0."""
    m = Manifold.extrude(xs_poly(pts_yz), length).translate((0, 0, -length / 2))
    return m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype=float))


# ---- one link, in its own frame: ring at the origin, bead at (P, 0), feet towards -y
def strip(length, half, ang):
    """A strip from the origin out to `length` along angle ang (degrees)."""
    return CrossSection.square((length, 2 * half)).translate((0, -half)).rotate(ang)


ring = CrossSection.circle(RR, SEG)
neck = CrossSection.square((P, WN)).translate((0, -WN / 2))
pad = CrossSection.square((PAD_W, PAD[1] - PAD[0])).translate((-PAD_W / 2, PAD[0]))
pad -= CrossSection.square((1.6, 1.2)).translate((-0.8, PAD[1] - 1.2))      # a groove across the tread
foot = CrossSection.square((FOOT_W, H_IN - 4.0)).translate((-FOOT_W / 2, -H_IN))
outline = ring + neck + pad + foot

# The previous link's neck comes into this ring from the -x side; it sits at
# 180 + bend degrees for each bend in the range. Cut its sweep, plus the gap.
sweep = CrossSection()
for th in np.arange(LO, HI + 0.01, 1.0):
    sweep += strip(P - RR + 0.5, WN / 2 + G, 180 + th)
outline -= sweep
outline = outline.offset(-0.8).offset(0.8)   # round the outside corners

link = Manifold.extrude(outline, T)
bead = revolve([(0, 0), (RKE, 0), (RK, TB), (RK, T - TB), (RKE, T), (0, T)]).translate((P, 0, 0))
z1 = RK + G - (RKE + S)           # height where the cavity's 45 degree end meets its cylinder
cavity = revolve([(0, -1), (RKE + S, -1), (RKE + S, 0), (RK + G, z1), (RK + G, T - z1),
                  (RKE + S, T), (RKE + S, T + 1), (0, T + 1)])
link = link - cavity + bead
# The V groove in the foot, square across the link.
groove = [(-H_IN - 5, -1), (-H_IN, -1), (-H_IN, Z0), (-H_IN + VD, Z0 + VD), (-H_IN, T - Z0), (-H_IN, T + 1),
          (-H_IN - 5, T + 1)]
link -= prism_x(groove, 3 * FOOT_W)
assert len(link.decompose()) == 1, "a link falls apart"


def next_pose(m, th):
    """m as the next link would sit, bent th degrees inward."""
    return m.rotate((0, 0, -th)).translate((P, 0, 0))


def hit(m1, m2):
    return (m1 ^ m2).volume() > 1e-3


# ---- the loop: joints clockwise, top run left to right, inside on the right
joints = []
for i in range(M):
    joints.append((-D / 2 + i * P, RP))
for j in range(K):
    t = np.radians(90 - j * 180 / K)
    joints.append((D / 2 + RP * np.cos(t), RP * np.sin(t)))
for i in range(M):
    joints.append((D / 2 - i * P, -RP))
for j in range(K):
    t = np.radians(-90 - j * 180 / K)
    joints.append((-D / 2 + RP * np.cos(t), RP * np.sin(t)))
N = len(joints)
links = []
for i in range(N):
    (x0, y0), (x1, y1) = joints[i], joints[(i + 1) % N]
    assert abs(np.hypot(x1 - x0, y1 - y0) - P) < 1e-6
    ang = np.degrees(np.arctan2(y1 - y0, x1 - x0))
    links.append(link.rotate((0, 0, ang)).translate((x0, y0, 0)))

# ---- the core: a stadium with the V ridge all round
ridge_end = revolve([(0, 0), (RB, 0), (RB, Z0), (RB + VD, T / 2), (RB, T - Z0), (RB, T), (0, T)])
ridge_side = [(-RB, 0), (RB, 0), (RB, Z0), (RB + VD, T / 2), (RB, T - Z0), (RB, T), (-RB, T), (-RB, T - Z0),
              (-RB - VD, T / 2), (-RB, Z0)]
core = prism_x(ridge_side, D) + ridge_end.translate((-D / 2, 0, 0)) + ridge_end.translate((D / 2, 0, 0))
assert abs(core.volume() - (np.pi * RB ** 2 * T + 2 * RB * T * D + VD ** 2 * (2 * np.pi * (RB + VD / 3) + 2 * D))) < 0.01 * core.volume(), \
    "the core's outline is wound the wrong way"
HOLE = a.hole
for cx in (-D / 2, D / 2):
    core -= Manifold.cylinder(T + 2, HOLE, HOLE, SEG).translate((cx, 0, -1))
if RB - HOLE < 5:
    raise SystemExit("--hole leaves the core's ends under 5 mm wide")


def run_x(pts_yz, x0, x1):
    """A (y, z) outline run along x from x0 to x1."""
    return prism_x(pts_yz, x1 - x0).translate(((x0 + x1) / 2, 0, 0))


def rect(x0, x1, y0, y1):
    return CrossSection.square((x1 - x0, y1 - y0)).translate((x0, y0))


# ---- the tensioner. The core is two halves and a slide between them.
# The slide is a bar with 45 degree top and bottom faces. It runs through a
# channel in the left half and a mouth in the right half, so it can only move
# along x. Its back end rests on a cam in the left half; its front end is a
# head in a pocket in the right half, with two springy arms whose teeth click
# along saw teeth on the pocket's walls.
#
# Setting it: pull the halves apart and the ratchet clicks, 4 mm a click, and
# holds. Then turn the knob on top: the cam pushes the slide out of the left
# half, smoothly, up to --rise mm, and the cam's shallow spiral holds by
# friction wherever it stops. Click out to the last click short of tight, then
# turn the knob until the tread is tight. The 3D check (hold.py) found the
# tread can work off the core when it's even 1 mm short of tight, so no fixed
# step would do on its own.
#
# Every ratchet tooth is printed already sitting in its notch, at least a line
# and a half wide (version 3's arm teeth were cut down to slivers that printed
# as nubs, 1 mm clear of the wall: nothing caught). The checks below shrink
# the teeth as the printer does before they count how far they bite.
TR, TP, TH, GR = a.travel, a.click, a.tooth, a.tooth_gap
NT = 2                             # teeth on each arm
# Each wall tooth: a square face, a flat tip TF wide, and a 45 degree ramp; then
# a flat root before the next, so the arms' teeth have flat tips too. A sharp
# tip loses about 0.6 mm to the nozzle's rounding; a flat one keeps its height.
TF = 0.8
if TP - TF - TH - 2 * GR < 0.6:
    raise SystemExit("--click is too short for --tooth: the arms' teeth would come to a point")
TM = 5.0                           # length of the mouth
ROOT = 3.0                         # the block across the back of the head
HL = a.arm + ROOT                  # length of the head
BT = 1.2                           # arms' thickness: three lines
SP = 2.5                           # head's spine, either side of the centre
AI = SP + TH + GR + 0.8            # arms' inside faces: room to flex in past a tooth
B0 = AI + BT                       # arms' outside faces
YT = B0 + GR                       # the wall teeth's tips
YV = YT + TH                       # the pocket's walls, between their teeth
TW2, TC = 3.0, 2.5                 # slide: half-width at mid-height, and its 45 degree top and bottom
NOSE = 1.0                         # the slide's back end narrows to a nose this wide either side, against the cam
WALL_H = 3.0                       # least wall between a pocket and a finger hole
XE = D / 2 - HOLE - WALL_H         # the pocket ends here
# The wall teeth's square faces sit at XE - k*TP. The arms' front tooth faces sit GR in front of two of them.
k0 = int(np.ceil((HL - NT * TP + G - GR) / TP))
HXT = XE - k0 * TP - GR            # the arms' last tooth face, as printed
HX0 = HXT - NT * TP                # the head's front
HX1 = HX0 + HL                     # the head's back
XP = HX0 - TR - G                  # the pocket starts here: the head's front stops on it
XS = XP - TM - G                   # the left half ends here

# The cam: a spiral, CR0 out from its axis at the start and CR0 + RISE at the
# end, CA degrees round; from there a straight edge back to the start. It turns
# on a hub HR in radius that rises through a hole in a roof over the cam and
# ends in a knob. The roof's underside is a 45 degree bowl, lowest at the hub;
# the cam's top follows it, a gap below, which keeps the cam from lifting out.
# The knob flares out at 45 degrees above a countersink round the hole, which
# keeps the cam from dropping out of the bottom. The left half stands BOSS mm
# taller round the cam to give the bowl room.
RISE, CR0, CA = a.rise, a.cam, 330.0
HR = 3.0                           # hub
BOSS = a.boss                      # the left half's boss over the cam, above the top of the tread
TOPB = T + BOSS
CS = 1.5                           # countersink round the hub's hole
KR = a.knob                        # knob radius
KRIM = 2.5                         # the knob's grip, straight up above its flare
CW = CR0 + RISE + G                # the cam's pocket
ROOF_MIN = 1.0                     # the roof's thickness where it meets the pocket wall
Z_BOWL = TOPB - ROOF_MIN - (CW - HR - G)   # the bowl's underside at the hub's hole
XC = -D / 2 + HOLE + WALL_H + CW   # the cam's axis
if Z_BOWL > TOPB - CS - 2.0:
    raise SystemExit("no room for the roof round the knob's hub: raise --boss")
LEAD = np.degrees(np.arctan(RISE / np.radians(CA) / CR0))   # the spiral's slope, at its steepest
if LEAD > 12.0:
    raise SystemExit(f"the cam's spiral slopes {LEAD:.1f} deg; over 12 and it may turn back under the tread's pull")
if KR > RB - 1.0:
    raise SystemExit("--knob is wider than the core")


def spiral():
    """The cam's outline, in its own frame: the radius grows as the angle falls,
    so turning the cam anticlockwise (from above) pushes the slide out."""
    ps = []
    for t in np.linspace(0, CA, 166):
        r = CR0 + RISE * t / CA
        ps.append((r * np.cos(np.radians(-t)), r * np.sin(np.radians(-t))))
    # then straight back in to the hub, a cliff the slide drops off if the knob is turned past the end
    ps.append(((HR + 0.5) * np.cos(np.radians(-CA)), (HR + 0.5) * np.sin(np.radians(-CA))))
    out = xs_poly(ps[::-1])        # anticlockwise, or it's a hole
    assert out.area() > 0.5 * np.pi * CR0 ** 2
    return out + CrossSection.circle(HR + 0.5, SEG)


CAM_XS = spiral()


def bowl(r0, z0, r1):
    """The (r, z) line of the roof's underside, rising at 45 degrees from (r0, z0) out to r1."""
    return [(r0, z0), (r1, z0 + r1 - r0)]


(br0, bz0), (br1, bz1) = bowl(HR + G, Z_BOWL, CW)
assert abs(bz1 - (TOPB - ROOF_MIN)) < 1e-9
# What the cam may fill: under the bowl, a 45 degree gap (S up) below it, and the hub up through the hole.
cam_room = revolve([(0, 0), (CW + 2, 0), (CW + 2, bz1 - S + (CW + 2 - br1)), (HR, Z_BOWL - S - G), (HR, TOPB), (0, TOPB)])
cam = Manifold.extrude(CAM_XS, TOPB) ^ cam_room
cam += Manifold.cylinder(TOPB, HR, HR, SEG)
# The knob: a 45 degree flare from the hub, a gap above the countersink, then a straight grip.
zk = TOPB - CS + S                 # the flare starts here, on the hub
knob = revolve([(0, zk), (HR, zk), (KR, zk + KR - HR), (KR, zk + KR - HR + KRIM), (0, zk + KR - HR + KRIM)])
for i in range(12):                # grip: notches round the rim
    knob -= Manifold.cylinder(KRIM + 2, 0.9, 0.9, 24).translate((KR + 0.3, 0, zk + KR - HR - 1)).rotate((0, 0, 30 * i))
cam += knob
cam = cam.translate((XC, 0, 0))
KNOB_TOP = zk + KR - HR + KRIM

# The left half's cut for the cam: the pocket, under the bowl, the hub's hole and the countersink.
cam_pocket = revolve([(0, -1), (CW, -1), (br1, bz1), (br0, bz0), (HR + G, TOPB - CS), (HR + G + CS + 1, TOPB + 1),
                      (0, TOPB + 1)]).translate((XC, 0, 0))
boss = Manifold.cylinder(TOPB, CW + 2.5, CW + 2.5, SEG).translate((XC, 0, 0))


def contact(th):
    """How far out (x) the cam, turned th degrees, reaches across the slide's width."""
    band = CAM_XS.rotate(th) ^ rect(-20, 20, -NOSE, NOSE)
    return XC + band.bounds()[2]


X_CAM0 = contact(0)                # the slide's back end sits G beyond this, as printed
CAM_GO = contact(CA) - X_CAM0      # how far the cam pushes the slide out
XB = X_CAM0 + G                    # the slide's back end
if XB - TC < XC - CW + 2.0:
    raise SystemExit("the cam doesn't reach the slide")
if XS - (XC + CW) < 3.0:
    raise SystemExit(f"the tensioner doesn't fit between the finger holes ({XS - XC - CW:.1f} mm left for the "
                     f"left half's channel): raise --straight or lower --travel, --arm or --cam")
if HX1 + G > XE + 1e-9:
    raise SystemExit("the ratchet's head doesn't fit its pocket")
if YV + 3.0 > RB:
    raise SystemExit("the ratchet's pocket is too wide for the core")
ARM_STRAIN = 1.5 * BT * (TH + GR) / a.arm ** 2      # a cantilever bent to clear a tooth (Q = 1)
if ARM_STRAIN > 0.02:
    raise SystemExit(f"the ratchet's arms bend to {ARM_STRAIN:.1%} strain to clear a tooth; PLA wants 2% or less")


def tongue_yz(grow):
    """The slide's outline as (y, z), grown by grow sideways."""
    lo, hi = TW2 - TC + grow, TW2 + grow
    return [(-lo, -1 if grow else 0), (lo, -1 if grow else 0), (lo, 0), (hi, TC), (hi, T - TC), (lo, T),
            (lo, T + 1 if grow else T), (-lo, T + 1 if grow else T), (-lo, T), (-hi, T - TC), (-hi, TC), (-lo, 0)]


def wall_teeth():
    """The pocket's +y wall and its saw teeth, as a plan outline."""
    out = rect(XP - 2, XE + 2, YV, YV + 4)
    x0 = XE
    while x0 > XP - TP:
        out += xs_poly([(x0, YV), (x0, YT), (x0 + TF, YT), (x0 + TF + TH, YV)])
        x0 -= TP
    return out


wall = wall_teeth()
walls = wall + wall.mirror((0, 1))
arm = rect(HX0, HX1, AI, B0)
arm += rect(HX0, HXT, B0 - 0.1, YV) - wall.offset(GR, JoinType.Miter)
head_xs = rect(HX1 - ROOT, HX1, -B0, B0) + rect(HX0, HX1, -SP, SP) + arm + arm.mirror((0, 1))
head = Manifold.extrude(head_xs, T)
pocket = Manifold.extrude(rect(XP, XE, -YV, YV) - walls, T + 2).translate((0, 0, -1))
mouth = xs_poly(tongue_yz(0)).offset(G, JoinType.Miter)        # the slide plus G square to every face
mouth_pts = mouth.to_polygons()[0]

# The slide, kept a 45 degree gap under the roof wherever the cam can push it.
NL = RISE + 3.0                    # the nose's length
slide = run_x(tongue_yz(0), XB + NL, HX0 + 0.5) + head
slide += run_x(tongue_yz(0), XB, XB + NL + 0.5) ^ Manifold.cube((NL + 2, 2 * NOSE, T + 2)).translate((XB - 1, -NOSE, -1))
roof = revolve([(0, bz0 - S), (br0, bz0 - S), (CW + 3, bz0 - S + CW + 3 - br0), (CW + 3, TOPB + 3), (0, TOPB + 3)]).translate((XC, 0, 0))
for dx in np.arange(0, CAM_GO + 0.26, 0.25):
    slide -= roof.translate((-dx, 0, 0))

left_half = (core + boss) ^ Manifold.extrude(rect(-D, XS, -D, D), TOPB + 2).translate((0, 0, -1))
# Under the boss the channel's flat top would hang in the air: peak it at 45 degrees.
w = TW2 - TC + G
channel = mouth + xs_poly([(-w - 0.01, T + G - 0.01), (w + 0.01, T + G - 0.01), (0, T + G + w)])
left_half -= cam_pocket + prism_x(channel.to_polygons()[0], XS + 1 - XC).translate(((XC + XS + 1) / 2, 0, 0))
right_half = core ^ Manifold.extrude(rect(XS + G, D, -D, D), T + 2).translate((0, 0, -1))
right_half -= prism_x(mouth_pts, XP + 1 - XS).translate(((XS + XP + 1) / 2, 0, 0)) + pocket
halves = [left_half, right_half]
for h in halves + [slide, cam]:
    if len(h.decompose()) != 1:
        raise SystemExit(f"a core part falls apart: {[(round(q.volume()), np.round(q.bounding_box(), 1)) for q in h.decompose()]}; "
                         f"XS {XS:.1f} XP {XP:.1f} HX0 {HX0:.1f} HX1 {HX1:.1f} XE {XE:.1f} XC {XC:.1f}")
core = left_half + right_half + slide + cam
CORE_PARTS = [left_half, right_half, slide, cam]


# ---- checks
# A joint bends freely over its range, stops just past each end, and holds:
# the bead can't be pulled out, and the links can't slide apart up, down or sideways.
for th in np.arange(LO, HI + 0.01, 1.5):
    if hit(link, next_pose(link, th)):
        raise SystemExit(f"neighbouring links touch when bent {th:.1f} deg")
for th in (LO - 6, HI + 6):
    if not hit(link, next_pose(link, th)):
        raise SystemExit(f"a joint bends {th:.0f} deg: its stop doesn't work")
for v in [(1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]:
    if not hit(link, next_pose(link, 0).translate(tuple(np.array(v, dtype=float)))):
        raise SystemExit(f"a link can move 1 mm along {v} from the next: the joint doesn't hold")


def arms_off(m):
    """A slide without its arms' teeth, so it can move."""
    cut = rect(HX0 - 1, HXT + 0.5, B0 - 0.05, YV + 1)
    return m - Manifold.extrude(cut + cut.mirror((0, 1)), T + 2).translate((0, 0, -1))


# The slide moves the full travel in the right half and no further, and can't
# be lifted or moved sideways in it.
free = arms_off(slide)
if hit(right_half, free.translate((-TR + 0.1, 0, 0))):
    raise SystemExit("the slide can't move the ratchet's full travel")
if not hit(right_half, free.translate((-TR - G - 0.5, 0, 0))):
    raise SystemExit("the slide moves past the ratchet's travel: the head doesn't stop on the pocket")
for v in [(0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]:
    if not hit(right_half, free.translate(v)):
        raise SystemExit(f"the slide can move 1 mm along {v} in the right half")
    if not hit(left_half, slide.translate(v)):
        raise SystemExit(f"the slide can move 1 mm along {v} in the left half")
# The cam turns its whole range, pushing the slide out as it goes and holding
# it there: at each turn the slide clears the cam a gap away, and can't be
# pushed back past it.
CAM_SWEEP = []
for th in np.arange(0, CA + 0.01, 15.0):
    c = cam.translate((-XC, 0, 0)).rotate((0, 0, th)).translate((XC, 0, 0))
    dx = contact(th) - X_CAM0
    s = slide.translate((dx, 0, 0))
    if hit(c, left_half):
        raise SystemExit(f"the cam catches on the left half turned {th:.0f} deg")
    if hit(c, s):
        raise SystemExit(f"the cam catches on the slide turned {th:.0f} deg")
    if hit(s, left_half):
        raise SystemExit(f"the slide catches on the left half {dx:.1f} mm out")
    if not hit(c, s.translate((-G - 0.3, 0, 0))):
        raise SystemExit(f"turned {th:.0f} deg, the cam doesn't hold the slide")
    CAM_SWEEP.append(dx)
if abs(CAM_SWEEP[-1] - CAM_GO) > 0.05 or min(np.diff(CAM_SWEEP)) < 0:
    raise SystemExit("the cam doesn't push the slide out steadily")
# The cam can't lift out, drop out, or move sideways.
for v in [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]:
    if not hit(left_half + slide, cam.translate(v)):
        raise SystemExit(f"the cam can move 1 mm along {v}")
# The tongue's play in its mouth, sideways: the head can shift this far.
LAT = G


def printed(cs, delta=0.1, r=0.25):
    """A plan outline as the printer makes it: every face up to delta in, and nothing
    narrower than a 0.4 mm nozzle's line survives (sharp tips round over by r)."""
    return cs.offset(-delta, JoinType.Round).offset(-r, JoinType.Round).offset(r, JoinType.Round)


def bite(side_arm, side_wall):
    """How far (mm) the head can shift sideways away from the wall with a printed
    arm tooth still catching a printed wall tooth when the halves are pushed together."""
    A, W = printed(side_arm), printed(side_wall)
    sweep = CrossSection()
    for dx in np.arange(0, TP - 0.4, 0.05):
        sweep += A.translate((dx, 0))

    def catches(s):
        return (sweep.translate((0, -s)) ^ W).area() > 1e-4

    if not catches(0):
        return 0.0
    lo, hi = 0.0, TH + GR
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if catches(mid) else (lo, mid)
    return lo


tooth_only = rect(HX0, HXT, B0 - 0.1, YV) - wall.offset(GR, JoinType.Miter)
BITE = bite(rect(HX0, HX1, AI, B0) + tooth_only, wall)
if BITE - LAT < 1.0:
    raise SystemExit(f"printed, the ratchet's teeth bite {BITE:.2f} mm, {BITE - LAT:.2f} mm after the head's "
                     f"{LAT:.2f} mm of sideways play; they need 1 mm")
if (printed(tooth_only).area() < 0.9 * NT * 0.5 * (TP - 2 * GR) * (TH - GR)):
    raise SystemExit("the printer would shrink the arms' teeth away")
# At every click the arms' teeth sit clear in their notches (as the halves are
# pulled apart), and pushing the halves back together runs their square
# faces into the wall teeth's.
dx = 0.0
while dx <= TR - TP + 1e-9:
    m = slide.translate((-dx, 0, 0))
    if hit(right_half, m):
        raise SystemExit(f"a ratchet tooth doesn't sit clear {dx:.1f} mm out")
    if not hit(right_half, m.translate((GR + 0.2, 0, 0))):
        raise SystemExit(f"the ratchet doesn't hold {dx:.1f} mm out")
    dx += TP
# Every part clears every neighbour by nearly the full gap, as printed (the
# ratchet's teeth by their own gap).
pairs = [(core, l) for l in links] + [(links[i], links[(i + 1) % N]) for i in range(N)]
pairs += [(left_half, cam), (slide, cam), (left_half, slide)]
gap = min(m1.min_gap(m2, 2 * G) for m1, m2 in pairs)
if gap < 0.9 * G:
    raise SystemExit(f"two parts are only {gap:.2f} mm apart as printed; they need {G} mm")
tgap = min(m.min_gap(right_half, 2 * G) for m in (left_half, slide))
if tgap < 0.9 * GR:
    raise SystemExit(f"the ratchet's parts are only {tgap:.2f} mm apart as printed; they need {GR} mm")
# A link on an end of the core can't slide off it up or down.
on_end = links[M + K // 2]
for dz in (1, -1):
    if not hit(right_half, on_end.translate((0, 0, dz))):
        raise SystemExit("a link can slide off the core")


def overhangs(m, limit=46.0, allow=1.5):
    """Downward faces flatter than `limit` degrees from vertical, off the bed, in mm2.
    A small patch prints as a short bridge."""
    mm = m.to_mesh()
    t = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts, process=False)
    nz = t.face_normals[:, 2]
    zc = t.triangles_center[:, 2]
    bad = (nz < -np.sin(np.radians(limit))) & (zc > 0.05)
    return float(t.area_faces[bad].sum())


OVERHANG = {name: overhangs(m) for name, m in
            [("left half", left_half), ("right half", right_half), ("slide", slide), ("cam", cam), ("link", links[0])]}
for name, area in OVERHANG.items():
    if area > 1.5:
        raise SystemExit(f"the {name} has {area:.1f} mm2 of downward face flatter than 45 degrees: it won't print in place")


if __name__ == "__main__":
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = CORE_PARTS + links
    whole = Manifold()
    for q in parts:
        whole += q
    n = len(whole.decompose())
    assert n == len(parts), f"parts touch: {n} bodies, expected {len(parts)}"
    m = whole.to_mesh()
    t = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts)
    assert t.is_watertight
    t.export(out / "tread.stl")
    print(f"tread.stl  {len(parts)} separate bodies ({N} links), {np.round(t.extents, 1)} mm, {t.volume / 1000:.1f} cm3")
    print(f"closest parts {gap:.2f} mm apart (ratchet teeth {tgap:.2f}); pitch radius {RP:.1f}, core {2 * (RB + VD):.1f} "
          f"across the ridge, bend {BEND:.1f} deg round the ends, joints bend {LO:.0f} to {HI:.1f} deg")
    print(f"the ratchet pulls the halves {TR:.0f} mm apart, {TP:.1f} mm a click; printed, its teeth bite "
          f"{BITE:.2f} mm ({BITE - LAT:.2f} after {LAT:.2f} of sideways play); arms bend to {ARM_STRAIN:.1%} strain")
    print(f"the cam pushes {CAM_GO:.2f} mm more over {CA:.0f} deg, its spiral sloping {LEAD:.1f} deg at most; "
          f"the knob stands {KNOB_TOP - T:.1f} mm above the tread")
