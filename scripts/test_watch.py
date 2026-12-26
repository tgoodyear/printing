"""python -m unittest discover -s scripts"""
import unittest

from watch import Reader, watch


def state(gcode="RUNNING", layer=1, error=0, hms=()):
    return {"gcode_state": gcode, "layer_num": layer, "total_layer_num": 42, "mc_percent": 5,
            "mc_remaining_time": 100, "print_error": error, "hms": list(hms)}


LOST = ConnectionError("no route")


def run(readings, **kw):
    """Watch a list of readings, 60 s apart; the last one repeats."""
    clock, left = [0.0], list(readings)

    def read():
        r = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(r, Exception):
            raise r
        return r

    def sleep(_):
        clock[0] += 60
        if clock[0] > 86400:
            raise AssertionError("the watch never stopped")

    return watch(read, now=lambda: clock[0], sleep=sleep, **kw), clock[0] / 60


class Watch(unittest.TestCase):
    def test_finish(self):
        (code, why), _ = run([state(), state(), state("FINISH", 42)])
        self.assertEqual(code, 0)
        self.assertIn("finished", why)

    def test_layer(self):
        (code, why), minutes = run([state("PREPARE", 0), state(layer=1), state(layer=2)], layer=2)
        self.assertEqual((code, minutes), (0, 2))
        self.assertIn("reached layer 2", why)

    def test_time_limit(self):
        (code, why), minutes = run([state()], minutes=30)
        self.assertEqual((code, minutes), (0, 30))
        self.assertIn("still going", why)

    def test_pause_needs_two_readings(self):
        (code, _), _ = run([state("PAUSE"), state(), state("FINISH", 42)])
        self.assertEqual(code, 0)
        (code, why), minutes = run([state(), state("PAUSE")])
        self.assertEqual((code, minutes), (1, 2))
        self.assertIn("PAUSE", why)

    def test_errors(self):
        self.assertEqual(run([state(error=83918896)])[0][0], 1)
        self.assertEqual(run([state(hms=[{"attr": 1, "code": 2}])])[0][0], 1)
        self.assertEqual(run([state("FAILED")])[0][0], 1)

    def test_error_on_a_finished_print(self):
        self.assertEqual(run([state("FINISH", 42, error=5)])[0][0], 1)

    def test_blind(self):
        """No reading for the blind limit stops the watch, with or without a time limit."""
        (code, why), minutes = run([state(layer=7), LOST], blind_minutes=5, minutes=240)
        self.assertEqual((code, minutes), (2, 5))
        self.assertIn("no route", why)
        self.assertIn("layer 7", why)
        self.assertEqual(run([LOST], blind_minutes=5), run([LOST], blind_minutes=5, minutes=240))

    def test_short_gap(self):
        (code, _), _ = run([state(), LOST, LOST, state(), LOST, LOST, state("FINISH", 42)], blind_minutes=5)
        self.assertEqual(code, 0)

    def test_time_runs_out_blind(self):
        self.assertEqual(run([state(), LOST], blind_minutes=60, minutes=10)[0][0], 2)


class Reconnect(unittest.TestCase):
    def test_new_connection_after_a_failure(self):
        opened, closed = [], []

        class Fake:
            def __init__(self):
                opened.append(self)

            def refresh(self):
                if len(opened) == 1:
                    raise SystemExit("the printer did not report its state")
                return state()

            def close(self):
                closed.append(self)

        read = Reader(Fake)
        with self.assertRaisesRegex(ConnectionError, "did not report"):
            read()
        self.assertEqual(read()["gcode_state"], "RUNNING")
        self.assertEqual((len(opened), len(closed)), (2, 1))


if __name__ == "__main__":
    unittest.main()
