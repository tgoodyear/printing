"""The figure's hats, and the pin that holds one on.

Every hat stands upright on its brim at z = 0 and prints that way. A shallow
hollow in its underside sits on the domed top of the head, and a separate pin
joins the two. Both ends of the pin are split into prongs with a lip that has
to squeeze past its socket's wall before opening into a wider chamber. The lip
on the hat's end has a steep lower face, so the pin stays in the hat. The one
on the head's end is sloped, so a firm pull takes the hat off and leaves only
a hole in the hair. The pin prints lying down, so its prongs bend along the
layers and not across them.

A hat is one main colour with a second colour inlaid INLAY deep and standing
slightly proud. With the second colour on the other nozzle, a layer needs one
nozzle swap and no purge.

All sizes in mm. Heights for the pin, sockets and dome are from the plane the
hat's brim sits on, and their axis is at x = 0, y = CY * size.
"""
import numpy as np
from manifold3d import CrossSection, Manifold

import sdf
from sdf import Field, Shape

STYLES = ["stars", "flames", "diamonds", "bolts"]
SEG = 96
CY = -1.4                 # the crown's centre: the head is deeper behind than in front
INLAY = 1.3               # depth of the second colour, three 0.42 mm walls
TH = 2.4                  # brim thickness

# The dome of hair the hat sits on, and the hat's hollow over it: a cone just steeper than the dome, so they touch
# in a ring near the rim. set_drop() works out the rest from how deep the head goes into the hat.
SEAT = (15.5, 14.4)       # half-widths of the ring, inside the 82% crown
CURVE = 21.5              # half-width at which the dome's curve would stand upright

# The pin and its sockets.
PIN_R, GAP, CHAMBER = 4.0, 0.1, 0.5   # stem radius; how far the sockets and their chambers go beyond it
HEAD_BITE, HAT_BITE = 0.3, 0.25       # how far each end's lip goes beyond the stem
SPLIT = 2.8               # width of the slots between the prongs
PIN_FLAT = 3.2            # the pin's flats, above and below its axis as it prints
HAT_LIP, HAT_TIP = 15.9, 19.0         # where the hat end's lip starts, and the tip
PRELOAD = 0.1             # how much further the head's shoulder sits than the lip, so the pin pulls the hat down


def set_drop(drop):
    """Sit the hat `drop` lower on the same head."""
    global DOME, HOLLOW, CEILING, WEB, HEAD_LIP, HEAD_TIP
    DOME = 3.7 + drop                            # height of the dome above the brim's underside
    root = np.sqrt(1 - (SEAT[0] / CURVE) ** 2)
    HOLLOW = DOME / (1 - root) * SEAT[0] / CURVE ** 2 / root + 0.02      # slope of the hollow: the dome's at the ring
    CEILING = DOME + 0.7                         # the hollow's flat top, a narrow ring round the pin
    WEB = (DOME - 1.6, DOME + 1.1)               # the pin's solid middle; the prongs bend from its ends
    HEAD_LIP, HEAD_TIP = DOME - 13.3, DOME - 17.1


set_drop(0.0)


def revolve(pts):
    return Manifold.revolve(CrossSection([pts]), SEG)


def pin():
    """The pin as it sits in the figure, prongs spreading in x."""
    r, l, u = PIN_R, PIN_R + HEAD_BITE, PIN_R + HAT_BITE
    m = revolve([(0, HEAD_TIP), (r - 0.8, HEAD_TIP), (l, HEAD_LIP - 1.2), (l, HEAD_LIP - 0.6), (r, HEAD_LIP),
                 (r, HAT_LIP), (u, HAT_LIP + 0.13), (u, HAT_LIP + 0.8), (r - 0.8, HAT_TIP), (0, HAT_TIP)])
    m = m.trim_by_plane((0, 1, 0), -PIN_FLAT).trim_by_plane((0, -1, 0), -PIN_FLAT)
    for z0, z1 in ((HEAD_TIP - 1, WEB[0]), (WEB[1], HAT_TIP + 1)):
        m -= Manifold.cube((SPLIT, 4 * r, z1 - z0)).translate((-SPLIT / 2, -2 * r, z0))
    return m


def pin_to_print():
    """The pin on one of its flats, lying along x."""
    return pin().rotate((90, 0, 0)).rotate((0, 0, 90)).translate((0.5 * (HAT_TIP + HEAD_TIP) * -1, 0, PIN_FLAT))


def hat_cut():
    """The hollow and the pin's socket, cut from the hat; roofed at 45 degrees."""
    r, c, top = PIN_R + GAP, PIN_R + CHAMBER, HAT_TIP - 0.2
    cone = Manifold.cylinder(SEAT[0] * HOLLOW, SEAT[0], 0.0, SEG).scale((1, SEAT[1] / SEAT[0], 1)).trim_by_plane((0, 0, -1), -CEILING)
    rim = Manifold.cylinder(1.0, SEAT[0], SEAT[0], SEG).scale((1, SEAT[1] / SEAT[0], 1)).translate((0, 0, -1.0))
    z0 = HAT_LIP
    return cone + rim + revolve([(0, 0), (r, 0), (r, z0), (c, z0 + 0.2), (c, top), (0, top + c)])


def head_cut():
    """The pin's socket in the head, with a small lead-in at its mouth."""
    r, c = PIN_R + GAP, PIN_R + CHAMBER
    z0 = HEAD_LIP - 2 * GAP - PRELOAD       # the lip slopes 0.3 in 0.6
    return revolve([(0, HEAD_TIP - 0.4), (c, HEAD_TIP - 0.4), (c, z0 - 2 * (c - r)), (r, z0), (r, DOME - 0.9), (r + 1.2, DOME + 0.3), (0, DOME + 0.3)])


def gauge():
    """A small block with the head's socket, to try the hat on before printing the body."""
    lo, hi = HEAD_TIP - 2.4, DOME - 0.6
    return (Manifold.cylinder(hi - lo, 7.5, 7.5, SEG).translate((0, 0, lo)) - head_cut()).translate((0, 0, -lo))


def dome(x, y, cy):
    """Height of the top of the head: a dome inside the ring, falling away outside it, less so over the brows."""
    q = np.sqrt((x / SEAT[0]) ** 2 + ((y - cy) / SEAT[1]) ** 2) * SEAT[0]
    b = DOME / (1 - np.sqrt(1 - (SEAT[0] / CURVE) ** 2))
    inside = DOME - b * (1 - np.sqrt(np.maximum(1 - (np.minimum(q, SEAT[0]) / CURVE) ** 2, 0)))
    front = np.clip((y - cy) / 15.0, 0, 1)
    past = np.maximum(q - SEAT[0], 0)
    outside = (0.32 * past + 0.05 * past ** 2) * (1 - 0.85 * front)
    # Strands combed back from the middle of the hairline.
    dx, dy = x, 15.0 - y
    comb = 0.5 + 0.5 * np.cos(np.arctan2(dx, dy + 6.0) * 30)
    ring = np.clip(np.abs(q - SEAT[0]) / 2.0, 0, 1)     # none on the ring itself, so the hat sits true
    return inside - outside - 0.5 * comb * ring * np.clip(np.hypot(dx, dy + 6.0) / 12.0, 0, 1)


# ---------------------------------------------------------------- shapes shared by the hats
def polar(x, y, z, rx, ry):
    """Angle round the crown from the front, and arc length along a circle of the mean radius."""
    t = np.arctan2(x / rx, (y - CY) / ry)
    return t, t * 0.5 * (rx + ry)


class Hat:
    def __init__(self, res, height=33.0, taper=(4.6, 5.4), brim=(37.0, 31.0), roll=0.6, flat=22.5, pinch=0.35, crease="cattle"):
        self.res, self.H, self.taper, self.brim, self.roll, self.pinch, self.crease = res, height, taper, brim, roll, pinch, crease
        self.rx, self.ry, self.flat = 21.6, 20.2, flat

    def radii(self, z):
        k = np.clip(z / self.H, 0, 1)
        k = 0.35 * k + 0.65 * k * k       # near upright at the band, leaning in towards the top
        return self.rx - self.taper[0] * k, self.ry - self.taper[1] * k

    def crown(self, x, y, z):
        """Distance to the crown's side wall, before its top is shaped."""
        rx, ry = self.radii(z)
        return (np.sqrt((x / rx) ** 2 + ((y - CY) / ry) ** 2) - 1.0) * np.minimum(rx, ry)

    def lift(self, x, y):
        """Height of the brim's underside and its slope: flat in the middle, rolled up at the sides,
        the roll closing in towards the front so the brim comes to a soft point."""
        flat = self.flat - self.pinch * np.clip(np.abs(y) - 8.0, 0, None)
        u = np.abs(x) - flat
        root = np.sqrt(u * u + 4.0)          # a short bend, so little of the underside is near level
        g = 0.5 * (u + root)
        g0 = 0.5 * (-self.flat + np.sqrt(self.flat ** 2 + 4.0))
        return self.roll * np.maximum(g - g0, 0), self.roll * 0.5 * (1 + u / root)

    def edge(self, x, y):
        """Roughly the distance outside the brim's outline."""
        bx, by = self.brim
        k = np.sqrt((x / bx) ** 2 + (y / by) ** 2) + 1e-9
        grad = np.sqrt((x / bx ** 2) ** 2 + (y / by ** 2) ** 2) / k + 1e-9
        return (k - 1.0) / grad

    def field(self):
        bx, by = self.brim
        F = Field((-bx - 3, -by - 3, -0.5), (bx + 3, by + 3, self.H + 2), self.res)
        box = ((-bx - 2, -by - 2, -0.5), (bx + 2, by + 2, self.H + 1))

        def brim_f(x, y, z):
            h, dh = self.lift(x, y)
            n = np.sqrt(1 + dh * dh)
            t = 0.5 * TH * n
            return sdf.smax((np.abs(z - h - t) - t) / n, self.edge(x, y) / 1.0, 0.8)
        F.add(Shape(brim_f, *box))
        F.add(Shape(lambda x, y, z: self.bead(x, y, z), *box), k=0.4)

        def crown_f(x, y, z):
            top = self.H - 0.022 * (y - CY) ** 2 * (y < CY) - 0.012 * (y - CY) ** 2 * (y >= CY)
            return sdf.smax(self.crown(x, y, z), z - top, 4.0)
        F.add(Shape(crown_f, (-24, -24, 0), (24, 24, self.H + 1)), k=2.0)
        self.shape_top(F)
        return F

    def bead(self, x, y, z, r=1.55):
        """A cord bound round the brim's edge."""
        h, dh = self.lift(x, y)
        n = np.sqrt(1 + dh * dh)
        return np.sqrt(self.edge(x, y) ** 2 + ((z - h - 0.5 * TH * n) / n) ** 2) - r

    def shape_top(self, F):
        H = self.H
        if self.crease == "cattle":       # one deep crease and a dent on each side
            F.cut(sdf.chain([(0, CY - 13.5, H + 3.0), (0, CY - 3, H + 0.6), (0, CY + 14.5, H + 0.4)], [3.6, 3.9, 3.6]), k=2.6)
            F.cut([sdf.ellipsoid((s * 18.6, CY + 5.0, H - 6.5), (3.6, 9.5, 5.6), sdf.rot(0, s * 12, s * 14)) for s in (-1, 1)], k=3.0)
        elif self.crease == "peak":       # pinched to a ridge at the front
            F.cut([sdf.ellipsoid((s * 14.6, CY + 11.5, H - 5.0), (5.2, 9.0, 9.5), sdf.rot(0, s * 14, s * 38)) for s in (-1, 1)], k=3.2)
            F.cut(sdf.chain([(0, CY - 14, H + 3.2), (0, CY + 2, H + 2.4)], [3.6, 3.2]), k=2.6)
        elif self.crease == "scoop":      # a flat, dished top
            F.cut(sdf.ellipsoid((0, CY, H + 1.8), (13.0, 11.0, 4.2)), k=2.0)

    # -------------------------------------------------------- bands and patterns, inlaid in the shaped surface
    def inlay(self, F, mask, proud=0.5, z0=TH, z1=99.0, depth=INLAY):
        """The layer of the crown's surface from `depth` below it to `proud` above it, wherever mask(x, y, z)
        is negative. It follows the shaped surface, creases and all."""
        ax = [F.lo[i] + F.h * np.arange(F.n[i]) for i in range(3)]
        x, y, z = ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :]
        G = Field(F.lo, F.lo + F.h * (F.n - 1), F.h)
        wall = self.crown(x, y, z)                      # on the crown's wall: not out on the brim, nor the middle of the top
        inside = np.maximum(np.maximum(z0 - z, z - z1), np.maximum(wall - 2.5, -7.0 - wall))
        G.d = np.maximum(np.maximum(F.d - proud, -depth - F.d), np.maximum(mask(x, y, z), inside)).astype(np.float32)
        return G.mesh()


def poly_dist(px, py, pts):
    """Signed distance to a closed polygon, negative inside."""
    d = np.full(np.broadcast(px, py).shape, 1e9)
    inside = np.zeros(d.shape, bool)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = x1 - x0, y1 - y0
        t = np.clip(((px - x0) * ex + (py - y0) * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, np.hypot(px - x0 - t * ex, py - y0 - t * ey))
        cross = (y0 > py) != (y1 > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            inside ^= cross & (px < ex * (py - y0) / (ey if ey else 1e-12) + x0)
    return np.where(inside, -d, d)


def star_pts(r, inner=0.42, n=5, cx=0.0, cy=0.0):
    return [(cx + (r if i % 2 == 0 else inner * r) * np.sin(np.pi * i / n), cy + (r if i % 2 == 0 else inner * r) * np.cos(np.pi * i / n))
            for i in range(2 * n)]


def build(style, res, size=1.0, roll=0.6):
    """The hat as [(role, Manifold)], role "main" or "trim"."""
    everywhere = lambda x, y, z: np.full(np.broadcast(x, y, z).shape, -1.0)
    on_top = []                   # main colour laid over the trim
    if style == "stars":          # a creased crown, a big star on the front, small stars round the band
        h = Hat(res, 33.0, crease="cattle", roll=roll)
        F = h.field()
        r, n = 0.5 * (h.rx + h.ry), 11
        step = 2 * np.pi * r / n

        def big(x, y, z):
            _, s = polar(x, y, z, h.rx, h.ry)
            return np.where(np.abs(s) < 15, poly_dist(s, z - 19.0, star_pts(7.4)), 9.0)

        def small(x, y, z):
            _, s = polar(x, y, z, h.rx, h.ry)
            return poly_dist((s + 0.5 * step) % step - 0.5 * step, z - 6.2, star_pts(2.7))
        trims = [h.inlay(F, big, 0.8, 9.0), h.inlay(F, everywhere, 0.9, 0.0, 9.6)]
        on_top = [h.inlay(F, small, 1.5, 1.0, 9.6, INLAY + 0.3)]
    elif style == "flames":       # flames licking up from the band
        h = Hat(res, 33.5, taper=(5.4, 6.4), crease="scoop", pinch=0.25, roll=roll)
        F = h.field()

        def flame(x, y, z):
            t, _ = polar(x, y, z, h.rx, h.ry)
            out = np.full(np.broadcast(t, z).shape, 9.0)
            for i in range(9):
                d = (t - 2 * np.pi * i / 9 + np.pi) % (2 * np.pi) - np.pi
                k = np.clip((z - 6.0) / (20.0, 14.0, 17.0)[i % 3], 0, 1.3)
                bend = 3.2 * np.sin(k * 4.2) * k * (1 if i % 2 else -1) + 1.2 * k * k
                half = 7.8 * np.clip(1 - k, 0, None) ** 1.15
                out = np.minimum(out, (np.abs(d * 0.5 * (h.rx + h.ry) - bend) - half) * 0.8 + 9.0 * (k >= 1.0))
            return out
        trims = [h.inlay(F, flame, 0.7, 0.0)]
    elif style == "diamonds":     # tall diamonds over the whole crown, above a broad band
        h = Hat(res, 34.0, taper=(6.0, 6.6), crease="peak", pinch=0.45, roll=roll)
        F = h.field()
        n, z0, tall = 7, 9.4, 15.0

        def diamond(x, y, z):
            t, _ = polar(x, y, z, h.rx, h.ry)
            u, v = t * n / (2 * np.pi), (z - z0) / tall
            a, b = (u + v) % 1.0, (u - v) % 1.0
            q = np.where((a < 0.5) == (b < 0.5), 1.0, -1.0)
            return q * np.minimum(np.minimum(a % 0.5, 0.5 - a % 0.5), np.minimum(b % 0.5, 0.5 - b % 0.5)) * 9.0
        trims = [h.inlay(F, diamond, 0.4, z0, z0 + 1.5 * tall), h.inlay(F, everywhere, 1.2, 0.0, z0)]
    elif style == "bolts":        # a zigzag round the band and a big bolt on each side of the front
        h = Hat(res, 33.0, taper=(4.4, 5.0), crease="cattle", pinch=0.2, roll=roll)
        F = h.field()
        n = 12

        def zigzag(x, y, z):
            t, _ = polar(x, y, z, h.rx, h.ry)
            w = np.abs(((t * n / (2 * np.pi)) % 1.0) - 0.5) * 4 - 1
            return (np.abs(z - 6.8 - 1.9 * w) - 1.0) * 0.7
        bolt = [(1.9, 10.4), (-4.4, 0.4), (-0.6, 0.4), (-3.2, -9.8), (5.0, 2.4), (1.1, 2.4), (5.4, 10.4)]

        def sides(x, y, z):
            _, s = polar(x, y, z, h.rx, h.ry)
            out = np.full(np.broadcast(s, z).shape, 9.0)
            for c, m in ((0.5, 1), (-0.5, -1), (2.45, 1), (-2.45, -1)):
                out = np.minimum(out, poly_dist(m * (s - c * 0.5 * (h.rx + h.ry)), z - 20.4, bolt))
            return out
        trims = [h.inlay(F, sides, 0.8, 9.0), h.inlay(F, everywhere, 0.8, 0.0, 10.4)]
        on_top = [h.inlay(F, zigzag, 1.4, 1.0, 10.4, INLAY + 0.3)]

    # The brim's edge, cut straight down through the brim so the colours meet cleanly.
    rim = Field(F.lo, F.lo + F.h * (F.n - 1), F.h)
    rim.add(Shape(lambda x, y, z: -1.9 - h.edge(x, y) + 0 * z, tuple(F.lo), tuple(F.lo + F.h * (F.n - 1))))
    rim.d[[0, -1]] = rim.d[:, [0, -1]] = rim.d[:, :, [0, -1]] = 1.0
    trim = sum(trims[1:], trims[0])
    whole = F.mesh() + trim
    for m in on_top:
        whole, trim = whole + m, trim - m
    trim = trim + rim.mesh()
    whole, trim = whole.scale((size, size, size)), trim.scale((size, size, size))     # the pin's socket keeps its size
    whole = max((whole.trim_by_plane((0, 0, 1), 0) - hat_cut().translate((0, CY * size, 0))).decompose(), key=lambda q: q.volume())
    return [("trim", whole ^ trim), ("main", whole - trim)]
