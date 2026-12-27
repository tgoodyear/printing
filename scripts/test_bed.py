"""python -m unittest discover -s scripts

Runs bed.py on small synthetic frames (no camera, no printer): a speckled
"plate" and a smooth dark "heatbed" with a few white marks.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

BED = Path(__file__).with_name("bed.py")
W, H = 1920, 1080


def plate(level=120, speckle=12, seed=1):
    """Rough grey surface, like the textured plate: fine speckle over a flat level."""
    noise = ndimage.gaussian_filter(np.random.default_rng(seed).normal(size=(H, W)), 1.0)
    return np.clip(level + speckle * noise / noise.std(), 0, 255)


def heatbed(level=45, seed=2):
    """Smooth dark surface with a little camera noise, plus white lettering-like lines and a checker marker."""
    g = level + np.random.default_rng(seed).normal(0, 0.4, size=(H, W))
    g[900:904, 1200:1500] = 230
    g[800:840, 400:440] = 230
    g[800:820, 400:420] = 20
    return g


def frame(grey, box=None, tint=(1, 1, 1)):
    rgb = np.repeat(grey[..., None], 3, axis=2) * tint
    if box:  # a bright red print
        y0, y1, x0, x1 = box
        rgb[y0:y1, x0:x1] = (220, 30, 30)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def run(img, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in.png", Path(tmp) / "out.jpg"
        img.save(src)
        r = subprocess.run([sys.executable, str(BED), "--image", str(src), "--out", str(out),
                            "--mask", str(Path(tmp) / "none.png"), *extra],
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr, out.exists()


class MissingPlate(unittest.TestCase):
    def test_bare_heatbed_is_missing(self):
        code, text, saved = run(frame(heatbed()))
        self.assertEqual(code, 3)
        self.assertIn("the build plate is not on the printer", text)
        self.assertNotIn("bed looks clear", text)
        self.assertTrue(saved, "the frame is still saved")

    def test_bare_heatbed_with_the_photo_arguments(self):
        # watch.py's usual call only wants a photo: a tiny region and a huge --min-area.
        code, text, _ = run(frame(heatbed()), "--region", "0.0,0.97,0.02,1.0", "--min-area", "900000")
        self.assertEqual(code, 3)
        self.assertNotIn("bed looks clear", text)

    def test_missing_plate_beats_something_on_the_bed(self):
        code, text, _ = run(frame(heatbed(), box=(800, 1000, 900, 1100)))
        self.assertEqual(code, 3)
        self.assertNotIn("something on the bed", text)

    def test_clear_plate_is_clear(self):
        code, text, _ = run(frame(plate()))
        self.assertEqual((code, "bed looks clear" in text), (0, True))

    def test_plate_in_dim_light_is_clear(self):
        code, _, _ = run(frame(plate(level=60, speckle=6)))
        self.assertEqual(code, 0)

    def test_lowered_plate_out_of_focus_is_there(self):
        # After a tall print the plate shows little speckle, but keeps its warm grey.
        code, text, _ = run(frame(plate(level=95, speckle=1), tint=(1.03, 1.05, 0.83)))
        self.assertEqual((code, "bed looks clear" in text), (0, True))

    def test_bluish_heatbed_is_missing(self):
        code, _, _ = run(frame(heatbed(level=65), tint=(0.86, 1.09, 1.03)))
        self.assertEqual(code, 3)

    def test_print_on_plate_is_found(self):
        code, text, _ = run(frame(plate(), box=(500, 800, 900, 1300)))
        self.assertEqual(code, 1)
        self.assertIn("something on the bed", text)

    def test_dark_frame_cannot_be_judged(self):
        code, text, saved = run(frame(heatbed(level=5)))
        self.assertEqual(code, 2)
        self.assertIn("too dark", text)
        self.assertTrue(saved, "the frame is still saved")


if __name__ == "__main__":
    unittest.main()
