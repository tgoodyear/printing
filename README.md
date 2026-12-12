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
  scan/         Source scans the design was measured from
  renders/      Fit and look checks
scripts/
  check_parts.py   Rebuilds a project and checks its parts against out/
```

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Models are built in Python with [manifold3d](https://github.com/elalish/manifold), which does the solid geometry, and [trimesh](https://github.com/mikedh/trimesh), which exports the STLs.

## Checks

`.github/workflows/tests.yml` runs `scripts/check_parts.py` for every project with a `build.py`. A run fails if any part is not watertight or not in one piece, or if a committed STL no longer matches its source. After changing a `build.py`, rebuild its `out/` and commit the STLs with it.
