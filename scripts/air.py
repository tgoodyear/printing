"""Find walls that a sliced plate lays down in mid-air.

    python scripts/air.py --plate tile-tray/sliced/tile-tray-pla.gcode.3mf

It reads the plate's G-code layer by layer and looks at every piece of wall with nothing under
it: no plastic in the layer below and no support. A wall may cross a gap, or lean out a little,
as long as it is close to something that holds it. The distance that counts is from the loose
piece to the nearest held plastic in the same layer, so a bridge is measured from its middle to
either end, and a piece that starts on its own is measured to the next thing on the plate. A piece
farther than --reach is reported, with its height and place on the bed.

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
WALLS = {"Outer wall", "Inner wall", "Overhang wall"}
SUPPORTS = {"Support", "Support interface", "Support transition"}
SKIP = {"Custom", "Prime tower", "Skirt", "Flush", ""}
WORD = re.compile(r"([XYIJE])(-?\d*\.?\d+)")


def layers(lines):
    """(z, walls, other plastic, supports) per layer, each a list of (x0, y0, x1, y1)."""
    x = y = 0.0
    z, feature, now = None, "", ([], [], [])
    for line in lines:
        if line.startswith("; Z_HEIGHT:"):
            if z is not None and any(now):
                yield (z, *now)
            z, now = float(line.split(":")[1]), ([], [], [])
        elif line.startswith("; FEATURE:"):
            feature = line.split(":")[1].strip()
        elif line[:3] in ("G0 ", "G1 ", "G2 ", "G3 "):
            w = {k: float(v) for k, v in WORD.findall(line.split(";")[0])}
            nx, ny = w.get("X", x), w.get("Y", y)
            if z is not None and w.get("E", 0) > 0 and feature not in SKIP and (nx, ny) != (x, y):
                into = now[0] if feature in WALLS else now[2] if feature in SUPPORTS else now[1]
                points = arc(x, y, nx, ny, w, line[1] == "2") if line[1] in "23" else [(x, y), (nx, ny)]
                into.extend((*p, *q) for p, q in zip(points, points[1:]))
            x, y = nx, ny
    if z is not None and any(now):
        yield (z, *now)


def arc(x, y, nx, ny, w, clockwise):
    cx, cy = x + w.get("I", 0), y + w.get("J", 0)
    r, a, b = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
    turn = (a - b if clockwise else b - a) % (2 * math.pi) * (-1 if clockwise else 1)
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


def in_the_air(lines, reach=8.0, lean=0.6, least=3.0, bed=260.0):
    """[(z, how far from anything that holds it, (x0, y0, x1, y1))], lowest first.

    lean is how far plastic may sit beside what is under it, least the shortest wall worth a word."""
    size = int(bed / CELL)
    near = ndimage.generate_binary_structure(2, 2)
    step = max(1, round(lean / CELL))
    found, below, props, last = [], None, None, None
    for z, walls, other, supports in layers(lines):
        wall = draw(walls, size)
        plastic = wall | draw(other, size)
        if below is not None:
            # A support stops a layer short of what it holds, so it counts from two layers down too.
            held = ndimage.binary_dilation(below | props, near, step)
            loose = wall & ~held
            if loose.any():
                away = ndimage.distance_transform_edt(~(plastic & held)) * CELL if (plastic & held).any() else np.full(wall.shape, bed)
                far = loose & (away > reach)
                if far.any():
                    marks, _ = ndimage.label(ndimage.binary_dilation(loose, near, 2))
                    for k in np.unique(marks[far]):
                        xs, ys = np.nonzero(loose & (marks == k))
                        if len(xs) * CELL >= least:
                            box = tuple(round(float(v) * CELL) for v in (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
                            found.append((z, float(away[loose & (marks == k)].max()), box))
        propped = draw(supports, size)
        props = propped if last is None else propped | last
        last, below = propped, plastic | propped
    return found


def plate_lines(path):
    """The G-code of a sliced plate, line by line."""
    with zipfile.ZipFile(path) as z, z.open("Metadata/plate_1.gcode") as f:
        for line in f:
            yield line.decode("utf-8", "replace")


def describe(found, most=5):
    lines = [f"  at {z:.2f} mm high, x {b[0]}-{b[2]}, y {b[1]}-{b[3]}: up to {d:.0f} mm from anything that holds it"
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
