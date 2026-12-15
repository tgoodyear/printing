# Gyro rings

A print-in-place gyroscope fidget: an outer ring, three rings inside it and a core disc, printed flat in one go. Each ring turns on two cone pins in the ring around it, and the pivot axes alternate between front-to-back and side-to-side. Hold the outer ring and flick the others, or spin the core with a finger in its hole.

![The gyro as printed, from above, and with its rings turned on their pivots](renders/gyro.png)

It replaces [`planetary-fidget/`](../planetary-fidget/), which failed in both of two prints: the planets came out of the ring the first time and it broke the second. That design relied on thin gear teeth to hold everything together. Here every part is thick: each pin is a solid 45° cone, 6 mm across where it leaves its ring and sitting 2.5 mm deep in its socket.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/gyro.stl` | All five parts in place, as separate bodies with a 0.5 mm gap between them, 72 × 72 × 12 mm | As is, flat on the bed, no supports, no brim |

`python scripts/slice.py --project gyro-rings` from the repo root writes `sliced/gyro-rings-pla.gcode.3mf`: about 1 h 7 min and 36 g of PLA, with 3 walls and 15% infill. The brim is off, because a brim round the inner rings would join them to the outer one.

After printing, turn each ring firmly on its pins, both ways, until it runs free.

## How it is made

Each ring is a band cut from a hollow sphere, 4 mm thick, with all the spheres centred at mid-height. Turning a ring on its pivots keeps its surfaces on the same spheres, so it can go right over inside the ring around it without touching. The core is a solid slice of a sphere with an 8 mm hole.

The pins are on the outside of each ring, one on each end of that ring's pivot axis. Each socket is the same 45° cone, moved 0.7 mm (the gap × √2) further out along the axis, so it clears the pin by 0.5 mm all round. Without the pins, the rings would push out: the spheres narrow by only about 0.2 mm at the ring faces. The pins are what keeps them in. To get out, a ring's pins would have to leave their sockets, which means stretching the ring around it by 2.5 mm each side.

The pins lie flat, so their undersides and the sockets' roofs are 45° slopes, and the sphere bands lean less than 20° from vertical. Nothing needs support.

## Checks

The build stops unless all of these hold, for each ring against the ring around it:
- Turned on its pivots in 15° steps all the way round, it doesn't touch.
- Moved 0.2 mm in any of six directions from where it's printed, it doesn't touch, so the gap holds all round.
- Moved 1 mm along its pivot axis, across it, or up, it hits the ring around it, so it can't come out.
- The five bodies don't touch each other.

## Changing it

`render.py` draws `renders/gyro.png` from `out/gyro.stl` (`pip install -r requirements-render.txt` at the repo root first).

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: gap between parts. Raise it if the rings print fused; lower it if they rattle.
- `--outer`, `--wall`, `--rings`: size, ring thickness and how many rings.
- `--height`: thickness of the whole thing.
- `--pin`: pin radius. It has to leave wall round its socket, and the build stops if it doesn't.
- `--hole`: the finger hole through the core.

`slice.json` lists `gyro` under `print_in_place` with its 5 bodies, so `scripts/check_parts.py` expects that many separate bodies in it, not one.
