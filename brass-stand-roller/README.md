# Brass stand toilet paper roller

A spring-loaded roller for a vintage brass toilet paper stand, about 60 cm tall. The stand's top loop ends in two arms whose tips face each other across the front opening, about 118–120 mm apart. A cup on each end of the roller slips over one arm tip, and a spring inside keeps both cups pressed on. It works like the roller in a wall-mounted holder.

The design was measured from a Scaniverse scan of the stand, `scan/2026-12-12-brass-stand.fbx`. The scan is a binary FBX in metres, Y up.

![Roller with a roll on the scanned stand](renders/with-roll-ivory.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/body.stl` | Tube with the fixed cup and a lip that keeps the plunger in, 26 × 101.5 mm | Upright, cup end down, with a brim; PLA or PETG, 4 walls |
| `out/plunger.stl` | Sliding cup with a split tail that snaps past the lip, 20.5 × 44.5 mm | Upright, cup end down; PETG, 100% infill |
| `out/spring.stl` | Flat zigzag spring, 86 × 13 × 6 mm | Flat on the bed; PETG, 3 walls, no infill; make sure the slicer keeps thin walls |

No part needs supports.

Sliced files: run `python scripts/slice.py --project brass-stand-roller` from the repo root. It puts all three parts on one plate and writes `sliced/brass-stand-roller-pla.gcode.3mf` (about 1 h 45 min, 44 g) and `brass-stand-roller-petg.gcode.3mf` (about 1 h 56 min). Shared settings: 4 walls, 100% zig-zag infill for the plunger's snap fingers, thin-wall detection for the spring, and a 5 mm outer brim for the tall body. 100% infill adds only about 9 minutes over 15%, since the walls already fill most of these thin parts.

## Assembly and fitting
1. Drop the spring into the body, either end first.
2. Push the plunger in, tail first, until it snaps past the lip (about 15 N). It does not come back out.
3. Put one cup over an arm tip, squeeze the roller shorter, and let the other cup seat on the opposite tip.

Sizes:
- The roller is 126 mm between cup floors at rest and 102 mm fully squeezed, so it fits tip-to-tip gaps of about 112–124 mm.
- The cups are 14.5 mm inside and slide 4.5 mm over each arm, which stops them short of the knobs.
- The spring holds about 3–4 N once fitted.
- Rolls up to about 13 cm across clear the stand's post.

If the printed spring bows or the plunger cocks to one side, use a steel compression spring instead:
- outside diameter 13 mm, no more than 13.6 so it passes the lip
- wire 1.0–1.2 mm
- free length about 86 mm
- about 10 active coils

## Changing the fit

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: tip-to-tip distance.
- `--tube-dia`: arm tube diameter; the cup is this plus 2 mm.
- `--cup-depth`: how far each cup slides over its arm.
- `--travel`: plunger stroke.
- `--preload`: how far the roller is squeezed once fitted.
- `--fit`: play between the sliding parts.

The build fails if a part is not watertight or not in one piece.

## What was checked

Independent agents went over the design (12 Dec 2026). Two measured the scan themselves, one from the raw mesh and one from a cleaned model of the stand.

| | Raw scan | Cleaned scan |
|---|---|---|
| Gap between arm tips | 117.8 ± 4 mm | 118.8–119.9 mm |
| Arm tube | about 11 mm (10.5–13) | 10–11.5 mm |
| Tip to knob | 4–8 mm | 7.7 mm (left), 10.5 mm (right) |
| Largest roll | about 138 mm | about 139 mm |

- **Collisions:** on the cleaned scan, the worst overlap was 0.8 mm, within scan noise. Nothing touched the knobs.
- **Parts against each other:** no interference at rest, fitted or fully squeezed. The spring passes the lip at any rotation.
- **Strain:** a frame model of the spring puts its strain at full squeeze at about 2.8%, under PETG's roughly 4% yield. Snap-fit finger strain is about 0.8%.
- **Printing:** no part needs supports.

The printed spring has not been tried on a real print yet, so test it first.

Renders:
- `renders/fit-check.png`: the cleaned top loop with the fitted roller.
- `renders/with-roll-gold.png` and `renders/with-roll-ivory.png`: the roller on the scanned stand with a roll, in two filament colours.
- `renders/closeup.png`: the roller without a roll.
