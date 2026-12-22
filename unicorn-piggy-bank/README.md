# Unicorn piggy bank

Fixes for the unicorn from 3D4pets' [Unicorn Piggy Banks Collection](https://makerworld.com/en/models/2961050) on MakerWorld. The fixes cover the screw-in bottom cap, the supports in its thread, and the sharp bottom edge and eyelashes.

The model is under MakerWorld's Standard Digital File License, so its files aren't in this repository. `fix.py` reads your own download and writes the fixed parts to `out/`, which git ignores.

## What the reviews report

On the model's page, three people say the cap wouldn't go in, or went in only with a fight. The designer's replies say they and other people printed it without trouble, ask whether the parts were rescaled, and point to supports not fully removed from the thread. One reviewer cut themselves on the sharp bottom edge, and another asks for the eyelashes to be less sharp, for small children.

## The cap

The downloaded project scales the cap to 80% to match the bank. At that size the cap's thread pitch and hand both match the bank's, so the cap does screw in. Two things still stop it fitting:

- **No thread clearance.** At nominal size the cap and the bank's threads already touch: screwed in virtually, they overlap by 0.52 mm³ even at the best turn. A printed hole comes out a little small and a printed outside a little large, so the printed cap binds, or doesn't go in at all. Any support left in the thread makes that worse.
- **It stops short.** A ledge inside the opening stops the cap 0.74 mm before it's flush, so the bank stands on the cap and rocks.

`fix.py`:
1. Shrinks the cap's diameter from 75.66 to 75.06 mm, which gives the thread 0.3 mm of clearance on each side. Only the diameter changes, so the pitch stays the same.
2. Works out how far the cap goes in before it hits the ledge, and trims its outer face (the one with the coin slot) so it ends 0.05 mm inside the base: from 10.57 to 9.75 mm tall.
3. Checks the result by screwing the cap in virtually, from 1 mm deep until it's seated. At every 0.25 mm of depth, it looks for a turn of the cap that clears the bank. The fixed cap has no overlap at any depth, and it exits non-zero if the cap still binds anywhere.

![A cut through the seated cap, as downloaded and fixed](renders/lid-section.png)

## Supports

The bank needs supports: about 880 mm² of its outside faces overhang the build plate, mostly between 18 and 36 mm up. The slicer is set to support from the build plate only. From the plate, though, it also reaches up through the opening. It fills the thread grooves and grows trees into the hollow, which is wider than the opening, to hold up the inside of the dome. Sliced without a blocker, 48,000 of the 115,000 support moves are in the blocked region, which is the opening and the hollow.

`fix.py` writes `bank-support-blocker.stl`, which covers the opening and the whole hollow, and `slice.json` attaches it to the bank as a support blocker. To find the hollow, the script fills a 0.5 mm voxel grid from the mesh, plugs the opening, closes gaps narrower than 6 mm (the coin slot), and floods the outside air in from the edge of the grid. The biggest pocket of air left over is the hollow, 277 cm³; the smaller ones are crevices in the hair. The blocker covers 1663 mm² (the threads and the inside of the dome). Of the outside overhangs it covers only 1.6 mm², on the rounded bottom edge. Sliced with the blocker, there are 55,000 support moves and none stand free in the hollow or the opening. The inside of the dome prints without support, and only 71 mm² of it is within 10° of flat.

## Sharp edges

`fix.py` rounds the bottom edge and thin hair tips below 10 mm to a 1 mm radius, staying clear of the opening, and the eyelashes to 0.5 mm. It shrinks the solid by the radius, grows it back by the same amount, and cuts away what that removed. That rounds edges and thin tips and leaves smooth surfaces where they were.

The script works on a voxel grid, 0.15 mm for the base and 0.06 mm for the lashes. Near the surface it measures distances exactly with libigl, first to the mesh and then to the shrunk solid's surface. Distances taken from the grid alone are off by up to one voxel, which leaves the rounds too small and kinked: on a 20 mm test block, rounding with them removed 2.2 mm³ where a true 1 mm round removes 50.3 mm³, and left kinks of about 43°. With exact distances the round follows the ideal to within 0.04 mm, and its sharpest turn is 10°.

The cut stays 0.1 voxel outside the opened solid, so it never lies on an untouched face. Each round meets the faces beside it within about 10° of tangent. Where the rounded area ends, the cut fades out over two radii.

The bottom edge loses about 237 mm³ and the lashes about 18 mm³ together, 255 mm³ in all. The lashes are found as the two biggest patches thinner than 1.2 mm (300 and 293 faces). The cut is full within 1 mm of them and fades out over the next 1 mm. On the long lash, the rounding also picks up the folds between the flat facets of the original mesh, as bands 0.02 to 0.03 mm deep. The script checks that the opening is unchanged.

![The eyelashes and bottom edge, as downloaded and rounded](renders/rounded.png)

These are checks on the geometry. The fixed parts haven't been printed yet.

## Building and printing

Download the 3MF from the model's page, then, from the repo root:

```bash
python unicorn-piggy-bank/fix.py --source ~/Downloads/unicorn.3mf --plot-dir unicorn-piggy-bank/renders
python scripts/slice.py --project unicorn-piggy-bank
```

`fix.py` needs a few GB of memory and took about 10 minutes on 24 cores, mostly the screw-in check. `--clearance`, `--recess`, `--base-radius`, `--base-height` and `--lash-radius` change the amounts above; a radius of 0 skips that rounding. `--plot-dir` needs `requirements-render.txt`, and the rounding needs scikit-image and libigl (both in `requirements.txt`).

Slicing puts the bank and cap on one plate in Bambu PLA Silk+: about 8 h 13 min and 243 g with supports.

Per the model's description, turn the bottom clockwise to close the bank and anticlockwise to open it, with a coin.
