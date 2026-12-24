"""The figure's sunglasses: a chunky wraparound frame with recessed, patterned lenses.

The frame is drawn flat, as an outline of arc length round the face against
height, and wrapped onto an upright elliptic shell in front of the eyes. The
lenses are inlaid in black, and their patterns are bars left in the frame's
colour, so the shades need one filament besides the hair's. The underside
slopes at about 31 degrees, which prints without supports in 0.12 mm layers.

All sizes in mm, in the figure's coordinates.
"""
import numpy as np

import sdf
from hats import poly_dist
from sdf import Shape

STYLES = ["glint", "shutter", "flames", "chevrons"]
C = (0.0, 2.0)                  # axis of the shell
RX, RY = 20.4, 19.7             # its outer half-widths, at the frame's face
R = 0.5 * (RX + RY)
DEEP = 4.5                      # how far the frame reaches in, to root in the face
RECESS, INLAY = 0.6, 1.1        # how far the lenses sit back from the frame, and the depth of their colour
RIM = 1.35                      # width of the frame round each lens
LO, HI = (-22, 1.5, 78), (22, 23, 98)

OUTLINE = [(0, 92.5), (3.5, 92.4), (18.0, 95.0), (21.5, 94.2), (27.0, 93.0), (27.0, 89.8), (21.5, 89.2), (17.0, 85.6),
           (9.0, 84.0), (4.6, 85.2), (2.7, 88.0), (0, 88.8)]


def coords(x, y):
    t = np.arctan2(x / RX, (y - C[1]) / RY)
    d = (np.sqrt((x / RX) ** 2 + ((y - C[1]) / RY) ** 2) - 1.0) * min(RX, RY)
    return t * R, d


def outline(s, z):
    full = [(-a, b) for a, b in reversed(OUTLINE[1:-1])]
    return poly_dist(s, z, OUTLINE + full)


def lens(s, z, style):
    """Negative on the dark part of the lenses."""
    m = np.abs(s)
    d = np.maximum(outline(s, z) + RIM, np.maximum(0.9 - m, m - 20.2))
    if style == "glint":          # two slanting glints on each lens
        u = s * 0.8 - (z - 89.0) * 0.6
        bars = np.minimum.reduce([np.maximum(np.abs(u - c) - w, 0) - 1e-3 + np.minimum(np.abs(u - c) - w, 0) for c, w in ((9.2, 0.95), (11.9, 0.5), (-8.0, 0.95), (-5.3, 0.5))])
    elif style == "shutter":      # level slats
        bars = np.abs((z - 85.0) % 2.3 - 1.15) - 0.55
    elif style == "flames":       # flames up from the lower rim
        base = np.interp(m, [2.7, 4.6, 9.0, 17.0, 21.5], [88.0, 85.2, 84.0, 85.6, 89.2]) + RIM - 0.3
        bars = np.full(np.broadcast(m, z).shape, 9.0)
        for c, w, tall in ((5.6, 2.7, 4.6), (10.0, 3.2, 6.6), (15.2, 3.0, 5.2)):
            k = np.clip((z - base) / tall, 0, 1.2)
            lean = 1.7 * np.sin(k * 3.4) * k + 1.3 * k * k      # each one curls outward
            bars = np.minimum(bars, (np.abs(m - c - lean) - w * np.clip(1 - k, 0, None) ** 1.3) * 0.75 + 9.0 * (k >= 1))
    elif style == "chevrons":     # sideways arrowheads pointing out
        v = (m + np.abs(z - 88.6) * 0.8) % 4.0
        bars = (np.abs(v - 2.0) - 0.65) * 0.78
    return np.maximum(d, -bars)


def frame_shape(style):
    def f(x, y, z):
        s, d = coords(x, y)
        o = outline(s, z)
        sunk = RECESS * np.clip(0.5 - lens(s, z, style) / 0.3, 0, 1)
        under = outline(s, z - np.minimum(d, 0) * 0.6)          # deeper in, the outline reaches lower: the sloped underside
        side = np.where(z < 89.0, np.maximum(under, z - 89.0), o)
        return np.maximum(sdf.smax(d + sunk, np.minimum(side, o), 0.5), np.maximum(-DEEP - d, 2.5 - y))
    return Shape(f, LO, HI)


def lens_shape(style):
    def f(x, y, z):
        s, d = coords(x, y)
        return np.maximum(np.maximum(d - 0.5, -(RECESS + INLAY) - d), lens(s, z, style))
    return Shape(f, LO, HI)
