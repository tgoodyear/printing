# Tread

A print-in-place tread fidget: a loop of 22 links runs round two spoked wheels on a frame, like a tank track. Stand it on edge and roll it along the desk or your palm, or hold the frame and push the tread round with your thumb. It all prints in one go, flat, with no supports; the bar over the wheels prints as a bridge.

![The tread as printed, one end close up, and standing on its tread](renders/tread.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/tread.stl` | The frame, two wheels and 22 links in place, as 25 separate bodies with a 0.4 mm gap between them, 128 × 76 × 12.4 mm | As is, flat on the bed, no supports, no brim |

`python scripts/slice.py --project tread` from the repo root writes `sliced/tread-pla.gcode.3mf`: about 2 h 47 min and 55 g of PLA, with 3 walls and 15% infill. The brim is off, because a brim would join the links to each other.

After printing, bend each joint and turn each wheel by hand until it moves freely, then run the tread round a few times.

## How it works

Each link has a socket ring at one end and a bead on a neck at the other, and the bead sits in the next link's ring. The bead is a cylinder with 45° ends, and the ring's lips close over those ends, so the links hold each other up and down as well as along the loop. Everything else is straight up and down, so nothing overhangs more than 45°.

The ring's mouth is cut to fit the neck's sweep over the bend range, −3° to 30°, and no further. The tread bends inward round the wheels, 25.7° at each joint, but it can't bend outward. That makes a straight run stiff when it's pushed in, so the bottom run carries the frame when you roll it on the desk.

The wheels have a 45° V rim, 4 mm deep, set back from the feet far enough that a foot tilted round a wheel still clears it by 0.4 mm. Each link's foot has a matching V groove that runs on the rims, so the tread can't slide off the wheels. Each wheel turns on an axle that comes down from a bar over the top of both wheels; the bar sits on the frame between them. The axle is a pin with two 45° cones, and the hole through the wheel's hub has the same shape grown by the gap, so the cones hold the wheel up and down as well as sideways. The frame also has a V groove at each end that runs on a wheel's rim. The bar bridges about 19 mm over each wheel, 0.8 mm above it, so a little sag in the bridge doesn't reach the wheel.

The first print had no axles: the frame's V grooves were all that held the wheels, and they wrap less than half way round a wheel. The wheels fell out as soon as it was picked up.

Each joint can stretch by its 0.4 mm gap, so the 22 joints give the loop up to about 9 mm of slack and it rattles a little.

## Checks

The build stops unless all of these hold:
- Two links bend from −3° to 29.7° without touching, and hit each other 6° past either end of that range.
- A link moved 1 mm from its neighbour (pulled apart, sideways either way, or up or down) hits it, so the joint can't come apart.
- Each wheel turns in the frame without touching it. On its axle alone, without the frame's grooves, moving it 1 mm any way or tipping it 8° runs into the axle, so it can't come off.
- A link on a wheel can't slide off it up or down.
- No two parts are closer than 90% of the 0.4 mm gap as printed, measured as the true shortest distance, so none fuse.

## Changing it

`render.py` draws `renders/tread.png` from `out/tread.stl` (`pip install -r requirements-render.txt` at the repo root first).

```bash
python build.py --out-dir out
python build.py --help   # sizes: height, pitch, links round each wheel and along each straight, gap, bead, neck, rim, axle, cone, bar, bar gap
```
