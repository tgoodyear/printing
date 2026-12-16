"""Print-in-place tread: a loop of links running round two wheels on a frame.

Roll it along the desk or your palm like a tank track, or hold the frame
and push the tread round with your thumb. It has no end.

Every part prints flat at the full height T, except the bar over the
wheels, which bridges above them:
- Links. Each has a socket ring at one end and a bead on a neck at the
  other; the bead sits in the next link's ring. The bead is a cylinder
  with 45 degree ends, and the ring's lips close over those ends, so
  neighbouring links hold each other up and down as well as along the
  loop. The ring's mouth is cut to the neck's sweep over the bend range
  only, so the tread bends inward round the wheels but not outward. That
  makes a straight run of tread stiff when it's pushed in.
- Wheels, with a 45 degree V rim. Each link's foot has a V groove that
  runs on the rim, so the tread can't slide off the wheels.
- The frame, which holds the wheels apart. Each wheel turns on an axle: a
  pin with 45 degree cones that sits in a matching hole through the wheel's
  hub, so the wheel can't tip, lift or slide off it. A bar over the top of
  the wheels joins both axles to the frame, and a V groove in each end of the
  frame runs on its wheel's rim as well. (The first print had only the V
  grooves, which wrap less than half way round a wheel: the wheels fell out.)

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, JoinType, Manifold
from scipy.optimize import minimize

p = argparse.ArgumentParser()
p.add_argument("--out-dir", default="out")
p.add_argument("--height", type=float, default=10.0, help="height of every part, which is the tread's width")
p.add_argument("--pitch", type=float, default=13.0, help="distance between joints")
p.add_argument("--wrap", type=int, default=7, help="links round each wheel")
p.add_argument("--straight", type=int, default=6, help="links along each straight")
p.add_argument("--gap", type=float, default=0.4, help="gap between parts, square to every face")
p.add_argument("--bead", type=float, default=3.4, help="radius of each joint's bead")
p.add_argument("--neck", type=float, default=2.4, help="width of the neck from a link to its bead")
p.add_argument("--rim", type=float, default=4.0, help="depth of the wheels' V rims")
p.add_argument("--axle", type=float, default=3.0, help="radius of each axle at its narrow ends")
p.add_argument("--cone", type=float, default=2.5, help="how far each axle's cones stand out from its narrow ends")
p.add_argument("--bar", type=float, default=2.4, help="thickness of the bar over the wheels")
p.add_argument("--bar-gap", type=float, default=1.2, help="gap between the wheels' tops and the bars bridged over them")
p.add_argument("--axle-gap", type=float, default=0.5, help="gap between each axle and its wheel, square to every face")
p.add_argument("--travel", type=float, default=9.0, help="how far the ratchet lets the wheels be pulled apart")
p.add_argument("--click", type=float, default=1.6, help="spacing of the ratchet's teeth")
p.add_argument("--tooth", type=float, default=1.6, help="depth of the ratchet's teeth")
p.add_argument("--over", type=float, default=4.0, help="bend allowed beyond the bend round the wheels, degrees")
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
BEND = 360.0 / (2 * K)             # bend at each joint round a wheel
LO, HI = -3.0, BEND + a.over       # each joint's bend range
RP = P / (2 * np.sin(np.radians(BEND / 2)))   # pitch radius round the wheels
H_IN = RR + VD + S + 0.8           # joint centre to the inside face of a foot
# Wheel radius, inside the V. Round a wheel each foot lies square to its link,
# not to the wheel, which brings one corner of its groove G closer to the rim
# than on a straight; take another S off the wheel.
RB = RP - H_IN - 2 * S
D = M * P                          # distance between the wheel centres
PAD = (2.0, RR + 2.5)              # tread pad, from and to, outward of the joint
PAD_W = P - 1.2
FOOT_W = 7.0
if Z0 < 0.8:
    raise SystemExit("--rim is too deep for --height")
if P < 2 * RR + 1.5:
    raise SystemExit(f"--pitch must be at least {2 * RR + 1.5:.1f} so neighbouring rings clear")
if D / 2 - (RB + S + VD) < 3:
    raise SystemExit("the frame would be under 6 mm wide between the wheels: raise --straight")
if RKE - WN / 2 < 0.4:
    raise SystemExit("--neck is too wide for the bead's ends")


def xs_poly(pts):
    return CrossSection([np.array(pts, dtype=float)])


def revolve(pts):
    return Manifold.revolve(xs_poly(pts), SEG)


def prism_x(pts_yz, length):
    """A 2D outline in (y, z) run along x, centred on x = 0."""
    m = Manifold.extrude(xs_poly(pts_yz), length).translate((0, 0, -length / 2))
    return m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype=float))


def rim_outline(r, grow):
    """Everything inside a V rim of radius r, as (radius, z), grown by grow sideways."""
    r += grow
    return [(0, -1), (r, -1), (r, Z0), (r + VD, Z0 + VD), (r, T - Z0), (r, T + 1), (0, T + 1)]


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

# ---- wheels and frame
RA, CA = a.axle, a.cone
TW = T - 0.8                       # wheels stop this far up
ZB = TW + a.bar_gap                # the bars over the wheels start this far up, above the frame
SX = a.axle_gap * np.sqrt(2)       # the axle gap, sideways
if TW < T - Z0:
    raise SystemExit("the wheels' tops cut into their V rims")
if TW < 2 * CA + 1:
    raise SystemExit("--cone is too big for the wheels' height")


def axle_outline(grow):
    """The axle as (radius, z): narrow at the bed and at the wheel's top, cones out to RA + CA between."""
    r0 = RA + grow
    return [(0, -1), (r0, -1), (r0, 0), (r0 + CA, CA), (r0 + CA, TW - CA), (r0, TW), (r0, T + 1), (0, T + 1)]


HUB = RA + CA + SX + 2.4           # the spoke holes start here, leaving the hub a solid wall
spoke_holes = CrossSection()
for s in range(5):
    tri = xs_poly([(HUB, -2.2), (RB - 4.0, -0.42 * (RB - 4.0) + 0.3), (RB - 4.0, 0.42 * (RB - 4.0) - 0.3),
                   (HUB, 2.2)])
    spoke_holes += tri.rotate(s * 72 + 36)
wheel = revolve([(0, 0), (RB, 0), (RB, Z0), (RB + VD, Z0 + VD), (RB, T - Z0), (RB, TW), (0, TW)])
wheel -= Manifold.extrude(spoke_holes, T + 2).translate((0, 0, -1))
wheel -= revolve(axle_outline(SX))
wheels = [wheel.translate((-D / 2, 0, 0)), wheel.rotate((0, 0, 36)).translate((D / 2, 0, 0))]

YF = RP - H_IN - 0.6               # frame edge, clear of the feet on the straights
frame = Manifold.extrude(CrossSection.square((D, 2 * YF)).translate((-D / 2, -YF)), T)
R_TIP = RB + S + VD + 2.0
for cx in (-D / 2, D / 2):
    # the wheels turn on their axles alone: the frame stands well clear of them
    frame -= Manifold.cylinder(T + 2, RB + VD + 1.0, RB + VD + 1.0, SEG).translate((cx, 0, -1))
    # trim the thin points where the frame's edge meets each wheel
    tip = CrossSection.circle(R_TIP, SEG) - CrossSection.square((2 * RP, 2 * (YF - 2.0))).translate(
        (-RP, -(YF - 2.0)))
    frame -= Manifold.extrude(tip, T + 2).translate((cx, 0, -1))
BAR_W = 2 * (RA + 2.0)

# ---- the tensioner: the frame is two halves on a ratchet slide.
# Each joint can stretch by its gap, so the loop as printed is slack. Pull the
# wheels apart after printing and the ratchet holds them there, with the tread tight.
# The left half has a tongue that runs through a mouth in the right half, into a
# pocket. The tongue has 45 degree top and bottom faces and the mouth matches
# them, so the halves can only slide along x. On the end of the tongue is a head
# with two springy arms, each with a tooth at its tip that sits between saw teeth
# on the pocket's walls. Pulling the halves apart, the arms flex in and click
# over the teeth; pushed together, a tooth's square face stops on a wall tooth's
# square face.
TR, TP, TH = a.travel, a.click, a.tooth
if not all(np.isfinite(v) and v > 0 for v in (TR, TP, TH)):
    raise SystemExit("--travel, --click and --tooth must be positive")
TM = 5.0                           # length of the mouth
HL = 11.0                          # length of the head
ROOT = 2.5                         # the arms grow from the front of the head, this long
B0 = 6.0                           # arms' outside faces, either side of the centre
BT = 1.2                           # arms' thickness
SP = 2.5                           # head's spine, either side of the centre
YV = B0 + G + TH                   # pocket walls, between their teeth
WALL = 2.5
TW2, TC = 3.0, 2.5                 # tongue: half-width at mid-height, and its 45 degree top and bottom
LAND = 2.5                         # each half of the bar sits on at least this much of its frame half
lim = D / 2 - np.sqrt(R_TIP ** 2 - (BAR_W / 2) ** 2)   # the frame's inside edge at the bar's sides
XL = -lim + LAND                   # the left half ends here
XP = XL + G + TM                   # the pocket starts here
HX0 = XP + TR + G                  # the head's front, as printed
HX1 = HX0 + HL
XE = HX1 + G                       # the pocket ends here
if XE + LAND > lim:
    raise SystemExit("the ratchet doesn't fit between the wheels: raise --straight or lower --travel")
if B0 - BT - SP < TH - G + 0.8:
    raise SystemExit("the ratchet's arms have no room to flex in")


def tongue_yz(grow):
    """The tongue's outline as (y, z), grown by grow sideways."""
    lo, hi = TW2 - TC + grow, TW2 + grow
    return [(-lo, -1 if grow else 0), (lo, -1 if grow else 0), (lo, 0), (hi, TC), (hi, T - TC), (lo, T),
            (lo, T + 1 if grow else T), (-lo, T + 1 if grow else T), (-lo, T), (-hi, T - TC), (-hi, TC), (-lo, 0)]


def run_x(pts_yz, x0, x1):
    """A (y, z) outline run along x from x0 to x1."""
    return prism_x(pts_yz, x1 - x0).translate(((x0 + x1) / 2, 0, 0))


def rect(x0, x1, y0, y1):
    return CrossSection.square((x1 - x0, y1 - y0)).translate((x0, y0))


def wall_teeth(side):
    """One pocket wall and its saw teeth, as a plan outline. side is +1 or -1."""
    x0 = XE
    out = rect(XP - 2, XE + 2, YV, YV + WALL + 2)
    while x0 > XP - TP:
        out += xs_poly([(x0, YV), (x0, YV - TH), (x0 + TP, YV)])
        x0 -= TP
    if side < 0:
        out = out.mirror((0, 1))
    return out


walls = [wall_teeth(1), wall_teeth(-1)]
head = rect(HX0, HX0 + ROOT, -B0, B0) + rect(HX0, HX1, -SP, SP)
for side, w in ((1, walls[0]), (-1, walls[1])):
    arm = rect(HX0, HX1, B0 - BT, B0)
    step = XE                      # the wall tooth's square face this arm's tooth sits against
    tooth = rect(step - TP, HX1, B0 - 0.1, YV) - (w if side > 0 else w.mirror((0, 1))).offset(G, JoinType.Miter)
    tooth = tooth.mirror((0, 1)) if side < 0 else tooth
    arm = arm + tooth if side > 0 else arm.mirror((0, 1)) + tooth
    head += arm
head = Manifold.extrude(head, T)
pocket = Manifold.extrude(rect(XP, XE, -YV, YV) - walls[0] - walls[1], T + 2).translate((0, 0, -1))

left_half = frame ^ Manifold.extrude(rect(-D, XL, -D, D), T + 2).translate((0, 0, -1))
right_half = frame ^ Manifold.extrude(rect(XL + G, D, -D, D), T + 2).translate((0, 0, -1))
left_half += run_x(tongue_yz(0), XL - 1, HX0 + 0.5) + head
right_half -= run_x(tongue_yz(S), XL, XP + 1) + pocket

axle = revolve(axle_outline(0)[2:6] + [(RA, ZB + 0.5), (0, ZB + 0.5), (0, 0)])
# Each bar sits on a block on its half of the frame, which lifts it clear of the wheel.
for half, x0, x1, cx, land in ((0, -D / 2, XL, -D / 2, (-lim, XL)), (1, XE + 0.5, D / 2, D / 2, (XE + 0.5, lim))):
    bar = Manifold.extrude(rect(x0, x1, -BAR_W / 2, BAR_W / 2), a.bar).translate((0, 0, ZB))
    bar += Manifold.extrude(CrossSection.circle(BAR_W / 2, SEG), a.bar).translate((cx, 0, ZB))
    bar += Manifold.extrude(rect(land[0], land[1], -BAR_W / 2, BAR_W / 2), ZB - T + 0.01).translate((0, 0, T - 0.01))
    bar += axle.translate((cx, 0, 0))
    if half == 0:
        left_half += bar
    else:
        right_half += bar
halves = [left_half, right_half]
for h in halves:
    assert len(h.decompose()) == 1, "a frame half falls apart"
frame = left_half + right_half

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
# The halves slide apart the full travel and no further; they can't be pushed
# together, lifted apart, or moved sideways.
def arms_off(m, sides=(1, -1)):
    """The left half without its ratchet arms' teeth on the given sides, so it can slide."""
    for side in sides:
        cut = rect(HX0 + ROOT, HX1 + 1, SP + 0.3, YV + 1)
        m -= Manifold.extrude(cut if side > 0 else cut.mirror((0, 1)), T + 2).translate((0, 0, -1))
    return m


free = arms_off(left_half)
if hit(right_half, free.translate((-TR + 0.1, 0, 0))):
    raise SystemExit("the halves can't slide apart the full travel")
if not hit(right_half, free.translate((-TR - G - 0.5, 0, 0))):
    raise SystemExit("the halves slide apart past the travel: the head doesn't stop on the mouth")
for v in [(0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]:
    if not hit(right_half, free.translate(v)):
        raise SystemExit(f"the halves can move 1 mm apart along {v}")
# At every click each arm's tooth sits clear in a notch, and pushing the
# halves back together runs its square face into the wall tooth's.
for side in (1, -1):
    one = arms_off(left_half, (-side,))
    dx = 0.0
    while dx < TR:
        if hit(right_half, one.translate((-dx, 0, 0))):
            raise SystemExit(f"a ratchet tooth doesn't sit clear {dx:.1f} mm out")
        if not hit(right_half, one.translate((-dx + G + 0.3, 0, 0))):
            raise SystemExit(f"the ratchet doesn't hold {dx:.1f} mm out")
        dx += TP
# The wheels turn on their axles without touching the frame, and can't come
# off: moving 1 mm any way or tipping 10 degrees either way runs into the axle,
# without counting on the bar over it.
for w in wheels:
    for deg in range(6, 72, 6):
        c = w.bounding_box()
        cx = (c[0] + c[3]) / 2
        if hit(frame, w.translate((-cx, 0, 0)).rotate((0, 0, deg)).translate((cx, 0, 0))):
            raise SystemExit(f"a wheel touches the frame when turned {deg} deg")
    c = w.bounding_box()
    centre = np.array([(c[0] + c[3]) / 2, 0, T / 2])
    own = axle.translate((centre[0], 0, 0))
    for v in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]:
        if not hit(own, w.translate(v)):
            raise SystemExit(f"a wheel can move 1 mm along {v}: its axle doesn't hold it")
    TIP = 10                       # the axle's clearance lets a wheel wobble a few degrees, no more
    for tilt in [(TIP, 0, 0), (-TIP, 0, 0), (0, TIP, 0), (0, -TIP, 0)]:
        if not hit(own, w.translate(tuple(-centre)).rotate(tilt).translate(tuple(centre))):
            raise SystemExit(f"a wheel can tip {tilt} deg on its axle")
# Every part clears every neighbour by nearly the full gap, as printed.
pairs = [(left_half, right_half)] + [(frame, w) for w in wheels] + [(w, l) for w in wheels for l in links] + \
        [(frame, l) for l in links] + [(links[i], links[(i + 1) % N]) for i in range(N)]
gap = min(m1.min_gap(m2, 2 * G) for m1, m2 in pairs)
if gap < 0.9 * G:
    raise SystemExit(f"two parts are only {gap:.2f} mm apart as printed; they need {G} mm")
# A link on a wheel can't slide off it up or down.
on_wheel = links[M + K // 2]
for dz in (1, -1):
    if not hit(wheels[1], on_wheel.translate((0, 0, dz))):
        raise SystemExit("a link can slide off its wheel")

# ---- the tread stays on the wheels
# A plan-view model of the loop: each joint can stretch or close by its gap and
# bends only over its range, and the feet can't go into a wheel. Search for the
# shape that pulls the tread furthest off one wheel, and measure how far the
# wheel's rim tip still reaches into the shallowest foot's groove. The tread can
# only slide off a wheel where that is under the 1 mm the plastic can flex
# (scripts/escape.py's margin); with the frame pulled out to the last click
# before tight, it must keep 1.5 mm. The search is SLSQP from scipy, started
# as printed and from two jittered copies of that.
FLEX, KEEP = 1.0, 1.5
J0 = np.array(joints)


def feet(J):
    """Each foot's inside face (its two corners and middle), and each link's length and direction."""
    d = np.roll(J, -1, 0) - J
    ln = np.linalg.norm(d, axis=1)
    u = d / ln[:, None]
    n = np.stack([u[:, 1], -u[:, 0]], 1)        # inward: the loop runs clockwise
    f = J + n * H_IN
    return np.concatenate([f - u * FOOT_W / 2, f, f + u * FOOT_W / 2]), ln, u


def bends(u):
    up = np.roll(u, 1, 0)
    return -np.degrees(np.arctan2(up[:, 0] * u[:, 1] - up[:, 1] * u[:, 0], (up * u).sum(1)))


def reach(F, cx):
    return np.hypot(F[:, 0] - cx, F[:, 1])


F0 = feet(J0)[0]
CONTACT = reach(F0, D / 2).min() - S             # a foot's face touches the rim this close
TIPR = RB + VD                                   # the rim tip


def loop_ok(J, dw):
    F, ln, u = feet(J)
    b = bends(u)
    return np.concatenate([ln - (P - G), P + G - ln, b - LO, HI - b, reach(F, -dw / 2) - CONTACT,
                           reach(F, dw / 2) - CONTACT])


def spread(dw):
    J = J0.copy()
    J[:, 0] += np.sign(J[:, 0]) * (dw - D) / 2
    return J


def taut():
    """The widest the wheels can be apart with the loop still round them."""
    r = minimize(lambda x: -x[-1], np.concatenate([J0.ravel(), [D]]), method="SLSQP",
                 constraints=[{"type": "ineq", "fun": lambda x: loop_ok(x[:-1].reshape(-1, 2), x[-1])}],
                 options={"maxiter": 500, "ftol": 1e-9})
    if not r.success or loop_ok(r.x[:-1].reshape(-1, 2), r.x[-1]).min() < -1e-3:
        raise SystemExit(f"the tread model couldn't find how far apart the wheels go: {r.message}")
    return r.x[-1]


def least_engagement(dw, side):
    """How far the rim tip still reaches into a foot's groove with the tread pulled as far off the wheel as it goes."""
    cx, worst = side * dw / 2, np.inf
    for seed in range(3):
        J = spread(dw) + np.random.default_rng(seed).normal(0, 0.3, J0.shape) * (seed > 0)
        r = minimize(lambda x: -x[-1], np.concatenate([J.ravel(), [reach(feet(J)[0], cx).min()]]), method="SLSQP",
                     constraints=[{"type": "ineq", "fun": lambda x: np.concatenate(
                         [loop_ok(x[:-1].reshape(-1, 2), dw), reach(feet(x[:-1].reshape(-1, 2))[0], cx) - x[-1]])}],
                     options={"maxiter": 1000, "ftol": 1e-9})
        J = r.x[:-1].reshape(-1, 2)
        if r.success and loop_ok(J, dw).min() > -1e-3:
            worst = min(worst, TIPR - reach(feet(J)[0], cx).min())
    if not np.isfinite(worst):
        raise SystemExit("the tread model's search didn't settle on a shape that fits: check the model")
    return worst


DT = taut()                       # wheel centres, with the axles' play taken up
if DT + 2 * SX > D + TR:
    raise SystemExit(f"the ratchet can't take up the slack: the tread goes tight at {DT + 2 * SX - D:.1f} mm, "
                     f"past the {TR:.0f} mm travel")
# At worst the last click before tight is a whole click short.
TIGHT = min(least_engagement(DT - TP, side) for side in (-1, 1))
if TIGHT < KEEP:
    raise SystemExit(f"tightened, the tread can lift off a wheel until the rim reaches only {TIGHT:.2f} mm into its "
                     f"grooves; it needs {KEEP} mm")
LOOSE = least_engagement(D - 2 * SX, 1)


if __name__ == "__main__":
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = halves + wheels + links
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
    print(f"closest parts {gap:.2f} mm apart; pitch radius {RP:.1f}, wheels {2 * (RB + VD):.1f} across, bend {BEND:.1f} deg round the wheels, "
          f"joints bend {LO:.0f} to {HI:.1f} deg; the ratchet pulls the wheels {TR:.0f} mm further apart, {TP:.1f} mm a click")
    print(f"the tread goes tight {DT + 2 * SX - D:.1f} mm out; a click short of that, the rims still reach "
          f"{TIGHT:.1f} mm into the feet's grooves at worst ({VD - S:.1f} as printed); "
          f"before it's tightened, {LOOSE:.1f} mm{' (it can come off)' if LOOSE < FLEX else ''}")
