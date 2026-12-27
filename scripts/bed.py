"""Look at the printer's bed through its camera and say whether anything is on it.

    python scripts/bed.py --keyvault VAULT/SECRET --learn   # once, with the bed empty and wiped
    python scripts/bed.py --keyvault VAULT/SECRET --out bed.jpg
    python scripts/bed.py --image bed.jpg                    # check a saved frame again

Steps: turn the chamber light on if it is off; take one frame from the
camera's RTSPS live view (port 322; the printer's LAN live view must be on);
put the light back; look for prints on the plate. It saves the frame with a
red box round anything it finds, and exits 0 if the bed looks clear, 1 if
something is on it, 2 if it could not tell, 3 if the build plate is not on
the printer.

It never moves the bed. The check is meant for when a job has ended: the end
G-code has lowered the bed by then, so the whole plate is in view. While a job
runs the bed sits up near the camera and the check can miss things, so it
says so.

Missing plate: this is checked first, whatever --region and --min-area say.
The removable plate is rough, speckled PEI, a slightly warm grey; the heatbed
under it is smooth, dark and slightly blue, with printed lettering and checker
markers. The plate counts as there if the frame shows either sign:

- Texture. Over a fixed patch of the lower middle of the frame (x 0.35-0.75,
  y 0.72-1.0) it measures the fine speckle in blocks of 16 px: the standard
  deviation of the picture minus a 1.5 px blur. A block with a deviation over
  2.5 counts as textured, and a quarter of the blocks must be. Plate frames had
  58-99%, the bare heatbed 6%.
- Colour. After a tall print the bed is lowered so far that the plate is out of
  focus and part of the patch is the chamber's back wall: a clear plate then had
  only 22% textured blocks. So it also takes the median colour nearer the front
  (x 0.35-0.72, y 0.88-1.0) and compares red with blue, (R-B)/(R+G+B). That
  plate had +0.069 and the bare heatbed -0.057; over +0.03 counts as the plate.

With neither, it says "the build plate is not on the printer", saves the frame
and exits 3, and does not look for prints. The patches and limits are choices.
Limits: they were set from one bare-heatbed frame and one frame of a plate that
low, so the margin in other lighting is unknown. A print covering most of the
patch can read as a missing plate (a false alarm, the safe side). A smooth
plate in place of the textured one, or a sheet or a warm-coloured print over
the bare heatbed, can pass as a plate. A frame whose patch is too dark exits 2.

How it decides whether something is on the plate: the textured PEI plate is dark grey with little colour, so the
check marks pixels that are clearly coloured (saturation over 0.4) or near
white, inside --region. It erases marks thinner than about 8 px, which drops
the plate's printed outlines and its speckle, then counts what is left in
patches of at least --min-area pixels. A patch with little colour whose
surroundings are also bright counts as glare, not a print: light off the plate
fades out over the textured surface, while a print ends sharply against the
dark plate. So a white print sitting inside a patch of glare can be missed.
Black, dark grey and plate-coloured prints don't stand out from the plate and
can be missed too: look at the saved frame for those.

Some bright things are part of the chamber, such as the sticker on the back
wall and glare on the door frame, and stay at the same place in the frame.
--learn takes a frame of the empty bed and saves whatever it marks there as a
mask (--mask) that later checks ignore. Take it with the bed empty and wiped:
anything on the bed then is ignored at that spot from then on. Learn again if
the camera view changes.

Needs ffmpeg, plus pillow and scipy (requirements.txt).
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

p = argparse.ArgumentParser()
p.add_argument("--out", default="bed.jpg", help="where to save the frame, with anything found boxed in red")
p.add_argument("--image", help="check this saved frame instead of taking one")
p.add_argument("--min-area", type=int, default=800, help="smallest patch that counts, in pixels of a 1920 x 1080 frame")
p.add_argument("--mask", default=str(Path.home() / ".config/printing/bed-mask.png"),
               help="places in the frame to ignore, learned with --learn")
p.add_argument("--learn", action="store_true", help="the bed is empty: save what this frame marks as the mask")
p.add_argument("--glare", type=float, default=0.70,
               help="a patch with little colour is glare when the plate round it is at least this bright (0-1)")
p.add_argument("--settle", type=float, default=3.0, help="seconds to wait after turning the chamber light on")
# The plate's part of the frame, as fractions of its width and height. The
# right edge stops short of the door glass, which shows the room outside.
p.add_argument("--region", default="0.08,0.45,0.82,1.0", help="x0,y0,x1,y1 of the area checked, as fractions of the frame")
a, rest = p.parse_known_args()
if a.image and rest:
    p.error("--image checks a saved frame, so it takes no printer arguments: " + " ".join(rest))

def give_up(msg):
    """Exit 2, "could not tell", so a failure never reads as something on the bed."""
    print(msg, file=sys.stderr)
    sys.exit(2)


def grab_frame():
    """Take one frame from the printer's camera; any failure exits 2."""
    from bambu import Printer, access_code, add_printer_args, check_printer_args

    q = argparse.ArgumentParser(parents=[p], conflict_handler="resolve")
    add_printer_args(q)
    a = q.parse_args()
    check_printer_args(q, a)
    code = access_code(a.keyvault)
    pr = Printer(a.printer, code, a.serial)
    state = pr.refresh()
    job = state.get("gcode_state", "?")
    if job in ("RUNNING", "PREPARE", "PAUSE", "SLICING"):
        print(f"note: the printer is {job}, so the bed is raised and the check may miss things",
              file=sys.stderr)
    lights = {l["node"]: l["mode"] for l in state.get("lights_report", [])}
    turned_on = [n for n, mode in lights.items() if "chamber" in n and mode == "off"]

    def light(node, mode):
        pr.publish({"system": {"sequence_id": "0", "command": "ledctrl", "led_node": node, "led_mode": mode,
                               "led_on_time": 500, "led_off_time": 500, "loop_times": 0, "interval_time": 0}})

    try:
        for n in turned_on:
            light(n, "on")
        if turned_on:
            time.sleep(a.settle)
        with tempfile.TemporaryDirectory() as tmp:
            grab = Path(tmp) / "frame.jpg"
            url = f"rtsps://bblp:{code}@{a.printer}:322/streaming/live/1"
            why = "no frame from the camera on port 322 (is LAN live view on, and the port reachable?)"
            try:
                r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-rtsp_transport", "tcp",
                                    "-i", url, "-frames:v", "1", "-y", str(grab)],
                                   capture_output=True, text=True, timeout=60)
            except subprocess.TimeoutExpired:
                give_up(why + ": timed out after 60 s")
            except OSError as e:
                give_up(f"could not run ffmpeg: {e.strerror}")
            if r.returncode or not grab.exists():
                give_up(why + ": " + r.stderr.replace(code, "<access code>").strip())
            return Image.open(grab).convert("RGB")
    finally:
        for n in turned_on:
            light(n, "off")
        pr.close()


if a.image:
    try:
        frame = Image.open(a.image).convert("RGB")
    except OSError as e:
        give_up(f"could not read {a.image}: {e}")
else:
    try:
        frame = grab_frame()
    except SystemExit as e:
        # bambu.py's helpers exit with a message (status 1) when the access
        # code, the MQTT connection or the printer's report is missing.
        if isinstance(e.code, str):
            give_up(e.code)
        raise
    except OSError as e:  # the printer refused or did not answer
        give_up(f"could not reach the printer: {e}")

# The bare heatbed is smooth and bluish; the removable plate is speckled and warmer. See "Missing plate".
PLATE_PATCH = (0.35, 0.72, 0.75, 1.0)  # x0,y0,x1,y1 as fractions of the frame
BLOCK = 16          # px
SPECKLE = 2.5       # a block with a fine-detail deviation over this is textured
MIN_TEXTURED = 0.25  # this share of textured blocks shows the plate
COLOUR_PATCH = (0.35, 0.88, 0.72, 1.0)  # bed at every bed height seen
MIN_WARMTH = 0.03   # (R-B)/(R+G+B) over this also shows the plate


def textured_fraction(frame):
    """Fraction of blocks in the plate patch that show the plate's fine speckle, and the patch's mean brightness (0-1)."""
    grey = np.asarray(frame.convert("L")).astype(float)
    fine = grey - ndimage.gaussian_filter(grey, 1.5)
    gh, gw = grey.shape
    ys = slice(int(PLATE_PATCH[1] * gh), int(PLATE_PATCH[3] * gh))
    xs = slice(int(PLATE_PATCH[0] * gw), int(PLATE_PATCH[2] * gw))
    fine = fine[ys, xs]
    bh, bw = fine.shape[0] // BLOCK, fine.shape[1] // BLOCK
    blocks = fine[:bh * BLOCK, :bw * BLOCK].reshape(bh, BLOCK, bw, BLOCK).std(axis=(1, 3))
    return float((blocks > SPECKLE).mean()), float(grey[ys, xs].mean() / 255)


def warmth(frame):
    """How much redder than blue the bed is near the front: (R-B)/(R+G+B) of the median colour."""
    rgb = np.asarray(frame.convert("RGB")).astype(float)
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = COLOUR_PATCH
    red, green, blue = np.median(rgb[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].reshape(-1, 3), axis=0)
    return float((red - blue) / max(red + green + blue, 1))


# Scale to a 1920-wide frame so --min-area means the same at any stream size.
scale = 1920 / frame.width
if scale != 1:
    frame = frame.resize((1920, round(frame.height * scale)))
textured, patch_light = textured_fraction(frame)
if patch_light < 0.12 or (textured < MIN_TEXTURED and warmth(frame) < MIN_WARMTH):
    # Save the frame first: watch.py --photo relies on it, whatever the verdict.
    try:
        frame.save(a.out)
    except (OSError, ValueError) as e:
        give_up(f"could not save the frame to {a.out}: {e}")
    if patch_light < 0.12:
        give_up(f"the frame is too dark to judge (chamber light off?); frame saved to {a.out}")
    print(f"the build plate is not on the printer (only {textured:.0%} of the bed patch shows the plate's texture, "
          "and the bed isn't the plate's colour); "
          f"frame saved to {a.out}", file=sys.stderr)
    sys.exit(3)
hsv = np.asarray(frame.convert("HSV")).astype(float) / 255
h, w = hsv.shape[:2]
try:
    x0, y0, x1, y1 = [float(v) for v in a.region.split(",")]
except ValueError:
    give_up("--region takes four numbers: x0,y0,x1,y1")
if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
    give_up("--region needs 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
X0, Y0, X1, Y1 = int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)
if X1 <= X0 or Y1 <= Y0:
    give_up("--region covers no pixels of the frame")
sat, val = hsv[..., 1], hsv[..., 2]
if val[Y0:Y1, X0:X1].mean() < 0.12:
    print("the frame is too dark to judge (chamber light off?)", file=sys.stderr)
    sys.exit(2)

marked = np.zeros((h, w), bool)
roi = (slice(Y0, Y1), slice(X0, X1))
colour = (sat > 0.40) & (val > 0.25)
marked[roi] = colour[roi] | (val[roi] > 0.80)
marked = ndimage.binary_opening(marked, structure=np.ones((9, 9), bool))
mask_path = Path(a.mask)
if a.learn:
    ignore = ndimage.binary_dilation(marked, structure=np.ones((31, 31), bool))
    try:
        mask_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray((ignore * 255).astype(np.uint8)).save(mask_path)
        frame.save(a.out)
    except (OSError, ValueError) as e:
        give_up(f"could not save the mask or frame: {e}")
    print(f"learned {int(ignore.sum())} px to ignore; saved {mask_path}")
    sys.exit(0)
if mask_path.exists():
    try:
        ignore = np.asarray(Image.open(mask_path).convert("L").resize((w, h))) > 127
    except OSError as e:
        give_up(f"could not read the mask {mask_path}: {e}")
    marked &= ~ignore
else:
    print(f"note: no mask at {mask_path}; run with --learn once with the bed empty", file=sys.stderr)
# Where the glare test may look: the plate only, so bright chamber parts
# outside --region or in the mask don't make a print next to them read as glare.
plate = np.zeros((h, w), bool)
plate[roi] = True
if mask_path.exists():
    plate &= ~ignore
labels, n = ndimage.label(marked)
found, glare = [], 0
for i, box in enumerate(ndimage.find_objects(labels), start=1):
    area = int((labels[box] == i).sum())
    if area < a.min_area:
        continue
    patch = labels == i
    if colour[patch].mean() < 0.5:
        ring = (ndimage.binary_dilation(patch, structure=np.ones((25, 25), bool))
                & ~ndimage.binary_dilation(patch, structure=np.ones((9, 9), bool))
                & plate & (labels == 0))
        if ring.any() and np.median(val[ring]) >= a.glare:
            glare += 1
            continue
    found.append((box, area))

draw = ImageDraw.Draw(frame)
draw.rectangle([X0, Y0, X1 - 1, Y1 - 1], outline=(80, 160, 255), width=2)
for (ys, xs), area in found:
    draw.rectangle([xs.start - 6, ys.start - 6, xs.stop + 6, ys.stop + 6], outline=(255, 40, 40), width=5)
out = Path(a.out)
try:
    frame.save(out)
except (OSError, ValueError) as e:  # ValueError: an extension PIL doesn't know
    give_up(f"could not save the frame to {out}: {e}")

if found:
    total = sum(area for _, area in found)
    print(f"something on the bed: {len(found)} patch(es), {total} px; see {out}")
    sys.exit(1)
note = f" (ignored {glare} patch(es) of glare)" if glare else ""
print(f"bed looks clear{note}; frame saved to {out}")
