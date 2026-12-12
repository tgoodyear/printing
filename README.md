# printing

3D-printed parts, one folder per project. Each project keeps the source that generates its parts, the STLs ready to slice, and any scans or renders used to design and check them. Parts are sized for a Bambu Lab X2D (256 × 256 × 260 mm bed, 0.4 mm nozzle).

## Projects

| Project | What |
|---|---|
| [`brass-stand-roller/`](brass-stand-roller/) | Spring-loaded toilet paper roller for a vintage brass stand, fitted from a phone LiDAR scan |

## Layout

```
<project>/
  README.md     What it is, how to print and fit it, what was checked
  build.py      Generates the parts; takes --out-dir plus sizing flags
  out/          The STLs, committed so they can be sliced straight from the repo
  slice.json    Materials, parts and shared print settings for scripts/slice.py
  sliced/       Sliced .gcode.3mf files (not committed; rebuilt by scripts/slice.py)
  scan/         Source scans the design was measured from
  renders/      Fit and look checks
scripts/
  check_parts.py      Rebuilds a project and checks its parts against out/
  slice.py            Slices a project's parts onto one plate with the Bambu Studio command line
```

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Models are built in Python with [manifold3d](https://github.com/elalish/manifold), which does the solid geometry, and [trimesh](https://github.com/mikedh/trimesh), which exports the STLs.

## Slicing and printing

`scripts/slice.py --project <project>` puts every part of the project on one plate and slices it once per material listed in `slice.json`. It writes `<project>/sliced/<project>-<material>.gcode.3mf`.
- **One plate, shared settings:** the parts print together with one set of settings, so `slice.json` should hold settings that suit the most demanding part. Bambu Studio's command line can't slice a project it has reloaded, which rules out per-part settings on a shared plate.
- **Profiles:** it uses Bambu Studio's own system presets for the X2D: the 0.4 mm nozzle, 0.20 mm Standard, Bambu PLA Pure or PETG HF, and the Textured PEI plate. The overrides from `slice.json` are applied on top.
- **Requirement:** Bambu Studio must be installed in `/Applications`. Use `--studio` to point at it elsewhere.

To print, open the sliced file in Bambu Studio, pick the printer, and click Print plate, or Send to put it on the printer's storage. If it opens on Prepare, click Slice plate first. The job then shows in Bambu Handy's history for reprinting.

## Checks

`.github/workflows/tests.yml` runs `scripts/check_parts.py` for every project with a `build.py`. A run fails if any part is not watertight or not in one piece, or if a committed STL no longer matches its source. After changing a `build.py`, rebuild its `out/` and commit the STLs with it.
