# Cat ring holder

A sleeping cat sitting in a small dish. Rings go over its tail, and the dish holds small things. It's 90.6 mm across and 83.7 mm tall, and prints in one piece without supports.

![The cat in white with a mint dish and a striped tail, from the front and from behind, with two rings on the tail](renders/cat-ring-holder.png)

The tail is about 12 mm thick where rings come to rest and 10 mm near the tip, so it takes rings from about US size 3 (14.1 mm inside). The rings drawn above are size 7. The dish has about 18 mm of clear floor on each side of the cat: room for rings and earrings, not for a watch.

## Parts

| File | What it is | Print |
|---|---|---|
| `out/cat-ring-holder.stl` | The whole cat, dish and tail | As is, dish down, no supports, no brim |

**In one colour:** `python scripts/slice.py --project cat-ring-holder` from the repo root writes `sliced/cat-ring-holder-pla.gcode.3mf`: about 1 h 30 min and 38 g of PLA. The eyes don't show in this version, because they're a colour and not a groove. This version hasn't been printed.

**In five colours:** `python cat-ring-holder/colour_plate.py --plate mint-tray` writes `sliced/cat-ring-holder-mint-tray.gcode.3mf`: 5.6 h and 104 g, including the prime tower. It cuts the cat into one mesh per colour and puts each on its own filament:

| Filament | Preset | Loaded in | Grams |
|---|---|---|---|
| Apricot | PLA Pure | AMS | 6.6 |
| Mint | PLA Silk+ | AMS | 23.6 |
| Pink | PLA Silk+ | AMS | 12.8 |
| White | PLA Pure | AMS | 58.4 |
| Purple | PLA Silk+ | External spool, right nozzle | 2.5 |

Send it with one source per filament, in that order: `python scripts/print.py --project cat-ring-holder --material mint-tray --slots 0,1,2,3,ext`.

The other plates are `pink-tray` and `apricot-tray` (a white cat in a different dish) and `apricot-cat` (an apricot cat with white paws, a purple collar and a mint dish). They slice, but only `mint-tray` has been printed. To change colours, edit `LOOKS` in `colour_plate.py`.

## How it is made

The cat is a signed distance field: for every point on a 0.35 mm grid, how far it is from the surface. Ellipsoids, cones and a curved tube are blended into each other in that field, which rounds every seam between them, and marching cubes turns the result into a mesh. The dish sides, the bell, the back of the head and the ears are shaped so nothing leans out far enough to need supports.

In the colour plate, the tail prints solid (100% infill) from 60 mm up to its tip, where it's thinnest.

## Checks

The build stops unless all of these hold:
- The cat is one watertight piece.
- No layer has an island that starts in mid-air.
- At most 60 mm² of the surface leans out more than 55° from vertical (it has 25).
- Its centre of mass is less than half the foot's radius from the centre.

`colour_plate.py` also stops if the colour meshes don't add up to the whole cat.

Printed once, in `mint-tray`, on 24 December 2026: no errors, no loose strings and no supports. The one visible flaw is a faint line of white flecks along the top edge of the pink collar.

## Changing it

`render.py` draws `renders/cat-ring-holder.png` (`pip install -r requirements-render.txt` at the repo root first).

```bash
python build.py --out-dir out
```

- `--radius`: radius of the dish. The cat stays the same size. `colour_plate.py` takes it too. To keep a new size, change `RADIUS` in `build.py`: both scripts use it, and so does `print.py` when it re-slices.
- `--grid`: grid spacing. Smaller is smoother and slower.
- `--tolerance`: how far the mesh may move when it's simplified.

The tail's path is `TAIL` in `build.py`, and its thickness is the two radii passed to `tube()`.

## Credits

The idea of a sitting cat whose tail holds rings isn't new. The closest model I found is [Cat Tail Holder – simple sitting cat](https://makerworld.com/en/models/2639486) by humilak. This is an original shape, drawn from scratch; nothing was copied from that model.

The smooth blend between shapes and the ellipsoid's distance are Inigo Quilez's formulas ([smooth minimum](https://iquilezles.org/articles/smin), [distance functions](https://iquilezles.org/articles/distfunctions)).
