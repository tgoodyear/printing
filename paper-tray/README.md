# Paper tray

A stacking tray for letter paper, open along the long side. It's about 292 mm wide, which is too big to lie flat on a 256 mm bed, so it prints standing on its back wall and turned 45°.

![Three trays stacked with paper in them, and one standing on the print bed at 45 degrees](renders/paper-tray.png)

A tray is 292.4 × 224.4 × 40 mm. Rails along the tops of its sides stand 2.2 mm higher and drop into grooves under the next tray. The grooves have closed ends, so a stacked tray lifts straight off but doesn't slide. There are 36 mm between one floor and the next, and a 90 mm notch in the front edge for getting a finger under the paper.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/tray.stl` | One tray | As is, standing on its back wall. No supports, 5 mm brim |

From the repo root:

```bash
python scripts/slice.py --project paper-tray --material silk
```

This writes `sliced/paper-tray-silk.gcode.3mf`: 247 g of PLA Silk+. The slicer says 6 h 26 min, and the printed ones took 7 hours. Each tray fills the plate, so they print one at a time. `slice.json` also lists PLA Pure and PETG HF, which haven't been printed.

- **Left nozzle only:** on the bed the tray and its brim are 245 mm wide. The X2D's right nozzle can't reach the leftmost 20.5 mm of the plate.
- **`"centre": true` in `slice.json`:** this puts the tray in the middle of the bed. Bambu Studio's own arranging keeps a margin around parts and turns this one away.

## Checks

`build.py` stops if the tray and its brim don't fit the bed, or if the tray is too tall for the printer. Standing on its back, the floor and the sides are upright walls. The ends of the rails and grooves slope at 45°, so nothing needs supports.

Two were printed on 27 December 2026, one pink and one mint, with no errors and no lifting. Letter paper fits, and the two stack. The camera shows a small rough patch on both, inside the floor near one front corner.

## Changing it

```bash
python build.py --out-dir out
```

- `--long` and `--short`: the paper size. A4 (`--long 297 --short 210`) is 1.4 mm too wide for the bed with the default space around the paper. It fits with `--room 1`, but hasn't been printed.
- `--room`: space on each side of the paper and behind it.
- `--height`: from the table to the tops of the sides, which is also the step from one stacked tray to the next.
- `--fit`: gap around a rail in its groove.
- `--notch`: width of the finger notch, or 0 for none.

`render.py` draws `renders/paper-tray.png` (`pip install -r requirements-render.txt` at the repo root first).

## Credits

The idea came from [Modular stacking paper tray](https://makerworld.com/en/models/2057739-modular-stacking-paper-tray) by Tinker Link, which is 304 × 224.5 mm and needs a larger bed. This is a separate design, drawn from scratch; nothing was copied from that model.
