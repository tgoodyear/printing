"""python -m unittest discover -s scripts

Runs air.py on small made-up G-code: boxes, gaps, a knife edge and supports.
"""
import unittest

from air import in_the_air


def layer(z, *walls, feature="Outer wall"):
    """One layer of straight walls, each (x0, y0, x1, y1), as Bambu Studio writes them."""
    out = [f"; Z_HEIGHT: {z:.2f}\n", f"; FEATURE: {feature}\n"]
    for x0, y0, x1, y1 in walls:
        out += [f"G1 X{x0} Y{y0} F9000\n", f"G1 X{x1} Y{y1} E1\n"]
    return out


def box(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def stack(*plates):
    return [line for i, walls in enumerate(plates) for line in layer(.2 + .2 * i, *walls)]


class Air(unittest.TestCase):
    def test_straight_walls(self):
        self.assertEqual(in_the_air(stack(*[box(50, 50, 90, 90)] * 5)), [])

    def test_leaning_out_one_line_a_layer(self):
        self.assertEqual(in_the_air(stack(*[box(50 - .2 * i, 50, 90, 90) for i in range(20)])), [])

    def test_wall_on_its_own(self):
        found = in_the_air(stack(box(50, 50, 90, 90), box(50, 50, 90, 90), [*box(50, 50, 90, 90), (120, 60, 120, 100)]))
        self.assertEqual(len(found), 1)
        z, away, where = found[0]
        self.assertAlmostEqual(z, .6)
        self.assertGreater(away, 25)
        self.assertEqual((where[1], where[3]), (60, 100))

    def test_wall_held_at_one_end_only(self):
        # what the tile tray did: the corner starts beside a wall and runs on over nothing
        floor = box(50, 50, 90, 90)
        self.assertEqual(len(in_the_air(stack(floor, [*floor, (90, 70, 130, 70)]))), 1)

    def test_short_bridge_is_fine_and_a_long_one_is_not(self):
        for gap, found in ((12, 0), (40, 1)):
            posts = [*box(50, 50, 60, 60), *box(60 + gap, 50, 70 + gap, 60)]
            self.assertEqual(len(in_the_air(stack(posts, posts, [*posts, (50, 60, 70 + gap, 60)]))), found, gap)

    def test_support_holds_a_wall_one_layer_above_it(self):
        floor, far = box(50, 50, 90, 90), (120, 60, 120, 100)
        lines = (layer(.2, *floor) + layer(.2, far, feature="Support")[1:] + layer(.4, *floor) + layer(.6, *floor, far))
        self.assertEqual(in_the_air(lines), [])
        self.assertEqual(len(in_the_air(layer(.2, *floor) + layer(.4, *floor) + layer(.6, *floor, far))), 1)

    def test_arcs_are_followed(self):
        # the same circle twice: drawn as chords it would still match, so lay it over its own square
        ring = ["G1 X90 Y70 F9000\n", "G3 X50 Y70 I-20 J0 E1\n", "G3 X90 Y70 I20 J0 E1\n"]
        lines = layer(.2) + ring + layer(.4) + ring
        self.assertEqual(in_the_air(lines), [])
        chord = layer(.2) + ring + layer(.4, (90, 70, 50, 70))
        self.assertEqual(len(in_the_air(chord)), 1)


if __name__ == "__main__":
    unittest.main()
