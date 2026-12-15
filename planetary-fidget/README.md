# Planetary gear fidget

A print-in-place planetary gear set: a sun gear, three planets and a ring gear, printed together in one go and already meshed. Spin the sun with a finger in its hole and the planets roll round between it and the ring. Nothing holds the planets on a carrier, so they can orbit as well as spin.

![The fidget as printed, from the side and from above](renders/fidget.png)

Two things keep the planets in, with no floor or cap:
- **Herringbone teeth:** the V-shaped teeth lock the gears to each other along the axis.
- **Lips:** the planets' ends are chamfered at 45°, and the ring has a matching lip at the top and bottom that reaches 2.5 mm inside the planets' tooth tips. To get past a lip, a planet would have to move 2.5 mm towards the sun, and the sun's teeth stop it well before that.

The first print had only the herringbone, at a 30° helix with a 5 mm ring wall, and its planets popped out of the ring. This version adds the lips, steepens the helix to 40° and thickens the ring wall to 7 mm.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/fidget.stl` | All five gears in place, as separate bodies with a 0.35 mm gap between them, 76 × 76 × 15 mm | As is, flat on the bed, no supports, no brim |

`python scripts/slice.py --project planetary-fidget` from the repo root writes `sliced/planetary-fidget-pla.gcode.3mf`: about 1 h 35 min and 31 g of PLA, with 3 walls and 15% infill. The brim is off, because a brim round the inner gears would join them to the ring.

After printing, the gears may be stuck at first. Hold the ring and turn the sun firmly, both ways, until they run free.

## How it is made

`build.py` draws involute teeth (module 1.5, 25° pressure angle) for a 15-tooth sun, 12-tooth planets and a 39-tooth ring, and takes half the gap off every tooth flank. The planets go at equal angles round the sun: (sun + ring) teeth divided by the number of planets has to be a whole number, and the build stops if it isn't.

For each planet, and then the ring, the build tries turns across one tooth's pitch, finds the range where it clears its neighbours, and sets it in the middle of that range, so both flanks have the same gap.

The herringbone is the flat profile extruded with a twist up to mid-height and back. Each gear twists by the angle it would turn through if the sun turned by the sun's twist, with the planets' carrier held still: 32° for the sun, −40° for the planets and −12° for the ring. The teeth therefore mesh the same way at every height, at a 40° helix angle.

The lips are 45° cones on the ring at the top and bottom, and the planets' ends are cut back by matching 45° cones. A planet's tooth tips never sweep further than its centre distance plus its tip radius from the ring's axis. The planet's ends are cut back by 2.5 mm at the faces, and each lip reaches in to one gap (measured square to the slope) outside that. As the planets orbit and spin, they stay clear of the lips.

## Checks

The build stops unless all of these hold:
- With the sun turned to 7 positions across one tooth, and the others turned to match, no two parts overlap at any of 9 heights.
- With every profile grown by just under half the gap, no planet touches the sun or the ring, so the gap holds all round.
- A slice of the sun and of the ring matches its flat profile turned by the expected twist, which confirms the twist goes the right way.
- The five bodies don't touch each other.

The narrowest tooth tips are about 0.6 mm across after the gap is taken off, wide enough for the 0.4 mm nozzle.

## Changing it

`render.py` draws `renders/fidget.png` from `out/fidget.stl` (`pip install -r requirements-render.txt` at the repo root first).

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: gap between parts. Raise it if the gears print fused; lower it if they rattle.
- `--module`, `--sun`, `--planet`, `--planets`: gear size and tooth counts.
- `--height`, `--helix`: thickness and herringbone angle.
- `--capture`: how far the lips reach inside the planets' tooth tips.
- `--rim`: the ring's wall outside its tooth roots.
- `--hole`: the finger hole through the sun.

`slice.json` lists `fidget` under `print_in_place` with its 5 bodies, so `scripts/check_parts.py` expects that many separate bodies in it, not one.
