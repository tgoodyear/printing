"""Find walls that a sliced plate lays down in mid-air.

    python scripts/air.py --plate tile-tray/sliced/tile-tray-pla.gcode.3mf

It reads the plate's G-code layer by layer and looks at every piece of wall with nothing under
it: no plastic that reaches up to it and no support. A wall may cross a gap, or lean out a little,
as long as it is joined to something that holds it and doesn't reach far from there. The distance
is from the loose wall to the nearest held plastic that the same layer joins it to, so a bridge is
measured from its middle to either end. A piece farther than --reach is reported, with its height
and place on the bed, and so is a piece that isn't joined to held plastic at all. The exception is a
speck under 4 mm across that starts within --reach of held plastic, such as the tip of a rounded
bump: the next layers join it up. The unicorn piggy bank has two, and printed fine.

Bambu Studio can warn that a part has floating regions, but not where or how far they reach. A
check on how far faces lean isn't enough either: a wall can lean by no more than 45 degrees and
still start from an edge too thin to print.

print.py runs this before it sends a plate. Exit 0: nothing found. Exit 1: something starts in
mid-air.
"""
import argparse
import math
import re
import sys
import zipfile

import numpy as np
from scipy import ndimage

CELL = 0.4                                  # mm, about one line
TOUCH = 0.05                                # mm of height between layers that still touch
GAP = 0.35                                  # mm a support may stop below what it holds
TALLEST = 0.6  # the thickest layer to expect, from a 0.8 mm nozzle
WALLS = {"Outer wall", "Inner wall", "Overhang wall"}
SUPPORTS = {"Support", "Support interface", "Support transition"}
SKIP = {"Custom", "Prime tower", "Skirt", "Flush", ""}
WORD = re.compile(r"([XYIJE])(-?\d*\.?\d+)")


def layers(lines):
    """(z, height, walls, other plastic, supports) per layer, each of the last three a list of (x0, y0, x1, y1)."""
    x = y = 0.0
    z, height, feature, now = None, None, "", ([], [], [])
    line_height, wall_height = None, None
    for line in lines:
        if line.startswith("; Z_HEIGHT:"):
            new = float(line.split(":")[1])
            if new != z:
                if any(now):
                    yield (z, wall_height or height, *now)
                z, height, now, wall_height = new, None, ([], [], []), None
        elif line.startswith("; LAYER_HEIGHT:"):
            line_height = float(line.split(":")[1])
            if height is None:
                height = line_height
        elif line.startswith("; FEATURE:"):
            feature = line.split(":")[1].strip()
        elif line.startswith("M82"):
            raise ValueError("this G-code uses absolute extrusion (M82); only relative (M83) is read")
        elif line[:3] in ("G0 ", "G1 ", "G2 ", "G3 "):
            w = {k: float(v) for k, v in WORD.findall(line.split(";")[0])}
            nx, ny = w.get("X", x), w.get("Y", y)
            # An arc that ends where it starts is a full circle.
            moves = (nx, ny) != (x, y) or (line[1] in "23" and ("I" in w or "J" in w))
            if height is not None and w.get("E", 0) > 0 and feature not in SKIP and moves:
                into = now[0] if feature in WALLS else now[2] if feature in SUPPORTS else now[1]
                # The height a layer opens with is only the step up from the one before. When the supports have
                # layers of their own in between, the part's layer is thicker than that, and its walls say so.
                # Overhang walls don't count: they can be bridges, whose lines are thicker than the layer.
                if feature in ("Outer wall", "Inner wall"):
                    wall_height = min(wall_height or line_height, line_height)
                points = arc(x, y, nx, ny, w, line[1] == "2") if line[1] in "23" else [(x, y), (nx, ny)]
                into.extend((*p, *q) for p, q in zip(points, points[1:]))
            x, y = nx, ny
    if any(now):
        yield (z, wall_height or height, *now)


def arc(x, y, nx, ny, w, clockwise):
    cx, cy = x + w.get("I", 0), y + w.get("J", 0)
    r, a, b = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
    turn = 2 * math.pi if math.hypot(nx - x, ny - y) < 1e-6 else (a - b if clockwise else b - a) % (2 * math.pi)
    turn *= -1 if clockwise else 1
    n = max(2, int(abs(turn) * r / CELL) + 1)
    return [(cx + r * math.cos(a + turn * i / n), cy + r * math.sin(a + turn * i / n)) for i in range(n)] + [(nx, ny)]


def draw(segments, size):
    """The cells of the bed these lines run through."""
    grid = np.zeros((size, size), bool)
    if segments:
        s = np.array(segments)
        n = (np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]) / (CELL / 2)).astype(int) + 2
        i = np.repeat(np.arange(len(s)), n)
        t = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)) / (n[i] - 1)
        for_x = s[i, 0] + (s[i, 2] - s[i, 0]) * t
        for_y = s[i, 1] + (s[i, 3] - s[i, 1]) * t
        grid[(for_x / CELL).astype(int).clip(0, size - 1), (for_y / CELL).astype(int).clip(0, size - 1)] = True
    return grid


def distance(plastic, held, loose):
    """mm from every loose cell to the nearest held one it is joined to (infinity if there is none),
    and to the nearest held one of all."""
    # Lines lie about a cell apart, so a one-cell gap between two of them still joins them.
    joined, _ = ndimage.label(ndimage.binary_dilation(plastic, np.ones((2, 2))), ndimage.generate_binary_structure(2, 2))
    away = np.full(plastic.shape, np.inf)
    anchors = plastic & held
    if not anchors.any():
        return away, away
    near, (i, j) = ndimage.distance_transform_edt(~anchors, return_indices=True)
    same = loose & (joined[i, j] == joined)
    away[same] = near[same] * CELL
    # The nearest held plastic belongs to another piece: measure to this piece's own, if it has any.
    for k in np.unique(joined[loose & ~same]):
        own = anchors & (joined == k)
        if own.any():
            cells = loose & ~same & (joined == k)
            away[cells] = ndimage.distance_transform_edt(~own)[cells] * CELL
    return away, near * CELL


def in_the_air(lines, reach=8.0, lean=0.6, least=3.0, speck=4.0, bed=260.0):
    """[(z, how far from what holds it, or infinity if nothing does, (x0, y0, x1, y1))], lowest first.

    lean is how far plastic may sit beside what is under it, least the shortest wall worth a word,
    speck the width under which a piece on its own may start close to held plastic."""
    size = int(bed / CELL)
    near = ndimage.generate_binary_structure(2, 2)
    step = max(1, round(lean / CELL))
    found, recent = [], []
    for z, height, walls, other, supports in layers(lines):
        wall, propped = draw(walls, size), draw(supports, size)
        plastic = wall | draw(other, size)
        under = z - height
        # Only what reaches up to this layer holds it. A support may stop up to GAP short, to come off easily.
        # Keep the rest for a while: after a thin support layer, a thicker layer of the part may reach down past it.
        recent = [(top, solid, prop) for top, solid, prop in recent if top > z - TALLEST - GAP]
        if under > TOUCH:  # anything lower lies on the bed
            held = np.zeros((size, size), bool)
            for top, solid, prop in recent:
                if top > under - GAP:
                    held |= prop | solid if top > under - TOUCH else prop
            held = ndimage.binary_dilation(held, near, step)
            loose = wall & ~held
            if loose.any():
                away, beside = distance(plastic, held, loose)
                far = loose & (away > reach)
                if far.any():
                    marks, _ = ndimage.label(ndimage.binary_dilation(loose, near, 2))
                    for k in np.unique(marks[far]):
                        piece = loose & (marks == k)
                        xs, ys = np.nonzero(piece)
                        width = (max(np.ptp(xs), np.ptp(ys)) + 1) * CELL
                        if np.isinf(away[piece]).all() and width < speck and beside[piece].max() <= reach:
                            continue
                        if len(xs) * CELL >= least:
                            box = tuple(round(float(v) * CELL) for v in (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
                            found.append((z, float(away[piece].max()), box))
        recent.append((z, plastic, propped))
    if not recent:
        raise ValueError("no layers found; is this G-code from Bambu Studio?")
    return found


def plate_lines(path):
    """The G-code of a sliced plate, line by line."""
    with zipfile.ZipFile(path) as z, z.open("Metadata/plate_1.gcode") as f:
        for line in f:
            yield line.decode("utf-8", "replace")


def describe(found, most=5):
    lines = [f"  at {z:.2f} mm high, x {b[0]}-{b[2]}, y {b[1]}-{b[3]}: "
             + ("nothing holds it" if math.isinf(d) else f"up to {d:.0f} mm from what holds it")
             for z, d, b in found[:most]]
    return "\n".join(lines + ([f"  and {len(found) - most} more"] if len(found) > most else []))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Find walls that a sliced plate lays down in mid-air.")
    p.add_argument("--plate", required=True, help="a .gcode.3mf")
    p.add_argument("--reach", type=float, default=8.0, help="how far a wall may be from what holds it, in mm")
    a = p.parse_args()
    found = in_the_air(plate_lines(a.plate), a.reach)
    if found:
        print(f"walls start in mid-air:\n{describe(found)}")
        sys.exit(1)
    print("no wall starts in mid-air")
