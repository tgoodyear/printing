# Unicorn piggy bank

A fix for the screw-in bottom cap of the unicorn from 3D4pets' [Unicorn Piggy Banks Collection](https://makerworld.com/en/models/2961050) on MakerWorld. Some of the model's reviews say the cap doesn't fit well.

The model is under MakerWorld's Standard Digital File License, so its files aren't in this repository. `fix_lid.py` reads your own download and writes the fixed parts to `out/`, which git ignores.

## What's wrong with the cap

The downloaded project scales the cap to 80% to match the bank. At that size the thread pitch (3.4 mm a turn) and the direction of the thread both match the bank's, so the cap does screw in. Two things still stop it fitting:

- **No thread clearance.** At nominal size the cap and the bank's threads already touch. A printed hole comes out a little small and a printed outside a little large, so the printed cap binds, or doesn't go in at all.
- **It stops short.** A ledge inside the opening stops the cap 0.74 mm before it's flush, so the bank stands on the cap and rocks.

## The fix

`fix_lid.py`:
1. Shrinks the cap's diameter from 75.66 to 75.06 mm, which gives the thread 0.3 mm of clearance on each side. Only the diameter changes, so the pitch stays the same.
2. Works out how far the cap goes in before it hits the ledge, and trims its outer face (the one with the coin slot) so it ends 0.05 mm inside the base: from 10.57 to 9.75 mm tall.
3. Checks the result by screwing the cap in virtually, from 1 mm deep until it's seated. At every 0.25 mm of depth, it looks for a turn of the cap that clears the bank. It exits non-zero if the cap still binds anywhere.

![A cut through the seated cap, as downloaded and fixed](renders/lid-section.png)

These are checks on the geometry. The fixed cap hasn't been printed yet.

## Building and printing

Download the 3MF from the model's page, then, from the repo root:

```bash
python unicorn-piggy-bank/fix_lid.py --source ~/Downloads/unicorn.3mf --plot unicorn-piggy-bank/renders/lid-section.png
python scripts/slice.py --project unicorn-piggy-bank
```

The fix took 6 min 40 s here. `--clearance` and `--recess` change the two amounts. `--plot` needs `requirements-render.txt`.

Slicing puts the bank and cap on one plate in Bambu PLA Silk+: about 7 h 33 min and 232 g. The script writes both parts placed on the bed as printed.

Per the model's description, turn the bottom clockwise to close the bank and anticlockwise to open it, with a coin.
