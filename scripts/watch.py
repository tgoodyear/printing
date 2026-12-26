"""Watch a running print and stop with the reason when something needs a look.

    python scripts/watch.py                                # until the print ends or has a problem
    python scripts/watch.py --layer 2 --photo first.jpg    # until layer 2 starts, then take a photo
    python scripts/watch.py --minutes 60 --photo now.jpg   # the same, for an hour at most

It reads the printer's state over MQTT every --interval seconds and prints one
line when it stops:

    exit 0  the print finished, --layer was reached, or --minutes ran out with
            the print still going (a reading that shows trouble or fails right
            then is checked again first)
    exit 1  the printer paused, stopped or failed, or reports an error or a
            health message, in two readings in a row
    exit 2  no reading for --blind-minutes, so nothing is known about the
            print since the time it names; or the watcher couldn't start

The last one matters most: a watcher that can't see the printer must say so
rather than wait on. --photo saves a camera frame through bed.py when it stops.

It only reads. It never pauses, resumes or stops a print.
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from bambu import Printer, access_code, add_printer_args, check_printer_args

GOING = ("RUNNING", "PREPARE", "SLICING")


class Reader:
    """One reading of the printer's state per call, reconnecting after a failure."""

    def __init__(self, connect):
        self.connect, self.printer = connect, None

    def __call__(self):
        try:
            if self.printer is None:
                self.printer = self.connect()
            return self.printer.refresh()
        # Whatever went wrong (no route, refused, no report), the print can't be seen.
        # bambu.py's helpers exit with a message, so SystemExit is one of them.
        except (Exception, SystemExit) as e:
            self.close()
            raise ConnectionError(str(e) or type(e).__name__) from e

    def close(self):
        if self.printer is not None:
            self.printer.close()
            self.printer = None


def trouble(state):
    """What is wrong in this reading, or None."""
    if state.get("gcode_state") not in (*GOING, "FINISH"):
        return f"the printer is {state.get('gcode_state', 'in an unknown state')}"
    if state.get("print_error"):
        return f"the printer reports error {state['print_error']}"
    if state.get("hms"):
        return f"the printer reports {len(state['hms'])} health message(s): {state['hms']}"
    return None


def progress(state):
    return (f"{state.get('gcode_state', '?')}, layer {state.get('layer_num', '?')} of "
            f"{state.get('total_layer_num', '?')}, {state.get('mc_percent', '?')}%, "
            f"{state.get('mc_remaining_time', '?')} min left")


def watch(read, layer=None, minutes=None, blind_minutes=5, interval=45, now=time.time, sleep=time.sleep):
    """(exit code, why) once there is something to say. read() returns a state or raises ConnectionError."""
    # A troubled or failed reading at the time limit is not an answer yet: the watch runs on
    # until the next good one, a second troubled one, or the blind limit.
    start = seen = now()
    last, bad = None, 0
    while True:
        try:
            state, problem = read(), None
        except ConnectionError as e:
            state, problem = None, str(e)
        t = now()
        out_of_time = minutes is not None and t - start >= minutes * 60
        if state is None:
            if t - seen >= blind_minutes * 60:
                since = datetime.fromtimestamp(seen).strftime("%-I:%M %p")
                before = f"; last seen {progress(last)}" if last else ""
                return 2, f"can't see the printer since {since} ({problem}){before}"
        else:
            seen, last = t, state
            wrong = trouble(state)
            bad = bad + 1 if wrong else 0
            if bad >= 2:
                return 1, f"{wrong}; {progress(state)}"
            if not wrong:
                if state["gcode_state"] == "FINISH":
                    return 0, f"finished; {progress(state)}"
                if layer is not None and state["gcode_state"] == "RUNNING" and state.get("layer_num", 0) >= layer:
                    return 0, f"reached layer {layer}; {progress(state)}"
                if out_of_time:
                    return 0, f"still going after {minutes:g} min; {progress(state)}"
        # Wake for a last try when the blind limit is up, however long the interval is.
        sleep(min(interval, max(1, seen + blind_minutes * 60 - now())))


def photo(a, code):
    """Save a camera frame with bed.py. Its verdict on the bed means nothing during a print.

    A failed photo is reported but never changes what the watch found.
    """
    cmd = [sys.executable, str(Path(__file__).with_name("bed.py")), "--printer", a.printer, "--out", a.photo]
    if a.serial:
        cmd += ["--serial", a.serial]
    try:
        Path(a.photo).unlink(missing_ok=True)  # an old frame must not pass for a new one
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                           env={**os.environ, "BAMBU_ACCESS_CODE": code})
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"no photo: {e}")
        return
    if Path(a.photo).exists():
        print(f"photo saved to {a.photo}")
    else:
        print(f"no photo: {(r.stderr or r.stdout).strip()}")


def main():
    p = argparse.ArgumentParser(description="Watch a running print and stop with the reason when something needs a look.")
    add_printer_args(p)
    p.add_argument("--layer", type=int, help="stop when this layer starts")
    p.add_argument("--minutes", type=float, help="stop after this long even if all is well; default: no limit")
    p.add_argument("--blind-minutes", type=float, default=5, help="stop after this long without a reading")
    p.add_argument("--interval", type=float, default=45, help="seconds between readings")
    p.add_argument("--photo", help="save a camera frame here when the watch stops")
    a = p.parse_args()
    check_printer_args(p, a)
    try:
        code = access_code(a.keyvault)
    except SystemExit as e:
        print(e.code, file=sys.stderr)
        sys.exit(2)
    reader = Reader(lambda: Printer(a.printer, code, a.serial))
    try:
        status, why = watch(reader, a.layer, a.minutes, a.blind_minutes, a.interval)
    finally:
        reader.close()
    print(f"{datetime.now():%-I:%M %p} {why}", flush=True)
    if a.photo:
        photo(a, code)
    sys.exit(status)


if __name__ == "__main__":
    main()
