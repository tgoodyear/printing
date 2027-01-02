"""python -m unittest discover -s scripts

Runs air.py on small made-up G-code: boxes, gaps, a knife edge and supports.
"""
import unittest

from air import in_the_air


def layer(z, *walls, feature="Outer wall"):
    """One layer of straight walls, each (x0, y0, x1, y1), as Bambu Studio writes them."""
    out = [f"; Z_HEIGHT: {z:.2f}\n", "; LAYER_HEIGHT: 0.2\n", f"; FEATURE: {feature}\n"]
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
        self.assertEqual(away, float("inf"))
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

    def test_gap_in_height(self):
        # the same walls again, but 0.8 mm above the last ones
        floor = box(50, 50, 90, 90)
        self.assertEqual(len(in_the_air(layer(.2, *floor) + layer(1.2, *floor))), 1)
        self.assertEqual(len(in_the_air(layer(1.2, *floor))), 1)

    def test_bridge_line_height_is_not_the_layers(self):
        floor = box(50, 50, 90, 90)
        lines = layer(.2, *floor) + layer(.4, *floor) + ["; LAYER_HEIGHT: 0.4\n"] + layer(.6, *floor)
        self.assertEqual(in_the_air(lines), [])

    def test_support_layers_between_the_parts(self):
        # Supports with layer heights of their own: the part's layer at .6 opens with the .1 from the support layer at .5
        floor, post = box(50, 50, 90, 90), box(120, 60, 130, 70)
        between = ["; Z_HEIGHT: 0.5\n", "; LAYER_HEIGHT: 0.1\n", "; FEATURE: Support\n", "; LAYER_HEIGHT: 0.3\n"] + layer(.5, *post)[3:]
        above = layer(.6, *floor)
        above[1:3] = ["; LAYER_HEIGHT: 0.1\n", "; FEATURE: Outer wall\n", "; LAYER_HEIGHT: 0.2\n"]
        start = layer(.2, *floor) + layer(.4, *floor) + between
        self.assertEqual(in_the_air(start + above), [])
        self.assertEqual(len(in_the_air(start + above + layer(.8, *floor, (160, 60, 160, 100)))), 1)

    def test_thin_support_layers_between_thick_ones(self):
        # The part in .6 layers, the supports in .1 ones: at 1.2 it still has to remember the part at .6
        floor, post = box(50, 50, 90, 90), box(120, 60, 130, 70)
        def thick(z, *walls):
            lines = layer(z, *walls)
            return lines[:1] + [f"; LAYER_HEIGHT: {.6 if z < 1 else .1}\n", lines[2], "; LAYER_HEIGHT: 0.6\n"] + lines[3:]
        between = [line.replace("HEIGHT: 0.2", "HEIGHT: 0.1") for z in (.7, .8, .9, 1, 1.1) for line in layer(z, *post, feature="Support")]
        self.assertEqual(in_the_air(thick(.6, *floor) + between + thick(1.2, *floor)), [])
        self.assertEqual([found[0] for found in in_the_air(thick(.6, *post) + between + thick(1.2, *floor))], [1.2])

    def test_refuses_what_it_cannot_read(self):
        with self.assertRaises(ValueError):
            in_the_air(["G1 X10 Y10 E1\n"])
        with self.assertRaises(ValueError):
            in_the_air(["M82\n", *layer(.2, *box(50, 50, 90, 90))])

    def test_loose_wall_close_to_another_one(self):
        # 4 mm from a wall that stands, but not joined to it
        post = (90, 50, 90, 90)
        found = in_the_air(stack([post], [post], [post, (94, 60, 94, 80)]))
        self.assertEqual([away for _, away, _ in found], [float("inf")])

    def test_speck_beside_the_part_is_fine_and_a_far_one_is_not(self):
        floor = box(50, 50, 90, 90)
        for x, size, found in ((93, 2, 0), (93, 6, 1), (130, 2, 1)):
            speck = box(x, 60, x + size, 60 + size)
            self.assertEqual(len(in_the_air(stack(floor, [*floor, *speck]))), found, (x, size))

    def test_distance_is_to_what_it_is_joined_to(self):
        # the far end passes 3 mm from a post, but hangs from the floor 40 mm back
        floor, post = box(50, 50, 90, 90), (130, 73, 130, 90)
        found = in_the_air(stack([*floor, post], [*floor, post, (90, 70, 130, 70)]))
        self.assertEqual(len(found), 1)
        self.assertGreater(found[0][1], 35)

    def test_full_circles(self):
        floor = box(50, 50, 90, 90)
        for circle in ("G3 X150 Y70 I-10 J0 E1\n", "G2 I-10 J0 E1\n"):
            ring = ["G1 X150 Y70 F9000\n", circle]
            found = in_the_air(layer(.2, *floor) + layer(.4, *floor) + ring)
            self.assertEqual(len(found), 1, circle)
            self.assertEqual(found[0][2], (130, 60, 150, 80), circle)
            self.assertEqual(in_the_air(layer(.2, *floor) + ring + layer(.4, *floor) + ring), [], circle)

    def test_arcs_are_followed(self):
        # the same circle twice: drawn as chords it would still match, so lay it over its own square
        ring = ["G1 X90 Y70 F9000\n", "G3 X50 Y70 I-20 J0 E1\n", "G3 X90 Y70 I20 J0 E1\n"]
        lines = layer(.2) + ring + layer(.4) + ring
        self.assertEqual(in_the_air(lines), [])
        chord = layer(.2) + ring + layer(.4, (90, 70, 50, 70))
        self.assertEqual(len(in_the_air(chord)), 1)


if __name__ == "__main__":
    unittest.main()
