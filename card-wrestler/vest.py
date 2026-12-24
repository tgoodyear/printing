"""The pattern on the figure's vest: flames and sparks on the front and sides, piping, and lettering on the back.

Everything is drawn flat, as arc length round the vest against height, and
stands PROUD of the vest in a second colour. The letters are strokes of one
width with their corners cut, so they need no font and print from a 0.4 mm
nozzle: every stroke and gap is at least two lines wide.

All sizes in mm, in the figure's coordinates.
"""
import numpy as np

RX, RY, CY = 23.6, 15.6, -0.5       # the vest in plan
Z0, Z1 = 40.2, 57.0                 # its colour, from the hem to under the hair
PROUD, DEEP = 0.5, 1.6              # how far the pattern stands out, and the depth of its colour
STROKE = 1.05
SPACE = 1.6                         # between words, besides the gap either side
LO, HI = (-30, -19, 39), (30, 21, 58)
BACK = 17.6                         # half the width of the lettered panel, along the arc

GLYPHS = {
    "A": [[(0, 0), (0, .62), (.3, 1), (.7, 1), (1, .62), (1, 0)], [(0, .38), (1, .38)]],
    "B": [[(0, .52), (.72, .52), (1, .66), (1, .86), (.72, 1), (0, 1), (0, 0), (.72, 0), (1, .16), (1, .38), (.72, .52)]],
    "E": [[(1, 1), (0, 1), (0, 0), (1, 0)], [(0, .5), (.85, .5)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    "O": [[(.28, 0), (0, .2), (0, .8), (.28, 1), (.72, 1), (1, .8), (1, .2), (.72, 0), (.28, 0)]],
    "R": [[(0, 0), (0, 1), (.72, 1), (1, .84), (1, .62), (.72, .46), (0, .46)], [(.5, .46), (1, 0)]],
    "T": [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]],
    "Y": [[(0, 1), (.5, .48), (1, 1)], [(.5, .48), (.5, 0)]],
}
# (text, height of the bottom, letter height, letter width, gap), all to the outside of the strokes
LINES = [("OH YEAH", 49.6, 6.4, 4.4, 1.0), ("BROTHER", 42.2, 6.2, 4.1, 0.95)]

_t = np.linspace(-np.pi, np.pi, 2881)
_s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(RX * np.sin(_t)), np.diff(RY * np.cos(_t))))])
_s -= _s[-1] / 2                    # arc length from the front


def arc(x, y):
    """Arc length round the vest from the front, and from the back, both growing towards the viewer's right."""
    t = np.arctan2(x / RX, (y - CY) / RY)
    s = np.interp(t, _t, _s)
    return s, np.where(s > 0, _s[-1] - s, -(s + _s[-1]))


def segment(px, py, a, b):
    ex, ey = b[0] - a[0], b[1] - a[1]
    k = np.clip(((px - a[0]) * ex + (py - a[1]) * ey) / (ex * ex + ey * ey), 0, 1)
    return np.hypot(px - a[0] - k * ex, py - a[1] - k * ey)


def letters(u, z):
    d = np.full(np.broadcast(u, z).shape, 9.0)
    for text, z0, h, w, gap in LINES:
        widths = [SPACE if ch == " " else w for ch in text]
        width = sum(widths) + (len(text) - 1) * gap
        for i, ch in enumerate(text):
            if ch == " ":
                continue
            x0 = -width / 2 + sum(widths[:i]) + i * gap + STROKE / 2
            place = lambda p: (x0 + p[0] * (w - STROKE), z0 + STROKE / 2 + p[1] * (h - STROKE))
            for run in GLYPHS[ch]:
                for a, b in zip(run, run[1:]):
                    d = np.minimum(d, segment(u, z, place(a), place(b)) - STROKE / 2)
    return d


def flames(s, z):
    m = np.abs(s)
    d = np.full(np.broadcast(s, z).shape, 9.0)
    for c, half, tall, curl in ((12.4, 3.4, 9.5, 1.2), (17.6, 4.0, 14.5, 2.2), (23.6, 4.0, 11.0, 1.8), (29.6, 4.0, 14.0, 2.2), (35.6, 4.0, 10.0, 1.8)):
        k = np.clip((z - 41.4) / tall, 0, 1.3)
        lean = curl * (np.sin(k * 3.6) * k + 0.5 * k * k)
        d = np.minimum(d, (np.abs(m - c - lean) - half * np.clip(1 - k, 0, None) ** 1.05) * 0.8 + 9.0 * (k >= 1))
    for c, h, r in ((13.6, 53.4, 0.75), (21.6, 54.4, 0.85), (24.8, 53.8, 0.6), (33.2, 55.0, 0.8), (35.8, 52.8, 0.65)):
        d = np.minimum(d, np.hypot(m - c, z - h) - r)
    return np.maximum(d, m - 38.0)


def pattern(x, y, z):
    """Negative inside the pattern."""
    s, u = arc(x, y)
    w = 8.0 + (62.5 - z) * 0.18
    piping = np.where(y > 3.0, np.abs(np.abs(x) - w - 0.75) - 0.75, 9.0)
    art = np.where(np.abs(u) < BACK, letters(u, z), np.minimum(flames(s, z), 9.0))
    d = np.minimum(piping, art)
    return np.maximum(d, np.maximum(Z0 + 0.8 - z, z - Z1))


def grid(F):
    """The part of a field's grid the vest covers: its slices and coordinates."""
    lo, hi = np.array(LO, float), np.array(HI, float)
    i0 = np.clip(np.floor((lo - F.lo) / F.h).astype(int), 0, F.n); i1 = np.clip(np.ceil((hi - F.lo) / F.h).astype(int) + 1, 0, F.n)
    ax = [F.lo[i] + F.h * np.arange(i0[i], i1[i]) for i in range(3)]
    return tuple(slice(a, b) for a, b in zip(i0, i1)), (ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :])


def emboss(F):
    """Raise the pattern on the sculpted surface, its edges sloped over 0.3 mm."""
    cut, (x, y, z) = grid(F)
    F.d[cut] -= (PROUD * np.clip(0.5 - pattern(x, y, z) / 0.3, 0, 1)).astype(np.float32)
