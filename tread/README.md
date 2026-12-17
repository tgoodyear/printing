# Tread

A print-in-place tread fidget: a loop of 28 links runs round a solid core, like a tank track with no wheels. Stand it on edge and roll it along the desk or your palm, or hold the core and push the tread round with your thumb. It all prints in one go, flat, with no supports.

## Status: shelved

Three prints failed, all the same way: the tread came off. Version 4, described below, was never printed. Its 3D model shows the tread peeling off the core when it is set 0.5 mm short of tight. At 0.25 mm short the search found no way off, but that result is suspect: at 1.0 mm short the same search stalled after 4 links, which a looser loop should never do.

The root cause is slack. Every joint has a printed gap, and across 28 joints that adds up to about 15 mm. A tread that only sits on a ridge stays on while all of that slack is pulled out, and no hand-set tensioner gets it to within a quarter of a millimetre. Wheels, a ratchet and a cam were all ways of pulling the slack out. A next attempt should trap the feet instead: each foot running in a slot round the core with 45° lips over it, the way each bead is trapped in its ring, so a slack tread can rattle but not lift out. That idea hasn't been modelled.

What's worth keeping:
- `hold.py`, a 3D model of a loop of links on a ridge that searches for a way off. It reproduces version 3's failure. Its "holds" verdicts are only as good as the search: run it at several spreads, and trust a hold only if looser spreads peel off steadily more links.
- The ratchet checks in `build.py`: teeth printed already seated in their notches, flat tips at least 0.8 mm wide, and a bite check after shrinking the teeth the way the printer does.
- The overhang check in `build.py`, which fails any downward face flatter than 45°.

![The tread as printed, the core from above, a cut along the core's middle, and standing on its tread](renders/tread.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/tread.stl` | The core (two halves, a slide and a cam with its knob) and 28 links in place, as 32 separate bodies with a 0.4 mm gap between them, 167 × 76 × 20.6 mm | As is, flat on the bed, no supports, no brim |

`python scripts/slice.py --project tread` from the repo root writes `sliced/tread-pla.gcode.3mf`: about 3 h 40 min and 74 g of PLA, with 3 walls and 15% infill. The brim is off, because a brim would join the links to each other.

## Setting it up

1. Bend each joint by hand until it moves freely, and turn the knob back and forth a little.
2. Hold one half of the core in each hand and pull them apart. The ratchet clicks every 4 mm and holds. Stop at the last click before the tread goes tight.
3. Turn the knob anticlockwise (seen from above) until the tread is tight. The cam pushes the halves up to 5 mm further apart, smoothly, and stays wherever you stop.

Set it tight. The 3D model shows the tread can work its way off the core when it is even 1 mm short of tight.

If you turn the knob past the end of the cam, the slide drops back to the start of the spiral. Turn it round again.

## How it works

Each link has a socket ring at one end and a bead on a neck at the other, and the bead sits in the next link's ring. The bead is a cylinder with 45° ends, and the ring's lips close over those ends, so the links hold each other up and down as well as along the loop. The ring's mouth is cut to fit the neck's sweep over the bend range, −3° to 30°, so the tread bends inward round the core's ends, 25.7° at each joint, but can't bend outward.

The core is a flat stadium with a 45° V ridge, 4 mm deep, all the way round its edge. Each link's foot has a matching V groove that runs on the ridge. There are no wheels: the tread slides round the core, like the Finger Treads design on MakerWorld.

Each joint can stretch by its gap, so the loop as printed is slack, and a slack loop peels off the ridge one link at a time. The core is in two halves with a slide between them, and pulling the halves apart takes the slack up:

- The slide is a bar with 45° top and bottom faces. It runs through a channel in the left half and a mouth in the right half, so it can only move lengthways.
- The slide's front end is a head in a pocket in the right half. Two springy arms on the head have teeth that sit between saw teeth on the pocket's walls. Pulled apart, the arms flex and click over the teeth; pushed together, the teeth's square faces catch. Each tooth has a flat tip 0.8 mm wide and is printed already sitting in its notch, because a sharp tip loses about 0.6 mm to the nozzle's rounding. The ratchet travels 15 mm.
- The slide's back end is a narrow nose resting on a cam in the left half. The cam is a spiral that grows from 4.5 to 9.5 mm in radius over 330°, so turning it pushes the slide out by up to 4.9 mm. The spiral slopes at most 10.9°, shallow enough that the tread's pull can't turn it back.
- The cam turns on a hub that rises through a hole in a roof over the cam and ends in a knob. The roof's underside is a 45° bowl, and the cam's top follows it a gap below, so the cam can't lift out. The knob flares out at 45° above a countersink round the hole, so the cam can't drop out of the bottom. The left half stands 4 mm above the tread round the cam to make room for the bowl.

Every face that points down is 45° or steeper, so nothing hangs in the air.

### Earlier prints

- The first had wheels held only by the frame's V grooves, and they fell out as soon as it was picked up.
- The second added axles, but the frame was one piece and the tread hung loose off the wheels.
- The third split the frame into two halves on a 1.6 mm-click ratchet. A wheel still came off with the frame fully pulled out, because the V rims cammed the tread outward and the axles let the wheels tip. And the ratchet's arm teeth had been cut down to slivers that printed as nubs about 1 mm clear of the wall, so nothing caught.
- A fourth design, the solid core with a 4 mm-click ratchet alone, never printed: the 3D model showed the tread peeling off a click short of tight. That is why the cam is there.

## Checks

`build.py` stops unless all of these hold:

- Two links bend from −3° to 29.7° without touching, and hit each other 6° past either end of that range.
- A link moved 1 mm from its neighbour (pulled apart, sideways either way, or up or down) hits it, so the joint can't come apart.
- The slide moves the ratchet's full 15 mm in the right half and no further, and can't move 1 mm sideways or up or down in either half.
- At every click both arms' teeth sit clear in a notch and catch when pushed back. Shrunk the way the printer shrinks them (every face 0.1 mm in, sharp corners rounded off), the teeth still overlap by 1.5 mm, or 1.1 mm with the head pushed sideways as far as its play allows.
- Turned in 15° steps over its whole range, the cam clears the left half and the slide, the slide moves out steadily, and pushing the slide back runs it into the cam.
- The cam can't move 1 mm any way.
- A link on an end of the core can't slide off it up or down.
- No two parts are closer than 90% of the gap as printed (the ratchet's teeth have their own 0.3 mm gap), measured as the true shortest distance, so none fuse.
- No part has more than 1.5 mm² of downward face flatter than 45°.

`python scripts/escape.py --project tread` checks that no part can be wiggled out: each of the 32 bodies is held by a single neighbour with 1 mm of flex allowed.

`hold.py` checks that the tread, set tight, stays on the core. It is a 3D model of the loop: every link is free in all six directions, each joint keeps its bead inside the next ring's real 45° lips and bends only over its range, and each foot's groove stays clear of the ridge. Every part is taken 0.2 mm undersize on every face, so every gap is 0.4 mm wider than drawn. The search peels the links round an end off one at a time, pushing each groove off the ridge a step at a time while the ones already off stay off (SciPy's SLSQP with exact gradients from JAX). With the current build:

1. As printed, all 10 links round the right end peel off, so the search does find an escape when there is one.
2. The loop goes tight with the halves 15.0 mm apart.
3. 1.5 mm short of tight, all 10 still peel off. The search still finds escapes this close to tight.
4. 0.25 mm short of tight, nothing past the straights peels off either end, and every link round the ends stays at least 1.29 mm onto the ridge. The check needs 0.5 mm.

A result of "holds" means the search found no way off. It does not prove there is none. Run with `--short 0.5 --control 1.0`, the same build fails: 0.5 mm short, all 10 links peel off both ends, while 1.0 mm short the search stops after 4. The search stalls sometimes, so the 0.25 mm hold can't be trusted.

## Changing it

`render.py` draws `renders/tread.png` from `out/tread.stl` (`pip install -r requirements-render.txt` at the repo root first). `hold.py` needs `requirements-test.txt` and takes about 20 minutes with `--jobs 4`.

```bash
python build.py --out-dir out
python build.py --help   # sizes: height, pitch, links round each end and along each straight, gap, bead, neck, ridge depth, finger holes, ratchet travel, click, tooth and arm, cam rise and radius, boss and knob
python hold.py --jobs 4  # the same options as build.py, plus --delta, --short, --control and --keep
```
