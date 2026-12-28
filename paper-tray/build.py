"""Stacking paper tray: letter paper, open along the long side, for a printer too small to lay it flat.

The tray is about 292 x 224 mm, so it can't lie on a 256 mm bed. It prints standing on
its back wall and turned 45 degrees instead. The floor and both sides are then upright
walls, so it needs no supports.

Rails along the tops of the sides fit grooves under the tray above. The grooves have
closed ends, so a stacked tray lifts off but doesn't slide.

As modelled x runs across the tray, y up from the table and z from the back wall to the
open front. The STL is the same way round, turned 45 degrees on the bed.

All sizes in mm. Run:

    python build.py --out-dir out
"""
import argparse
from pathlib import Path

import trimesh
from manifold3d import CrossSection, JoinType, Manifold

p = argparse.ArgumentParser()
p.add_argument("--out-dir", required=True)
p.add_argument("--long", type=float, default=279.4, help="the paper's long side, which runs across the tray")
p.add_argument("--short", type=float, default=215.9, help="the paper's short side, front to back")
p.add_argument("--room", type=float, default=2.3, help="space on each side of the paper and behind it")
p.add_argument("--height", type=float, default=40.0, help="from the table to the tops of the sides, which is also the step between stacked trays")
p.add_argument("--floor", type=float, default=4.0, help="thickness of the floor")
p.add_argument("--wall", type=float, default=4.2, help="thickness of the sides and the back")
p.add_argument("--rail", type=float, default=2.2, help="how far the rails stand up")
p.add_argument("--fit", type=float, default=0.25, help="gap round a rail in its groove")
p.add_argument("--notch", type=float, default=90.0, help="width of the finger notch in the front edge; 0 for none")
p.add_argument("--bed", type=float, default=256.0, help="the printer's bed, to check that it fits")
p.add_argument("--brim", type=float, default=5.0, help="brim_width in slice.json, which has to fit on the bed too")
p.add_argument("--tall", type=float, default=256.0, help="the printer's height, to check that it fits")
a = p.parse_args()

W = a.long + 2 * (a.room + a.wall)
D = a.wall + a.room + a.short + 2       # the floor reaches 2 mm past the paper
H, F, T = a.height, a.floor, a.wall
RAIL_IN = 2.3                           # the middle of a rail, in from the outside of its wall
RAIL_BASE, RAIL_TIP = 1.8, 1.2
RAIL_ENDS = 6.0, D - 10.0               # where the rails start and stop, from the back


def section():
    """The tray from the front, without its back: the floor and two sides."""
    c, k = .6, 1.5                      # the outside corners, and the inside ones where the sides meet the floor
    half = [(W / 2 - c, 0), (W / 2, c), (W / 2, H - c), (W / 2 - c, H), (W / 2 - T + c, H), (W / 2 - T, H - c),
            (W / 2 - T, F + k), (W / 2 - T - k, F)]
    return CrossSection([half + [(-x, y) for x, y in half[::-1]]])


def rail(x, y, gap=0.0):
    """A rail standing on height y, or with a gap the groove that takes it. The ends slope 45 degrees,
    so neither the start of a rail nor the closed top of a groove overhangs more than that."""
    base, tip, tall = RAIL_BASE / 2 + gap, RAIL_TIP / 2 + gap, a.rail + gap
    z0, z1 = RAIL_ENDS[0] - gap, RAIL_ENDS[1] + gap
    low = [(x + s * base, y - .01, z) for s in (-1, 1) for z in (z0, z1)]
    high = [(x + s * tip, y + tall, z) for s in (-1, 1) for z in (z0 + tall, z1 - tall)]
    return Manifold.hull_points(low + high)


def notch():
    """A place to get a finger under the paper, with rounded corners."""
    deep, r = 24.0, 10.0
    w = a.notch / 2
    cut = CrossSection([[(-w, -deep), (w, -deep), (w, 40), (-w, 40)]])
    cut = cut.offset(-r).offset(r, JoinType.Round, 2.0, 64)
    return cut.extrude(F + 2).rotate((90, 0, 0)).translate((0, F + 1, D))


def across(pts, x0, x1):
    """A shape drawn as (z, y) corners, anticlockwise, pulled across the tray from x0 to x1."""
    return CrossSection([pts]).extrude(x1 - x0).rotate((0, -90, 0)).translate((x1, 0, 0))


def tray():
    m = section().extrude(D)
    m += Manifold.cube((W - 1.2, H, T)).translate((.6 - W / 2, 0, 0))
    k = 1.5                             # where the back meets the floor
    m += across([(T - .1, F - .1), (T + k, F - .1), (T - .1, F + k)], T - W / 2, W / 2 - T)
    if a.notch:
        m -= notch()
    c = 6.0                             # the front top corner of each side
    m -= across([(D - c, H + .1), (D + .1, H - c), (D + .1, H + .1)], -W, W)
    for x in (RAIL_IN - W / 2, W / 2 - RAIL_IN):
        m += rail(x, H)
        m -= rail(x, 0, a.fit)
    return m


if __name__ == "__main__":
    t = tray()
    printed = t.rotate((0, 0, 45))
    x0, y0, z0, x1, y1, z1 = printed.bounding_box()
    wide, deep = x1 - x0 + 2 * a.brim, y1 - y0 + 2 * a.brim
    if max(wide, deep) > a.bed or z1 - z0 > a.tall:
        raise SystemExit(f"{wide:.1f} x {deep:.1f} x {z1 - z0:.1f} mm with its brim doesn't fit the printer")
    printed = printed.translate((-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    q = printed.to_mesh()
    trimesh.Trimesh(q.vert_properties[:, :3], q.tri_verts).export(out / "tray.stl")
    print(f"{W:.1f} wide x {D:.1f} deep x {H:g} high plus {a.rail:g} of rail, {H - F:g} clear between stacked floors; "
          f"prints {x1 - x0:.1f} x {y1 - y0:.1f} x {z1 - z0:.1f}, {t.volume() / 1000:.0f} cm3, pieces {len(t.decompose())}")
