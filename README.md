# printing

3D-printed parts, one folder per project. Each project keeps the source that generates its parts, the STLs ready to slice, and any scans or renders used to design and check them. Parts are sized for a Bambu Lab X2D (256 × 256 × 260 mm bed, 0.4 mm nozzle).

## Projects

| Project | What |
|---|---|
| [`brass-stand-roller/`](brass-stand-roller/) | Spring-loaded toilet paper roller for a vintage brass stand, fitted from a phone LiDAR scan |
| [`gyro-rings/`](gyro-rings/) | Print-in-place gyroscope fidget: nested rings on cone pivots |
| [`tread/`](tread/) | Print-in-place tread fidget, shelved: the tread came off in every print, and a 3D model shows why (see its README) |
| [`planetary-fidget/`](planetary-fidget/) | Print-in-place planetary gear fidget with herringbone teeth (both prints failed; see gyro-rings instead) |
| [`cat-ring-holder/`](cat-ring-holder/) | A sleeping cat in a dish whose upright tail holds rings, in one colour or five |
| [`card-wrestler/`](card-wrestler/) | A cowboy wrestler who holds a gift card, with posable arms and a hat that clicks on |
| [`paper-tray/`](paper-tray/) | A stacking tray for letter paper that prints standing up, because it's too big to lie on the bed |
| [`tile-tray/`](tile-tray/) | A stacking tray for magnetic tiles, with a pocket for each of five shapes |
| [`unicorn-piggy-bank/`](unicorn-piggy-bank/) | Fixes for a MakerWorld unicorn piggy bank: a bottom cap that binds and stops short, supports in its thread, and sharp edges; made from your own download |

## Layout

```
<project>/
  README.md     What it is, how to print and fit it, what was checked
  build.py      Generates the parts; takes --out-dir plus sizing flags
  colour_plate.py  Slices a multi-colour plate, one mesh per colour (only some projects)
  out/          The STLs, committed so they can be sliced straight from the repo
  slice.json    Materials, parts and shared print settings for scripts/slice.py
  sliced/       Sliced .gcode.3mf files (not committed; rebuilt by scripts/slice.py)
  scan/         Source scans the design was measured from
  renders/      Fit and look checks
scripts/
  check_parts.py      Rebuilds a project and checks its parts against out/
  escape.py           Searches for a way a print-in-place part can come out, allowing for flex
  slice.py            Slices a project's parts onto one plate with the Bambu Studio command line
  presets.py          Bambu Studio's system presets as flat JSON, shared by slice.py and colour_plate.py
  print.py            Sends a sliced plate to the printer over the LAN and starts it
  bed.py              Checks through the printer's camera whether anything is on the bed
  watch.py            Watches a running print and stops with the reason when something needs a look
  bambu.py            Printer connection shared by print.py, bed.py and watch.py
```

A project that fixes a downloaded model whose licence doesn't allow sharing it has a script that reads your own download in place of `build.py`, and its `out/` isn't committed.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Models are built in Python with [manifold3d](https://github.com/elalish/manifold), which does the solid geometry, and [trimesh](https://github.com/mikedh/trimesh), which exports the STLs.

## Slicing and printing

`scripts/slice.py --project <project>` puts every part of the project on one plate and slices it once per material listed in `slice.json`, or only for the one given by `--material`. It writes `<project>/sliced/<project>-<material>.gcode.3mf`.
- **One plate, shared settings:** the parts print together with one set of settings, so `slice.json` should hold settings that suit the most demanding part. Bambu Studio's command line can't slice a project it has reloaded, which rules out per-part settings on a shared plate.
- **Two-nozzle plates:** keep the prime tower on. When a plate uses both nozzles, the idle nozzle stays hot, only 5 °C below printing temperature by default, and oozes while the other prints. The tower catches that ooze. A spool jar's sleeve printed without it (to save about two hours) came out with nicks and stray hairs in a vertical line where each layer restarted. For a part whose surface shows, print each colour as its own plate, so one nozzle prints it from start to finish.
- **Right nozzle:** a plate is sliced for the left nozzle unless you pass `--nozzle right`, for filament loaded on the right side. Bambu Studio's X2D profile runs the right nozzle with its "Bowden Standard" settings: outer walls at 50 mm/s instead of 200, and outer wall acceleration of 1,000 mm/s² instead of 5,000. The unicorn piggy bank's plate is predicted at 14 h 7 min on the right nozzle and 8 h 13 min on the left, so load a long print's filament on the left side when you can. The right nozzle can't reach the leftmost 20.5 mm of the plate.
- **Profiles:** it uses Bambu Studio's own system presets for the X2D: the 0.4 mm nozzle, 0.20 mm Standard, Bambu PLA Pure or PETG HF, and the Textured PEI plate. The overrides from `slice.json` are applied on top.
- **Requirement:** Bambu Studio must be installed in `/Applications`. Use `--studio` to point at it elsewhere.

### Printing over the LAN

`scripts/print.py --project <project>` sends the sliced plate straight to the printer and starts it, with no Bambu Studio. It re-slices first if the plate is older than its STLs or `slice.json`, for the same nozzle as before. For a project with a `colour_plate.py`, `--material` can also name one of that script's plates.

- **Printer setup:** the printer must be in LAN Only mode with Developer Mode on (Settings → WLAN), and have a USB drive in its port, formatted as a single FAT32 or exFAT partition. The plate is uploaded to that drive over FTPS and started over MQTT; the printer's internal storage can't be written over the LAN. Use a low-profile drive: the print head can hit a full-length one.
- **Access code:** the 8-character code from the printer's LAN Only screen, read from the environment variable `BAMBU_ACCESS_CODE` or, with `--keyvault <vault>/<secret>`, from Azure Key Vault.
- **Filament:** each AMS feeds one nozzle, and a plate is sliced for one. The script reads both and only uses a tray on the plate's nozzle: by default the first loaded with `--material` (default `pla`), or the one given by `--slot` (AMS unit × 4 + tray). `--external` uses the external spool on that side instead. It stops if nothing suitable is loaded. A plate can also use both nozzles, one filament each: pass `--slots` with one source per filament in order, an AMS slot or `ext` for the external spool on that filament's nozzle (for example `--slots 3,ext`).
- **Other flags:** `--status` shows the printer's state and loaded trays without sending anything. `--no-start` uploads only. `--remote-dir` uploads into a folder on the drive. `--printer` is the printer's host name or address: pass it or set `BAMBU_PRINTER`, or the script exits. The serial number is read from the printer's certificate; `--serial` or `BAMBU_SERIAL` overrides it. `--timelapse` and `--no-bed-leveling` set those print options.
- **Requirement:** `pip install -r requirements.txt` (for `paho-mqtt`).

It refuses to send while the printer is busy, or if `scripts/air.py` finds a wall that starts in mid-air (see [Checks](#checks)); `--allow-air` sends such a plate anyway. It waits until the printer reports the job as started.

To print from Bambu Studio instead, open the sliced file, pick the printer, and click Print plate, or Send to put it on the printer's storage. If it opens on Prepare, click Slice plate first. The job then shows in Bambu Handy's history for reprinting.

### Checking the bed

`scripts/bed.py` looks at the bed through the printer's camera and says whether anything is still on it. It turns the chamber light on if needed, takes one frame from the camera's RTSPS live view on port 322 (LAN live view must be on), and puts the light back. It saves the frame as `bed.jpg` with anything it found boxed in red. It exits 0 if the bed looks clear, 1 if something is on it, 2 if it couldn't tell and 3 if the build plate is not on the printer. It checks for the plate first, whatever `--region` and `--min-area` are: the bare heatbed is smooth and slightly blue, the plate is speckled and a warmer grey, and with no plate it says so and looks for nothing else. The check was set from one frame of a bare heatbed, so treat a surprise exit 3 as a prompt to look at the saved frame. Run it once a job has ended: the end G-code has lowered the bed by then, so the whole plate is in view. It never moves the bed.

```bash
python scripts/bed.py --learn    # once, with the bed empty and wiped
python scripts/bed.py
```

- **How it decides:** the textured plate is dark grey with little colour, so it looks for coloured or near-white patches on it, ignoring thin lines such as the plate's printed outlines.
- **The mask:** `--learn` records the bright spots that belong to the chamber, such as the sticker on the back wall, in `~/.config/printing/bed-mask.png` (`--mask` to change), and later checks ignore them. Learn again if the camera view changes.
- **Limits:** black, dark grey and plate-coloured prints barely stand out from the plate and can be missed, so look at the saved frame for those. `--image` checks a saved frame again. `--min-area` and `--region` tune what counts.
- **Printer and access code:** the same flags and environment variables as `print.py`.
- **Requirements:** `ffmpeg` on the path, plus `requirements.txt`.

### Watching a print

`scripts/watch.py` reads the printer's state every 45 seconds (`--interval`) and stops with one line saying why. It only reads, and never pauses or stops a print.

```bash
python scripts/watch.py                                # until the print ends or has a problem
python scripts/watch.py --layer 2 --photo first.jpg    # until layer 2 starts, then take a photo
python scripts/watch.py --minutes 60 --photo now.jpg   # the same, for an hour at most
```

- **Exit 0:** the print finished, reached `--layer`, or was still going when `--minutes` ran out. A reading that shows trouble or fails right at that limit is checked again first, so the watch can run a little over.
- **Exit 1:** the printer paused, stopped or failed, or reports an error or a health message, in two readings in a row.
- **Exit 2:** it had no reading for five minutes (`--blind-minutes`), or couldn't start. A watcher that can't see the printer says so instead of waiting on. The line gives the time of the last reading and, if there was one, the layer then.
- **Photo:** `--photo` saves a camera frame when the watch stops. It takes the frame with `bed.py`, so it needs `ffmpeg` and LAN live view, and any red boxes on the frame mean nothing during a print.
- **Printer and access code:** the same flags and environment variables as `print.py`.

## Checks

`.github/workflows/tests.yml` runs `scripts/check_parts.py` for every project with a `build.py`. A run fails if any part is not watertight or not in one piece, or if a committed STL no longer matches its source. A print-in-place part, printed as several separate bodies already fitted together, is listed under `print_in_place` in its project's `slice.json` with its number of bodies, and is checked for that number instead. After changing a `build.py`, rebuild its `out/` and commit the STLs with it. It also runs the scripts' own tests (`python -m unittest discover -s scripts`), which need no printer.

`scripts/air.py --plate <file>.gcode.3mf` reads a sliced plate layer by layer and reports every wall that has no plastic or support under it and either isn't joined to plastic that is held or reaches more than 8 mm (`--reach`) from it. `print.py` runs it before sending. It was written after the first tile tray, whose corner was printed in mid-air. Bambu Studio had warned that the tray had floating regions, but `slice.py` didn't pass its warnings on; it does now, on a line that starts with `WARN`. Run on the 39 plates we had, `air.py` reported that tray and no other.

The same workflow runs `scripts/escape.py` on every project (it needs `requirements-test.txt`). For each part, and each neighbour within 3 mm of it, a motion planner ([OMPL](https://ompl.kavrakilab.org)) holds the neighbour still and looks for any combination of sliding and turning that takes the part right away. It tries straight lines and two-move paths first (a planet slides into the middle of its ring, then lifts out), then plans. The part may push up to a set distance into the neighbour, which stands in for the plastic bending; that distance is raised until the part gets out. A part passes if at least one neighbour, on its own, holds it to 1 mm (`--need`). That is stricter than holding it in place among all its neighbours: a part caged by several loose parts together gets out once they shift. A project whose `slice.json` has a `"retired"` note, a design kept for the record that is known to come apart, is skipped.

Checked against earlier prints: the first tread's wheels, which fell out, get out at 0 mm. The planets from both planetary prints, which came out and then broke, get out with no flex at all. The gyro rings and the tread's links, which held, need 3 mm or more, and so do the tread's new axled wheels. By default the script stops at the first neighbour that holds a part at 1 mm, which takes a few minutes per project; `--profile` measures every neighbour across the `--flex` values. The search gives up after `--budget` seconds, so "held" means it found no way out in that time. It can't tell whether parts fuse in printing.

```sh
python scripts/escape.py --project tread
python scripts/escape.py --stl tread/out/tread.stl --rev <commit>   # an earlier version
```
