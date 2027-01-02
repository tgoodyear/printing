# Tile tray

A stacking tray for magnetic tiles on a 3 inch grid, such as Magna-Tiles and PicassoTiles, with a pocket for each of five shapes. It prints in one piece on a 256 mm bed.

![A tray with tiles in all five pockets, and three trays stacked](renders/tile-tray.png)

A tray is 220.7 × 243 × 66.9 mm, and stacked trays sit 65.2 mm apart. The pockets are 62 mm deep, which takes eight tiles at 7.5 mm each with 2 mm to spare.

| Pocket | Tile it was drawn for |
|---|---|
| Large square | 6 × 6 in |
| Small square | 3 × 3 in |
| Equal-sided triangle | 3 in sides |
| Right triangle | 3 in legs |
| Tall triangle | 3 in base, 5.7 in sides |

Each pocket is 1.5 mm bigger than its tile all round. It also has a slot with the floor cut back below it, so a finger reaches the bottom tile; the large square has two. The squares and the tall triangle have their slots in the outside walls. The other two triangles sit further in, so their slots open into the gaps between pockets, and the outside wall is open there too. Those gaps go right through the tray, to save plastic, except for a 6 mm ledge of floor along the outside walls.

The right triangle is half a small square, so two of them also fit in the small square pocket, long sides together.

A sloped lip along the outside walls goes round the chamfered foot of the tray above and centres it. Trays lift straight off.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/tray.stl` | One tray | As is, open side up. No supports, no brim |

From the repo root:

```bash
python scripts/slice.py --project tile-tray --material pla
```

The slicer says 320 g and 8 h 1 min in PLA Pure, or 320 g and 6 h 17 min in PETG HF. Trays print one to a plate, on the left nozzle only: a centred tray reaches into the leftmost 20.5 mm of the plate, which the X2D's right nozzle can't.

## Checks

The tile sizes are nominal ones, not measured.

The first print was stopped at layer 10 of 279. Its gaps went right up to the outside walls, and the foot's chamfer is nearly as deep as those walls are thick, so beside a gap the wall stood on 0.1 mm. The slicer left that 0.1 mm strip out of the first layer and started the front right corner in mid-air, where it tangled. Bambu Studio warned about floating regions, but `scripts/slice.py` didn't show its warnings then. The ledge of floor is the fix. A tray with the ledge printed cleanly in PLA to the full height, with no supports. It hasn't been tried with tiles or stacked yet.

`build.py` stops if two pockets come closer than `--wall`, if a tile doesn't have its full space, if stacked trays run into each other, if the tray doesn't fit the bed, or if anything starts in mid-air: it cuts the tray into layers, and each one must stand on the one below.

To try the fit first, build a tray with pockets one tile deep. It has the same outline, pocket layout, lip and foot, and the slicer says 145 g and 3 h 41 min in PLA Pure:

```bash
python build.py --out-dir /tmp/tile-tray-fit --clear 9.5
```

## Changing it

```bash
python build.py --out-dir out
```

- `--clear`: depth of the pockets. Allow 7.5 mm a tile plus 2 mm. `--clear 77` takes ten tiles, and the slicer says 369 g and 9 h 15 min in PLA Pure.
- `--room`: space round each tile, so a tile has twice this from side to side. More than 1.5 mm needs a lower `--wall`: 2 mm needs `--wall 1.4`.
- `--wall`: the thinnest wall allowed between two pockets, and the thickness of the walls round the gaps. It doesn't move the pockets.
- `--outer`: thickness of the outside walls.
- `--ledge`: how much floor is kept inside the outside walls where a gap meets them.
- `--fit`: gap between the lip and the foot of the tray above.

`render.py` draws `renders/tile-tray.png` (`pip install -r requirements-render.txt` at the repo root first).

## Credits

The idea came from a photo of a stacking tile tray with pockets for five shapes, whose designer we haven't identified. This is a separate design with its own layout, drawn from scratch; nothing was copied from that tray.
