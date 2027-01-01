# Tile tray

A stacking tray for magnetic tiles on a 3 inch grid, such as Magna-Tiles and PicassoTiles, with a pocket for each of seven shapes. It prints in one piece on a 256 mm bed.

![A tray with tiles in all seven pockets, and three trays stacked](renders/tile-tray.png)

A tray is 251.2 × 251.2 mm and 65.2 mm from one stacked tray to the next. The pockets are 62 mm deep, which takes ten tiles if they're 6 mm thick.

| Pocket | Tile it was drawn for |
|---|---|
| Large square | 6 × 6 in |
| Small square | 3 × 3 in |
| Rectangle | 3 × 1.5 in |
| Mini square | 1.5 × 1.5 in |
| Equal-sided triangle | 3 in sides |
| Right triangle | 3 in legs |
| Tall triangle | 3 in base, 5.7 in sides |

Each pocket is 1.5 mm bigger than its tile all round. It also has a slot in an outside wall, with the floor cut back below it, so a finger reaches the bottom tile. The odd-shaped wells between the pockets go right through, to save plastic.

A sloped lip along the outside walls goes round the chamfered foot of the tray above and centres it. Trays lift straight off.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/tray.stl` | One tray | As is, open side up. No supports, no brim |

From the repo root:

```bash
python scripts/slice.py --project tile-tray --material pla
```

The slicer says 382 g and 9 h 39 min in PLA Pure, or 382 g and 7 h 33 min in PETG HF. Each tray fills the plate, so they print one at a time, on the left nozzle only: the X2D's right nozzle can't reach the leftmost 20.5 mm of the plate.

## Checks

Not printed yet, and the tile sizes are nominal ones, not measured.

`build.py` stops if two pockets come closer than `--wall`, if a tile doesn't have its full space, if stacked trays run into each other, or if the tray doesn't fit the bed. No face overhangs more than 45°.

To try the fit first, build a tray with 6 mm pockets. It has the same outline, pockets, lip and foot, and the slicer says 151 g and 3 h 51 min:

```bash
python build.py --out-dir /tmp/tile-tray-fit --clear 6
```

## Changing it

```bash
python build.py --out-dir out
```

- `--clear`: depth of the pockets.
- `--room`: space round each tile. The layout is tight, so more than 1.5 mm also needs a lower `--wall`.
- `--wall`: the thinnest wall allowed between two pockets. It's a limit to check against, and doesn't move the pockets.
- `--outer`: thickness of the outside walls.
- `--fit`: gap between the lip and the foot of the tray above.

`render.py` draws `renders/tile-tray.png` (`pip install -r requirements-render.txt` at the repo root first).

## Credits

The idea came from a photo of a stacking tile tray with pockets for five shapes, whose designer we haven't identified. This is a separate design with its own layout, drawn from scratch; nothing was copied from that model.
