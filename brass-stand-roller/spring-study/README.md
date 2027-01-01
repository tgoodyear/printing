# An optional PETG spring for the brass stand roller

If the moving pin stops just short with a heavy roll, try [spring-petg-30.stl](spring-petg-30.stl) in the stock v4 assembly. Print only that part, flat as supplied, in PETG with thin-wall detection and 100% infill. Check the 1.2 mm beams and open slots in layer preview. Keep the existing body, cap and plunger. The original spring remains the default.

This is an unprinted experiment. The model predicts **0.73 N more push at the fitted length**. The tradeoff is about 1 N more spring force during installation and higher stress while installed. A set or worn spring could lose the gain.

![Deformed springs and remaining force through the final 9 mm](Spring-comparison.png)

## Why these changes?

The spring is weakest at the end of the return. Extra free length raises the preload there. Reducing the number of turns leaves more space for each bend to close, and a slightly narrower active section leaves room for sideways motion. The end pads still measure 13 × 6 mm, the beam width stays 1.2 mm and the hard stop stays at 22 mm. The comparison holds the plunger geometry constant so the result measures the spring change alone.

| Quantity | Stock | 30-gap prototype |
|---|---:|---:|
| Free length, mm | 100.7 | 102.7 |
| Active width, mm | 13 | 12.8 |
| Bend count / pitch, mm | 32 / 3.028 | 30 / 3.297 |
| Compression in relaxed roller, mm | 4.02 | 6.02 |
| Spring force at rest, N | 0.98 | 1.61 |
| Fitted at 118 mm (5 mm roller squeeze), N | 2.20 | 2.93 |
| During installation (16 mm), N | 4.87 | 5.84 |
| Hard stop (22 mm), N | 6.32 | 7.43 |
| Smallest modeled turn clearance at stop, mm | 0.218 | 0.244 |
| FE 99.5th percentile equivalent stress at stop, MPa | 31.0 | 35.5 |
| FE peak equivalent stress at stop, MPa | 36.8 | 41.5 |
| FE peak at installed length, MPa | 12.8 | 16.7 |

## Loaded return

The minimum force margin is spring push less the friction opposing a restart from rest. Both springs use the original v4 guide. At 168 g the minimum shifts from +1.07 to +1.80 N. At 300 g with higher friction it moves from +0.20 to +0.93 N. Adding a hypothetical 0.30 mm radial high spot 16.4 mm from the cup mouth makes that −0.18 versus +0.55 N. The first zero crossing places a possible v4 stall about 0.65 mm short. In this same stress case a 20% force loss brings the new design to −0.04 N. Increasing guide friction to 0.60 also defeats both fresh springs. These scenarios are sensitivity tests, not real failure rates.

Centered load, arm-edge supports and plunger contact locations come from the preceding roller study. The calculation uses force and moment equilibrium on the assembly and plunger, assumes 1.24 g/cm³ density and updates spring mass. Pin friction coefficient is 0.20, guide and lip 0.40 (0.45 for heavy roll). A conservative drag allowance uses 0.40 times 1.10 times summed transverse spring-wall reaction to approximate sliding friction including wall angle. Actual sliding travel varies along the spring. The loaded model samples the last 9 mm after pin entry at 0.1 mm increments and interpolates spring forces. It omits inertia, entry alignment, dynamic friction, side load coupling, creep and wear. The sweep varies the assumed retained force and friction. The synthetic high spot is on the stock guide, measured radially from its surface.

## Numerical checks and limitations

Planar quadratic triangular elements follow the STL section. The nonlinear analysis uses an isotropic St Venant–Kirchhoff plane-stress approximation with assumed E = 1800 MPa and Poisson ratio 0.36. Flat pad faces stay aligned and translate toward one another. A unilateral penalty at the 128-sided bore and cup limits lateral bow. The straight cup extends conservatively over the flare. Predicted wall contact begins by the fitted position on the prototype, and the maximum numerical penetration is below 0.002 mm. Contact friction is postprocessed. Deformed node envelopes were checked against both cones. The boundary gap check excludes points within 3 mm of arc length and caps large clearances at 1.25 mm. No crossing occurred at the 11 sampled states. Reducing target triangle area from 0.24 to 0.09 mm² changed spring reaction by less than 0.05% at the compared states. This is a numerical check on one equilibrium path. Real pads can rotate and the spring can buckle out of plane or catch the cup.

Raw FE seat forces are 2.256 and 3.003 N. The comparison scales both force curves by the same factor, 2.2/2.256, to match the repository's approximate PETG reference. Raw FE stress is reported separately, with no force calibration. The stock FE peak exceeds the repository's 26 MPa beam estimate. Local bend geometry, wall restraint and end conditions differ. Use stress for relative comparison only. No yield, fatigue life, creep resistance or actual reliability is established.

## Physical check

Use identical PETG, flat orientation, thin-wall detection, 100% infill and the same settings on both. Inspect all bends for fused lines. Check actual spring force at pad separations of about 91.7 mm fitted and 80.7 mm during installation. Do not squeeze beyond the roller stop. Check unloaded return, then run stock, prototype and stock again with the same full roll and unchanged body, cap and plunger. Record unassisted flush seats within two seconds over ten releases per round, face gaps, rub marks, pin engagement and cap seating. Stop if a bend closes, buckles, cracks or rubs heavily. Repeat after 24 hours and one week installed. Keep stock if both perform equally or the prototype takes a set.

## Build and check

Run these commands from the repository root using the normal project dependencies. The separate output directory keeps the stock STLs intact. The profile controls geometry only. Choose PETG in the slicer.

```sh
python brass-stand-roller/build.py --spring-profile petg-30 --out-dir /tmp/roller-petg-30
python brass-stand-roller/spring-study/check.py
python scripts/check_parts.py --project brass-stand-roller
```

The first command produces four files. Use only the new spring. The second builds both profiles, compares them with the committed springs, counts the gaps, checks for single watertight solids and verifies identical output for the other three parts. The count of 30 gaps applies to the default stand dimensions. Changing pitch, preload or gap can change the count.

## Reproduce the analysis

The [v4 notes](../README.md#the-spring) supply the PETG calibration. The [168 g reference](https://epd-australasia.com/wp-content/uploads/2018/04/epd852-Tork-Purex-and-Sorbent-Toilet-Tissue.pdf#page=5) is the published net weight of a Purex Mega roll. The 300 g case is a stress test. Neither the friction values nor the defect were measured on a print.

The optional solver uses extra packages. From the repository root, in a Python 3.12 virtual environment, run the following. The calculation reads the two supplied STLs and writes its results in the current directory.

```sh
python -m pip install -r brass-stand-roller/spring-study/requirements.txt
study="$PWD/brass-stand-roller/spring-study"
mkdir -p /tmp/roller-analysis
cd /tmp/roller-analysis
python "$study/compare.py"
```

- [Forces and clearances](forces.csv) contain raw finite-element reactions at both mesh densities. Squeeze is measured from the relaxed roller, after the initial spring preload.
- [Return margins](margins.csv) show the calibrated minimum force and possible shortfall in 20 cases. A negative margin means static friction could hold the pin short.
- [Return traces](loaded-return.csv.gz) contain 91 positions per case. [Sensitivity sweep](sensitivity.csv.gz) contains 6,804 combinations of load, defect, friction and retained force. Both are gzip-compressed copies of the CSVs generated by the script.

The study uses fixed v4 dimensions and the supplied spring profiles. Changes to the other parts, materials or stand gap require revisiting the boundary conditions.
