# Card wrestler

A chunky cowboy wrestler who holds a gift card out in front of him. The card slides into a slot in each fist. His arms turn at the shoulders and stay where you put them, and his hat clicks on and pulls off. He's 126 mm tall with the hat on, and holds any card of the usual size, 85.6 mm wide.

![The figure from the front without a card, holding a blue card, from behind with OH YEAH BROTHER on his vest, and with his arms raised](renders/card-wrestler.png)

## Parts

| File | What it is | Print |
|---|---|---|
| `out/body.stl` | Head, torso and legs, with a peg on each shoulder | Standing, tree supports from the bed |
| `out/arm-left.stl`, `out/arm-right.stl` | The arms, with a socket at the shoulder and the card's slot in the fist | Lying on their flat inner face |
| `out/hat.stl` | The hat | On its brim, no supports, brim layers at 0.12 mm |
| `out/pin.stl` | Holds the hat on; a loose one can be printed again on its own | Lying down, solid |
| `out/gauge.stl` | A block with the head's socket, to try the hat on before the body prints | As is |

Every part is one solid, so the figure can be printed in one colour: `python scripts/slice.py --project card-wrestler` from the repo root puts them on one plate. That hasn't been printed.

**In colour**, he takes three plates, sliced by `colour_plate.py` for a printer with two nozzles:

| Plate | From the AMS | External spool | Time | Filament |
|---|---|---|---|---|
| `--plate hat` | Green | Purple | 2.9 h | 34 g |
| `--plate arms` | Apricot, white | | 2.4 h | 41 g |
| `--plate body` | Apricot, green, pink, white | Black | 17.1 h | 215 g |

```bash
python card-wrestler/colour_plate.py --plate body
python scripts/print.py --project card-wrestler --material body --slots 0,1,2,3,ext
```

`colour_plate.py` prints the filaments in the order `--slots` wants them. Green, pink and purple are PLA Silk+; the rest is plain PLA. Start with the hat's plate. It's quick, and the gauge on it shows whether the pin fits before you spend 17 hours on the body.

## Putting him together

1. Push each arm onto its shoulder peg until it clicks.
2. Push the pin into the hat until it clicks. That end is meant to stay.
3. Press the hat onto the head. A firm pull takes it off again.
4. Slide the card into both fists from above, with the arms at the same angle.

## How it is made

`sdf.py` is a small modeller: ellipsoids, cones and tubes blended into a grid of distances, then meshed. The body, arms and hat are sculpted with it. The pegs, sockets, slots and pin are exact solids, added and cut with manifold3d. `hats.py` draws the hats and the pin, `shades.py` the sunglasses and `vest.py` the vest's pattern and lettering.

- **Shoulders:** each peg is split and 0.05 mm wider than its socket, so it grips hard enough to hold a pose. A lip on its tip clicks into a wider chamber.
- **Hat:** the lip on the pin's hat end has a steep face, so it stays in. The one on the head's end is sloped, so it lets go. The hat rests on a ring of the head's dome and not on the pin.
- **Standing up:** his soles stick out 4 mm behind his heels, and the boots and legs print solid. With a card in his hands he has to lean about 11° before he falls, worked out with every part at half density.
- **Colour:** the patterns are inlaid 1.1 to 1.6 mm deep, so each colour has solid walls of its own. The vest's lettering uses strokes and gaps at least two lines wide.

## Printed

One figure was printed in these colours in December 2026, and everything fits.

- **Black ran out partway up the head.** `--body-from 75.2` sliced the rest as a piece of its own, which was glued on: super glue on the solid rim and gel on the sparse infill inside it. Check that there's 60 g of black on the spool before starting the body.
- **An earlier hat fell off too easily.** It clicks on with the pin now.

## Checks

`render.py` prints the volume that the card, the hat, the arms and the body share, with the arms down and raised. The only overlap is each shoulder peg in its socket, which is the grip.

## Changing it

```bash
python build.py --out-dir out
python render.py            # needs requirements-render.txt
```

- `--hat stars|flames|diamonds|bolts`, `--hat-size`: which hat, and its size.
- `--mouth shout|grin|smile|stern|snarl|smirk`: his expression.
- `--shades glint|shutter|flames|chevrons`: the pattern on the lenses.
- `--squeeze`, `--lip`: how tightly the arms grip.
- `--card-thick`, `--slot`: the card and the slot that holds it.
- `--heel`: how far the soles reach back.

`colour_plate.py` and `render.py` pass these on with `--build`, for example `--build='--hat bolts --mouth grin'`. `--colours` recolours pieces, for example `--colours trunks=pink,boots=green`. To keep a change, edit the defaults in `build.py` or `LOOK` in `colour_plate.py`, which `print.py` uses when it re-slices. The finer layers on the head take time: `--face-layer 0.16` brings the body from 17.1 h to 14.5 h.

Only the default figure has been printed.

## Credits

The idea came from three models on MakerWorld: a [wrestler desk buddy](https://makerworld.com/en/models/2560706) by PlastiPix, a [poseable wrestling figure](https://makerworld.com/en/models/3549759) by BBN GRAFX and a [pocket wrestler](https://makerworld.com/en/models/3272739) by CannoliPaw. This is an original character, drawn from scratch; nothing was copied from those models.

The blends and several of the distance formulas in `sdf.py` are Inigo Quilez's ([smooth minimum](https://iquilezles.org/articles/smin), [distance functions](https://iquilezles.org/articles/distfunctions)).
