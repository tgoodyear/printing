"""Stacking tray for magnetic tiles: five pockets for five shapes, on a 3 inch grid.

The tray is one part and prints as it stands, with no supports. The layout is the smallest
rectangle found for the five shapes: the right triangle lies with its long side along the big
square, and the tall triangle fills the corner that leaves.

Every pocket has a slot for lifting the tiles out, with the floor cut back under it so a finger
reaches the bottom tile. Three pockets have theirs in an outside wall. The other two open into
the wells between the pockets, and the outside wall is open there too.

The wells go right through, except for a ledge of floor along the outside walls. The foot of the
tray is chamfered by nearly the thickness of a wall, so a wall without that ledge would start in
mid-air.

Trays stack: a sloped lip along the outside walls goes round the chamfered foot of the tray
above, which centres it.

x and y start at the front left corner of the big square tile. All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from math import asin, cos, sin, sqrt
from pathlib import Path

import trimesh
from manifold3d import CrossSection, JoinType, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", required=True)
p.add_argument("--clear", type=float, default=62.0, help="depth of the pockets: 7.5 a tile plus 2, so 62 takes eight")
p.add_argument("--room", type=float, default=1.5, help="space round each tile")
p.add_argument("--floor", type=float, default=3.2, help="thickness of the floor")
p.add_argument("--wall", type=float, default=2.4, help="thinnest wall allowed between two pockets")
p.add_argument("--outer", type=float, default=3.0, help="thickness of the outside walls")
p.add_argument("--ledge", type=float, default=6.0, help="floor kept inside the outside walls where a well meets them")
p.add_argument("--fit", type=float, default=0.3, help="gap between the lip and the foot of the tray above")
p.add_argument("--bed", type=float, default=256.0, help="the printer's bed, to check that it fits")
a = p.parse_args()

IN = 25.4
U = 3 * IN                                  # the side every tile shares
LONG = 5.7 * IN                             # the tall triangle's long sides, and the angle between them
TIP = 2 * asin(U / 2 / LONG)
EQUAL = U * sqrt(3) / 2                     # heights of the other two triangles, off their long sides
RIGHT = U / sqrt(2)
NEXT = 2 * U + 5.4                          # where the tiles beyond the big square start
W, D = NEXT + RIGHT, NEXT + U               # the rectangle all the tiles sit in
H = a.floor + a.clear
EDGE = a.room + a.outer                     # from the outermost tiles to the outside of the tray
LIP, LIP_BASE = 1.7, 2.6                    # the lip's height, and its width where it meets the wall


def box(x, y, w, d):
    return [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]


Y = NEXT + 5                                # the equal-sided triangle's flat side
TILES = {
    "large square": box(0, 0, 2 * U, 2 * U),
    "small square": box(0, NEXT, U, U),
    "equal-sided triangle": [(U + 5.4, Y), (2 * U + 5.4, Y), (1.5 * U + 5.4, Y + EQUAL)],
    "tall triangle": [(W, D - LONG), (W, D), (W - LONG * sin(TIP), D - LONG * (1 - cos(TIP)))],
    "right triangle": [(NEXT, 0), (W, RIGHT), (NEXT, 2 * RIGHT)],
}
FRONT, RIGHT_WALL, BACK, LEFT = 0, 90, 180, -90
# where the slot starts, the way it faces, its width, how far it goes in, and how far the floor is cut back
SLOTS = [
    ((-EDGE, U), LEFT, 70, EDGE, 24), ((U, -EDGE), FRONT, 70, EDGE, 24),            # large square
    ((-EDGE, NEXT + U / 2), LEFT, 40, EDGE, 18),                                    # small square
    ((W + EDGE, D - LONG / 2), RIGHT_WALL, 50, EDGE, 18),                           # tall triangle
    ((U + 5.4 + U / 4 - 7, Y + EQUAL / 2 + 4), -120, 30, 9, 20),                    # equal-sided, from its well
    ((U + 18, D + EDGE), BACK, 26, EDGE, 0),                                        # and that well's outside wall
    ((NEXT + RIGHT / 2 + 5, RIGHT / 2 - 5), 45, 30, 9, 20),                         # right triangle, from its well
    ((W - 21, -EDGE), FRONT, 26, EDGE, 0),                                          # and that well's outside wall
]


def flat(points):
    return CrossSection([points])


def grow(shape, by):
    return shape.offset(by, JoinType.Round, 2.0, 64)


def outline(inset=0.0):
    """The tray from above, with rounded corners."""
    r = 7.0
    return grow(flat(box(r - EDGE, r - EDGE, W + 2 * (EDGE - r), D + 2 * (EDGE - r))), r - inset)


def slot(start, turn, width, far, back):
    """An opening down to the floor with rounded shoulders, and the cut in the floor below it.
    Drawn at the front wall, with x along the wall and y inwards, then turned to face its own way."""
    r, top = 8.0, H + LIP
    sides = [flat(box(s * (width / 2 + 50) - 50, -60, 100, top + 60)) for s in (-1, 1)]
    sides = sides[0] + sides[1]
    sides = grow(grow(sides, -r), r)
    gap = flat(box(-width / 2 - r - 1, a.floor, width + 2 * r + 2, top)) - sides
    cut = gap.extrude(far + 1).rotate((90, 0, 0)).translate((0, far, 0))
    nail = flat(box(-width / 2, -1, width, 1 + far))
    if back:
        nail = grow(grow(flat(box(-width / 2, -40, width, 40 + back)), -9), 9) ^ flat(box(-width, -1, 2 * width, 99))
    cut += nail.extrude(a.floor + 2).translate((0, 0, -1))
    return cut.rotate((0, 0, turn)).translate((*start, 0))


def tray():
    pockets = {n: grow(flat(t), a.room) for n, t in TILES.items()}
    names = list(pockets)
    for i, n in enumerate(names):
        for m in names[:i]:
            if (grow(pockets[n], a.wall / 2 - .01) ^ grow(pockets[m], a.wall / 2 - .01)).area() > .001:
                raise SystemExit(f"less than {a.wall:g} mm between the {n} and the {m}")
    taken = CrossSection()
    for c in pockets.values():
        taken += c
    wells = grow(grow(outline(a.outer) - grow(taken, a.wall), -4), 4)       # nothing narrower than 8 mm

    foot = LIP_BASE + a.fit                 # the foot is chamfered by this much at 45 degrees
    steps = [outline(foot).extrude(.01), outline().extrude(H - foot).translate((0, 0, foot))]
    m = Manifold.batch_hull(steps)
    rim = outline().extrude(LIP).translate((0, 0, H))
    rim -= Manifold.batch_hull([outline(LIP_BASE).extrude(.01).translate((0, 0, H - .01)),
                                outline(LIP_BASE - LIP).extrude(.01).translate((0, 0, H + LIP))])
    m += rim
    m -= taken.extrude(H + 9).translate((0, 0, a.floor))
    m -= wells.extrude(H + 9).translate((0, 0, a.floor))
    m -= (wells ^ outline(a.outer + a.ledge)).extrude(H + 9).translate((0, 0, -1))
    for cut in SLOTS:
        m -= slot(*cut)
    return m


def in_the_air(t, layer=0.24, line=0.8):
    """The first height where something starts with nothing under it, or None.
    Parts of a layer thinner than `line` don't count as something to stand on."""
    under, z = None, layer / 2
    while z < H + LIP:
        here = grow(grow(t.slice(z), -line / 2), line / 2)
        if under is not None:
            loose = t.slice(z) - grow(under, layer + line / 2)
            if loose.area() > .5:
                return z, loose
        under, z = here, z + layer
    return None


if __name__ == "__main__":
    t = tray()
    x0, y0, z0, x1, y1, z1 = t.bounding_box()
    if max(x1 - x0, y1 - y0) > a.bed:
        raise SystemExit(f"{x1 - x0:.1f} x {y1 - y0:.1f} mm doesn't fit the bed")
    overlap = (t ^ t.translate((0, 0, H))).volume()
    if overlap > .01:
        raise SystemExit(f"stacked trays run into each other by {overlap:.2f} mm3")
    for n, shape in TILES.items():
        if (t ^ grow(flat(shape), a.room - .02).extrude(H).translate((0, 0, a.floor + .01))).volume() > .01:
            raise SystemExit(f"the {n} doesn't have {a.room:g} mm round it")
    air = in_the_air(t)
    if air:
        raise SystemExit(f"{air[1].area():.1f} mm2 starts in mid-air at {air[0]:.2f} mm, within {[round(v, 1) for v in air[1].bounds()]}")
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    q = t.translate((-(x0 + x1) / 2, -(y0 + y1) / 2, 0)).to_mesh()
    trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts).export(out / "tray.stl")
    print(f"{x1 - x0:.1f} x {y1 - y0:.1f} x {z1:.1f} mm, {H:g} from one stacked tray to the next, "
          f"{t.volume() / 1000:.0f} cm3, pieces {len(t.decompose())}")
