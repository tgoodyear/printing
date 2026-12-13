# Brass stand toilet paper roller

A spring-loaded roller for a vintage brass toilet paper stand, about 60 cm tall. The stand's top loop ends in two hollow brass arms whose open tips face each other across the front opening, about 118 mm apart. A round pin on each end of the roller goes into an arm's hole, and a spring inside keeps both pins pushed in. It works like the roller in a wall-mounted holder.

The first version had cups that slipped over the arm tips. They held only 4.5 mm of each arm and the roller fell off. The second version put a tapered pin, 7 mm long, into each hole. It was not printed: a sideways pull on a tapered pin, from the roll's weight or from tearing paper, pushes the pin back along its taper and squeezes the spring, so the pin can work its way out.

This version has straight pins, 7.5 mm across and 10 mm long, with a 1 mm chamfer at the tip to help them find the hole. A sideways pull on a straight pin presses square against the hole wall and does not push the pin out. To get a pin out of its hole the fitted roller has to be squeezed a further 10 mm.

The design was measured from a Scaniverse scan of the stand, `scan/2026-12-12-brass-stand.fbx`. The scan is a binary FBX in metres, Y up.

![The roller fitted between the scanned arm tips](renders/fit-check.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/body.stl` | Tube with the fixed pin and a lip that keeps the plunger in, 26 × 98 mm | Lip end down, pin up, with a brim; PLA or PETG, 4 walls |
| `out/plunger.stl` | Sliding pin with a split tail that snaps past the lip, 16.7 × 56 mm | Tail down, pin up; PETG, 100% infill |
| `out/spring.stl` | Flat zigzag spring, 76 × 13 × 6 mm | Flat on the bed; PETG, 3 walls, no infill; make sure the slicer keeps thin walls |

No part needs supports. The STLs are already the right way up.

Sliced files: run `python scripts/slice.py --project brass-stand-roller` from the repo root. It puts all three parts on one plate and writes `sliced/brass-stand-roller-pla.gcode.3mf` (about 1 h 39 min, 42 g) and `brass-stand-roller-petg.gcode.3mf` (about 1 h 49 min, 42 g). Shared settings: 4 walls, 100% zig-zag infill for the plunger's snap fingers, thin-wall detection for the spring, and a 5 mm outer brim for the tall body.

## Assembly and fitting
1. Drop the spring into the body, either end first.
2. Push the plunger in, tail first, until it snaps past the lip. Only the last 20 mm of its tail is split, so this takes a firm push (roughly 10 N, estimated). It does not come back out.
3. Squeeze the roller all the way, so it is short enough for both pins to clear the arm tips. Line it up between the arms, put one pin in its hole, and let the spring push the other pin into the other hole.
4. Press the plunger end toward its arm until its end face touches the tube. With a heavy roll on, friction can stop the plunger short of the tube, and a pin that is only partly in can work loose.

Sizes:
- The roller is 123 mm between end faces at rest and 94 mm fully squeezed, 114 mm from pin tip to pin tip. Each pin reaches 10 mm past its end face.
- With both pins fully in, it fits tip-to-tip gaps of about 117–122 mm. The geometry allows 115, but that leaves about 1 mm before the plunger's stop while squeezing it in. Up to about 128 mm it still holds with at least 5 mm of each pin in.
- The pins are 7.5 mm across, so they go into holes down to about 7.7 mm. In the 8.5–9 mm hole seen in the scan there is 1–1.5 mm of play, enough for the arms to be about 6° out of line with the roller. The 16 mm end face rests on the tube's end.
- The arms run straight for about 20 mm back from their tips before they curve, so a 10 mm pin should not reach the bend.
- The spring holds roughly 2.5–3 N once fitted. Squeezing one end far enough to pull a pin out of its hole takes roughly twice that.
- Rolls up to about 13 cm across clear the stand's post.

The spring bends harder than v1's did at full squeeze: a beam model puts peak strain at about 3.5%, against about 2.9% for v1's. That is close to PETG's yield and above PLA's, and the PLA sliced file prints the spring in PLA too. If the printed spring bows or tires, print it alone in PETG, or use a steel compression spring:
- outside diameter 13 mm, no more than 13.6 so it passes the lip
- music wire 0.9–1.0 mm (1.2 mm would take about 45 N to squeeze)
- free length about 85 mm
- about 10 active coils

With 0.9 mm wire it holds about 6 N fitted and takes about 13.5 N to squeeze in, which also helps the plunger seat fully under a heavy roll.

## Changing the fit

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: distance between the arm-tip faces.
- `--pin-len`: how far each pin reaches into its hole.
- `--pin-d`: the pin's diameter. Make it smaller if the holes turn out smaller than 8 mm.
- `--pin-chamfer`: the lead-in chamfer at the pin tip.
- `--travel`: plunger stroke. Fully squeezed, the roller from pin tip to pin tip has to be shorter than the gap, so longer pins need more travel.
- `--preload`: how far the roller is squeezed once fitted.
- `--spring-pitch`: spacing of the spring's beams. More, closer beams spread the squeeze so each bend flexes less.
- `--fit`: play between the plunger shaft and the lip, 0.25 mm per side. The barb head has 0.3 mm per side in the bore. Both are kept tight so the plunger can't tilt enough to bind partway in.

The build fails if a part is not watertight or not in one piece.

## Measurements

From the scan (13 Dec 2026):
- **Gap between the tip faces:** 117.8 mm, centre to centre of the tube ends. The first version's checks measured 117.8 ± 4 mm on the raw scan and 118.8–119.9 mm on a cleaned model of it.
- **Holes:** the scan's mesh is too coarse to show them, about 1.7 mm between points. The photo texture on the left tip shows an open tube end with a hole about 8.5–9 mm across in a tube about 13 mm wide (`renders/tip-holes.png`, looking down each arm, 0.5 mm grid). The right tip's texture is too patchy to measure, so it is assumed to match.
- **Hole depth:** not visible in the scan. The arms look hollow, so 10 mm pins should have room.

Checked on the parts:
- No interference between plunger and body at rest, fitted or fully squeezed. The plunger stops at 124 mm when pulled out and at about 92 mm when pushed in.
- The longer pins need 29 mm of travel instead of 24, which leaves less room for the spring. To keep its bends from flexing more, it now has 24 narrower gaps (1.8 mm) instead of 21 (2.5 mm). At full squeeze each gap closes by 1.33 mm, and by 1.4 mm if pushed to the hard stop. The first version's printed PLA spring closed 1.2 mm per gap and held up.
- Both pins line up with the centres of the scanned tube ends (`renders/fit-check.png`).

An independent review of this version (13 Dec 2026) measured the arms from the scan itself:
- In plan, both arm tips point within about 2° of the line between them. In elevation, each rises about 3–5° toward its tip, ±3° at the scan's resolution. A 7.5 mm pin goes fully into an 8.5–9 mm hole at up to 6–8° of tilt.
- At that tilt a sideways load pushes the pin out with about 0.07 of its force, well under friction (about 0.3), so the straight pins stay put. The tapered pins in v2 would have turned about a quarter of a sideways load into push.
- The roll's core clears the knobs, so normal use does not squeeze the roller.

The review led to these changes: only the last 20 mm of the plunger's tail is split (before, four 40 mm fingers stood free while printing), the sliding fits are tighter, step 4 of the fitting, and the steel spring's wire size.

Still unmeasured: both holes' real diameter and depth, and the gap with a ruler. A drill-bit shank in each hole and a toothpick for depth would settle them before printing. If a hole is under about 7.7 mm, rebuild with a smaller `--pin-d`; if it is shallower than 10 mm, use a shorter `--pin-len`.
