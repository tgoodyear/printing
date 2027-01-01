"""Stacking tray for magnetic tiles: six pockets for five shapes, on a 3 inch grid.

The tray is one part and prints as it stands, with no supports. Every pocket has an edge on
an outside wall, with a slot there for lifting the tiles out. The floor is cut back under
each slot, so a finger reaches the bottom tile.

Trays stack: a sloped lip along the outside walls goes round the chamfered foot of the tray
above, which centres it. The plastic left between the pockets is opened up into wells.

The layout is for a 256 mm bed. x and y start at the front left corner of the big square tile.

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from math import asin, cos, sin, sqrt
from pathlib import Path

import trimesh
from manifold3d import CrossSection, JoinType, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", required=True)
p.add_argument("--clear", type=float, default=62.0, help="depth of the pockets: 62 takes ten tiles 6 mm thick")
p.add_argument("--room", type=float, default=1.5, help="space round each tile")
p.add_argument("--floor", type=float, default=3.2, help="thickness of the floor")
p.add_argument("--wall", type=float, default=2.4, help="thinnest wall allowed between two pockets")
p.add_argument("--outer", type=float, default=3.0, help="thickness of the outside walls")
p.add_argument("--fit", type=float, default=0.3, help="gap between the lip and the foot of the tray above")
p.add_argument("--bed", type=float, default=256.0, help="the printer's bed, to check that it fits")
a = p.parse_args()

IN = 25.4
U = 3 * IN                                  # the side every tile shares
S = 242.2                                   # the square all the tiles sit in
H = a.floor + a.clear
EDGE = a.room + a.outer                     # from the outermost tiles to the outside of the tray
LIP, LIP_BASE = 1.7, 2.6                    # the lip's height, and its width where it meets the wall
LONG = 5.7 * IN                             # the tall triangle's long sides, and the angle between them
TIP = 2 * asin(U / 2 / LONG)
EQUAL = U * sqrt(3) / 2


def box(x, y, w, d):
    return [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]


TILES = {
    "large square": box(0, 0, 2 * U, 2 * U),
    "small square on the left": box(0, S - U, U, U),
    "small square on the right": box(S - U, S - U, U, U),
    "right triangle": [(83, S), (83 + U, S - U), (83 + U, S)],
    "equal-sided triangle": [(160, 0), (160 + U, 0), (160 + U / 2, EQUAL)],
    "tall triangle": [(S, 6), (S, 6 + LONG), (S - LONG * sin(TIP), 6 + LONG * cos(TIP))],
}
# outside wall, middle of the slot along that wall, slot width, how far the floor is cut back
SLOTS = [
    ("left", U, 70, 24), ("front", U, 70, 24),                  # large square
    ("left", S - U / 2, 40, 18), ("right", S - U / 2, 40, 18),  # small squares
    ("back", 83 + U - 30, 36, 13),                              # right triangle
    ("front", 160 + U / 2, 40, 18),                             # equal-sided triangle
    ("right", 6 + LONG / 2, 50, 18),                            # tall triangle
]


def flat(points):
    return CrossSection([points])


def grow(shape, by):
    return shape.offset(by, JoinType.Round, 2.0, 64)


def outline(inset=0.0):
    """The tray from above, with rounded corners."""
    r = 7.0
    return grow(flat(box(r - EDGE, r - EDGE, S + 2 * (EDGE - r), S + 2 * (EDGE - r))), r - inset)


def on_wall(shape, wall):
    """Move a shape drawn at the front wall, with x along it and y inwards from its outside face."""
    if wall == "front":
        return shape.translate((0, -EDGE, 0))
    if wall == "back":
        return shape.mirror((0, 1, 0)).translate((0, S + EDGE, 0))
    shape = shape.mirror((1, -1, 0)).translate((-EDGE, 0, 0))       # swaps x and y
    return shape if wall == "left" else shape.mirror((1, 0, 0)).translate((S, 0, 0))


def slot(wall, middle, width, back):
    """An opening down to the floor with rounded shoulders, and the cut in the floor below it."""
    r, top = 8.0, H + LIP
    sides = [flat(box(s * (width / 2 + 50) - 50, -60, 100, top + 60)) for s in (-1, 1)]
    sides = sides[0] + sides[1]
    sides = grow(grow(sides, -r), r)
    gap = flat(box(-width / 2 - r - 1, a.floor, width + 2 * r + 2, top)) - sides
    gap = gap.extrude(EDGE + 1).rotate((90, 0, 0)).translate((middle, EDGE, 0))
    nail = grow(grow(flat(box(-width / 2, -40, width, 40 + back)), -9), 9)
    nail = nail.extrude(a.floor + 2).translate((middle, 0, -1))
    return on_wall(gap + nail, wall)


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
    m -= wells.extrude(H + 9).translate((0, 0, -1))
    for wall, middle, width, back in SLOTS:
        m -= slot(wall, middle, width, back)
    return m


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
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    q = t.translate((-(x0 + x1) / 2, -(y0 + y1) / 2, 0)).to_mesh()
    trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts).export(out / "tray.stl")
    print(f"{x1 - x0:.1f} x {y1 - y0:.1f} x {z1:.1f} mm, {H:g} from one stacked tray to the next, "
          f"{t.volume() / 1000:.0f} cm3, pieces {len(t.decompose())}")
