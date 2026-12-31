"""Small counterexamples for the verifier. Uses fictional episode summaries."""
import unittest

from audit36 import Trace, Window, audit, metrics
from verify36 import Group, counters


class ReplayChecks(unittest.TestCase):
    def setUp(self):
        self.w = Window(day=1, extra=0, clean=0, outage=0, changed=1, priority=10, last=50)
        f = Trace(230, 2400000, 3000000, 71., 145, 170, 201, 2, 500, 1, 4, 56,
                  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1)
        c = f._replace(steps=380, work=44, hits=1, saved=120)
        self.held = c._replace(steps=480, work=52, reviews=3, hits=2, spent=100, attempt=1)
        self.improved = self.held._replace(vehicleJ=2399000, accept=1, overrides=2, same=0,
                                           early=1, late=1, worst=5, sumLate=5, sumEarly=6)
        self.row = f, c, self.improved, self.improved

    def check(self, row):
        audit((1, 32, 1, 0), self.w, row, self.row[0][:12])

    def test_threshold(self):
        f, c, u, g = self.row
        self.check(self.row)
        self.check((f, c, u._replace(worst=6, sumLate=6), self.held))
        self.check((f, c, u._replace(lateRush=1, sumEarly=5), self.held))
        timeout = self.held._replace(spent=120, steps=500, timeout=1)
        self.check((f, c, timeout, timeout))

    def test_rejections(self):
        faults = ((0, {"vehicleJ": 2400001}), (0, {"same": 0}), (1, {"hits": 0}),
                  (1, {"saved": 119}), (1, {"steps": 381}), (1, {"work": 56}),
                  (1, {"p99": 171}), (1, {"facilityJ": 3000001}), (1, {"eligible": 3}),
                  (2, {"timeout": 1}), (2, {"work": 56}), (2, {"same": 1}),
                  (2, {"sumLate": 2}), (2, {"accept": 0}), (3, {"lateRush": 1}),
                  (3, {"spent": 121}), (3, {"overrides": 1}), (3, {"p95": 180}),
                  (3, {"reviews": 4}))
        for i, update in faults:
            with self.subTest(i=i, update=update), self.assertRaises(ValueError):
                row = list(self.row)
                row[i] = row[i]._replace(**update)
                self.check(row)
        for change in ({"worst": 6, "sumLate": 6}, {"lateRush": 1},
                       {"p95": 146}, {"p99": 171}, {"maximum": 202}, {"rush": 72.},
                       {"finish": 231}, {"vehicleJ": 2400100}, {"vehicleJ": 2400000}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bad = self.improved._replace(**change)
                self.check((*self.row[:2], bad, bad))

    def test_day_weights(self):
        f, c, _, _ = self.row
        group = Group()
        for seed, day, x in ((1, 1, c), (2, 1, c), (3, 2, f)):
            group.add(seed, day, metrics(x), counters(x, f), x.worst)
        rec, raw = group.summarize("example", 32, 0, "example")
        self.assertEqual(rec["steps"], 440)
        self.assertEqual(raw["steps"], 1260)
        self.assertEqual(raw["total_steps_saved_pct"], 16)


if __name__ == "__main__":
    unittest.main()
