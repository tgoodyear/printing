"""Bambu Studio's system presets as flat JSON, for its command line.

The presets come from the app bundle, with their "inherits" chains and "include" templates
merged in and a project's overrides applied on top. Shared by slice.py and the projects'
colour_plate.py scripts.
"""
import json
from pathlib import Path

META = {"name", "inherits", "include", "instantiation", "type", "from", "setting_id"}


def index(studio, kind):
    """Every preset of a kind ("machine", "process" or "filament") in the app bundle, by name."""
    out = {}
    for f in (Path(studio) / "Contents/Resources/profiles/BBL" / kind).glob("*.json"):
        try:
            d = json.loads(f.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if "name" in d:
            out[d["name"]] = d
    return out


def resolve(idx, name):
    """A preset with its "inherits" chain and its "include" templates merged in.

    The X2D machine preset takes its start, end, layer-change, timelapse and
    filament-change G-code from "include"d template presets (Bambu Studio reads
    the key in PresetBundle.cpp). Without them the CLI falls back to generic
    G-code that never loads filament from the AMS or picks an extruder.
    """
    d = idx[name]
    merged = resolve(idx, d["inherits"]) if d.get("inherits") else {}
    for inc in d.get("include", []):
        merged.update({k: v for k, v in resolve(idx, inc).items() if k not in META})
    merged.update(d)
    merged.pop("include", None)
    return merged


def flat(studio, kind, name, overrides=None, rename=None):
    """One preset, ready to write out for --load-settings or --load-filaments. An override of a
    setting that is a list in the preset fills the whole list. Overridden presets need a name of
    their own (`rename`), and so does each filament on a plate that uses one preset twice."""
    d = resolve(index(studio, kind), name)
    d.pop("inherits", None)
    for k, v in (overrides or {}).items():
        old = d.get(k)
        d[k] = [v] * len(old) if isinstance(old, list) else v
    if overrides:
        d["from"] = "User"
        d["name"] = rename or f"{name} (changed)"
        d.pop("setting_id", None)
    return d
