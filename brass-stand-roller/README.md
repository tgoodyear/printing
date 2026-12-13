# Brass stand toilet paper roller

A spring-loaded roller for a vintage brass toilet paper stand, about 60 cm tall. The stand's top loop ends in two hollow brass arms whose open tips face each other across the front opening, about 118 mm apart. A tapered pin on each end of the roller goes into an arm's hole, and a spring inside keeps both pins pushed in. It works like the roller in a wall-mounted holder.

The first version had cups that slipped over the arm tips. They held only 4.5 mm of each arm and the roller fell off. This version goes into the holes instead.

The design was measured from a Scaniverse scan of the stand, `scan/2026-12-12-brass-stand.fbx`. The scan is a binary FBX in metres, Y up.

![The roller fitted between the scanned arm tips](renders/fit-check.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/body.stl` | Tube with the fixed pin and a lip that keeps the plunger in, 26 × 101 mm | Lip end down, pin up, with a brim; PLA or PETG, 4 walls |
| `out/plunger.stl` | Sliding pin with a split tail that snaps past the lip, 16.7 × 48 mm | Tail down, pin up; PETG, 100% infill |
| `out/spring.stl` | Flat zigzag spring, 82 × 13 × 6 mm | Flat on the bed; PETG, 3 walls, no infill; make sure the slicer keeps thin walls |

No part needs supports. The STLs are already the right way up.

Sliced files: run `python scripts/slice.py --project brass-stand-roller` from the repo root. It puts all three parts on one plate and writes `sliced/brass-stand-roller-pla.gcode.3mf` (about 1 h 40 min, 40 g) and `brass-stand-roller-petg.gcode.3mf` (about 1 h 51 min). Shared settings: 4 walls, 100% zig-zag infill for the plunger's snap fingers, thin-wall detection for the spring, and a 5 mm outer brim for the tall body.

## Assembly and fitting
1. Drop the spring into the body, either end first.
2. Push the plunger in, tail first, until it snaps past the lip (about 15 N). It does not come back out.
3. Put the body's pin in one arm's hole, squeeze the roller shorter, line the plunger's pin up with the other hole and let go.

Sizes:
- The roller is 124 mm between end faces at rest and 100 mm fully squeezed. Each pin reaches 7 mm past its end face.
- With both pins fully in, it fits tip-to-tip gaps of about 115–123 mm. Up to about 128 mm it still holds with at least 3 mm of each pin in.
- The pins taper from 8.4 mm at the end face to 5 mm at the tip, so they seat in any hole in that range. In a bigger hole the pin goes all the way in and the 16 mm end face rests on the tube's end.
- The spring holds about 3–4 N once fitted.
- Rolls up to about 13 cm across clear the stand's post.

If the printed spring bows or tires, use a steel compression spring instead:
- outside diameter 13 mm, no more than 13.6 so it passes the lip
- wire 1.0–1.2 mm
- free length about 82 mm
- about 10 active coils

## Changing the fit

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: distance between the arm-tip faces.
- `--pin-len`: how far each pin reaches into its hole.
- `--pin-base` and `--pin-tip`: the pin's diameter at the end face and at its tip.
- `--travel`: plunger stroke.
- `--preload`: how far the roller is squeezed once fitted.
- `--fit`: play between the sliding parts.

The build fails if a part is not watertight or not in one piece.

## Measurements

From the scan (13 Dec 2026):
- **Gap between the tip faces:** 117.8 mm, centre to centre of the tube ends. The first version's checks measured 117.8 ± 4 mm on the raw scan and 118.8–119.9 mm on a cleaned model of it.
- **Holes:** the scan's mesh is too coarse to show them, about 1.7 mm between points. The photo texture on the left tip shows an open tube end with a hole about 8.5–9 mm across in a tube about 13 mm wide (`renders/tip-holes.png`, looking down each arm, 0.5 mm grid). The right tip's texture is too patchy to measure, so it is assumed to match.
- **Hole depth:** not visible in the scan. The arms look hollow, so 7 mm pins should have room.

Checked on the parts:
- No interference between plunger and body at rest, fitted or fully squeezed. The plunger stops at 124 mm when pulled out and at about 98 mm when pushed in.
- At full squeeze the spring's gaps close by 1.3 mm of 2.5 mm. That is a little more than the first version (1.2 mm), whose printed PLA spring held up.
- Both pins line up with the centres of the scanned tube ends (`renders/fit-check.png`).
