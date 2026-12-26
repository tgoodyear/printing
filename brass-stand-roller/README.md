# Brass stand toilet paper roller

A spring-loaded roller for a vintage brass toilet paper stand, about 60 cm tall. The stand's top loop ends in two hollow brass arms whose open tips face each other across the front opening, about 118 mm apart. A round pin on each end of the roller goes into an arm's hole, and a spring inside keeps both pins pushed in. It works like the roller in a wall-mounted holder.

Earlier versions, all printed in PLA:
- **v1:** cups slipped over the arm tips. They held only 4.5 mm of each arm and the roller fell off.
- **v2:** tapered pins. Not printed: a sideways pull on a tapered pin pushes it back along its taper.
- **v3:** straight pins 7.5 mm across and 10 mm long, with a plunger whose split tail snapped past a lip in the body. It fitted and held, but one of the tail's four fingers cracked soon after. Fitted, the body's lip bore right on that split section, the plunger's thinnest part.

This version (v4) keeps v3's pins and makes the roller two telescoping tubes:
- The **plunger** is a cup that slides in the body's 22 mm bore on a guide that overlaps the body by 48 mm when fitted.
- A **screw-on cap** with a lip stops the plunger from coming out, in place of the snap fingers.
- The **spring** sits mostly inside the plunger's cup.

Each end of any roller carries half the roll's weight, so the plunger end still takes its share. In v4 it goes from the cap's lip and the long guide into solid walls 1.7 mm thick or more. Nothing is split, and nothing thin bends under the load.

![Section of the roller fitted, and squeezed for fitting](renders/section.png)

![v3 and v4 side by side, outside and cut in half, fitted between the arm tips](renders/compare.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/body.stl` | Tube with the fixed pin and a threaded open end, 30 × 94 mm | Open end down, pin up, with a brim |
| `out/plunger.stl` | Sliding cup with the other pin, 21 × 97 mm | Open end down, pin up, with a brim |
| `out/cap.stl` | Threaded ring with a lip, 36 × 13 mm | Lip down |
| `out/spring.stl` | Flat zigzag spring, 101 × 13 × 6 mm | Flat; PETG if you can (see below); keep thin walls on |

No part needs supports. The STLs are already the right way up.

Sliced files: run `python scripts/slice.py --project brass-stand-roller` from the repo root. It puts all four parts on one plate and writes `sliced/brass-stand-roller-pla.gcode.3mf` (about 2 h 24 min, 65 g) and `brass-stand-roller-petg.gcode.3mf` (about 2 h 28 min, 65 g). Shared settings: 4 walls, 100% infill, thin-wall detection for the spring, and a 5 mm outer brim for the tall parts. To print it from here: `python scripts/print.py --project brass-stand-roller` (see the repo README).

## Assembly and fitting
1. Drop the spring into the body.
2. Push the plunger in, open end first.
3. Slide the cap over the plunger's pin end and screw it onto the body until it seats. It is a right-hand thread: clockwise to tighten, looking at the cap. Hand tight is enough: the spring can't unscrew it.
4. Put the body's pin fully into one arm's hole. Squeeze the plunger in about 16 mm, so its pin clears the other arm, line it up with that hole, and let go.
5. Check that the plunger's end face touches the other arm's tube. A heavy roll can hold the plunger short by friction. If it is short, give the plunger end a push.

Leave the cap on when you change a roll:
1. Squeeze the plunger in until its pin leaves its hole, and swing that end out.
2. Slide the empty core off and the new roll on.
3. Refit the roller as in step 4 above.

Unscrew the cap to replace the spring.

Sizes:
- The roller is 123 mm between end faces at rest. Fitting takes 16 mm of squeeze, the stroke is 20 mm, and a hard stop at 22 mm keeps the spring from being crushed.
- With both pins fully in it fits tip-to-tip gaps of about 114–122 mm.
- The pins are 7.5 mm across, so they go into holes down to about 7.7 mm. In the 8.5–9 mm hole seen in the scan there is 1–1.5 mm of play. The 16 mm end faces rest on the arm tubes.
- The plunger slides with 0.4 mm of play all round, in the bore and through the cap's lip.

## The spring

If a full roll holds the pin short, there is an [experimental PETG spring](spring-study/README.md)
with more preload. Try the [30-gap STL](spring-study/spring-petg-30.stl) with the other three v4 parts.
It needs about 1 N more force to install in the model and carries higher sustained stress.
Physical return and creep tests are still pending. The default build and the figures below use the original spring.

A beam model of the spring, from the independent review (14 Dec 2026), gives these forces:

| | Fitted (9 mm squeezed) | At the hard stop (26 mm) |
|---|---|---|
| PLA | about 3.7 N | about 44 MPa peak stress |
| PETG | about 2.2 N | about 26 MPa peak stress |

- **PLA** pushes harder, which helps the plunger seat under a heavy roll. Its stress at the hard stop is about three quarters of its yield, and PLA creeps.
- **PETG** has more margin. If the PLA spring takes a set, reprint it alone in PETG, or fit a steel compression spring:
  - outside diameter 13–14 mm (it has to fit the plunger's 15 mm cup)
  - 0.9 mm music wire
  - free length about 100 mm

Outside the cup the spring is unguided for 20–25 mm in the 22 mm bore, and the review expects it may bow sideways there. The cup's mouth is flared so a bowed spring slides back in rather than catching.

## Changing the fit

```bash
python build.py --out-dir out
```

The main flags:
- `--gap`: distance between the arm-tip faces.
- `--pin-len`, `--pin-d`, `--pin-chamfer`: the pins. Make them smaller if the holes turn out under 8 mm across or under 10 mm deep.
- `--travel`: plunger stroke. With one pin in its hole, squeezing by the stroke has to bring the other pin's tip clear of its arm. The plunger is made long enough to stop 2 mm past it.
- `--preload`: how far the roller is squeezed once fitted.
- `--spring-profile petg-30`: use the experimental PETG spring. The default is `v4`. Explicit pitch and squeeze flags override either profile.
- `--spring-pitch`, `--spring-squeeze`: spacing of the spring's beams, and how much longer it is than its room at rest.
- `--fit`: radial play of the plunger in the bore and in the cap's lip.
- `--thread-fit`: radial play in the cap's thread. It allows for the first layer spreading on the body's thread, which prints at the bottom.

The build fails if a part is not watertight or not in one piece, if the spring's gaps would close before the hard stop, or if the stroke is too short to fit the roller.

## Pictures

`render.py` draws `renders/section.png` and `renders/compare.png`. It builds v4 from the current `build.py` and v3 from `build.py` at the tag `brass-stand-roller-v3`, so it needs a clone with full history and tags (`--v3-commit` picks another tag or commit). Run it from this folder:

```bash
pip install -r ../requirements.txt -r ../requirements-render.txt
python render.py --out-dir renders
```

## Measurements

From the scan (13 Dec 2026):
- **Gap between the tip faces:** 117.8 mm, centre to centre of the tube ends. The first version's checks measured 117.8 ± 4 mm on the raw scan and 118.8–119.9 mm on a cleaned model of it.
- **Holes:** the scan's mesh is too coarse to show them, about 1.7 mm between points. The photo texture on the left tip shows an open tube end with a hole about 8.5–9 mm across in a tube about 13 mm wide (`renders/tip-holes.png`, looking down each arm, 0.5 mm grid). The right tip's texture is too patchy to measure, so it is assumed to match.
- **Hole depth:** not visible in the scan. The arms look hollow, so 10 mm pins should have room.

A second scan (14 Dec 2026, a point cloud of the room with v3 fitted; not committed) is noisier at the tips, about ±3 mm. It is consistent with a 118 mm gap but no tighter, and it shows nothing of the holes.

Checked on the v4 parts (14 Dec 2026), by intersecting them at each position:
- The plunger slides clear of the body and the cap from rest to 22 mm squeezed, and stops there on the body's cone. It cannot come out past the cap.
- The cap's thread meets the body's with no overlap when seated, and unscrews along the helix without touching.
- The spring's gaps close 0.28 mm each when fitted and 0.81 of their 1.83 mm at the hard stop. v3's closed 1.4 mm at its stop.

An independent review (14 Dec 2026) checked strength and printing:
- Under a 10 N tug, the plunger shaft at the cap's lip sees about 1.2 MPa, and the pins about the same. Both are far below PLA's strength.
- The cap cannot unscrew under the spring. Its thread's helix angle is about 2°, against a friction angle of about 17°.
- No part has an unsupported overhang.

The review led to these changes: the cap prints lip down (it had been upside down, leaving its lip as a bridge), a shorter stroke and a longer plunger guide, 0.4 mm sliding and thread play, the flared cup mouth, and a thicker cap wall.

Still unmeasured: both holes' real diameter and depth, and the gap with a ruler. A drill-bit shank in each hole and a toothpick for depth would settle them before printing. If a hole is under about 7.7 mm, rebuild with a smaller `--pin-d`; if it is shallower than 10 mm, use a shorter `--pin-len`.
