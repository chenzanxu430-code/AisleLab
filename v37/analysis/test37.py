"""Synthetic acceptance boundaries, intentional corruption and weighting checks."""
import sys
import unittest
from types import SimpleNamespace

sys.dont_write_bytecode = True
from audit37 import F, G, T, M, FIELDS, Record, Ledger, audit_gate, audit_record, audit_delta, decision_pair
from verify37 import Daily, contrasts, gate_switch, gate_info, scopes, paired_info, NAMES


def candidate(**kw):
    base = Record(*([0] * len(FIELDS)))._replace(
        finish=240, vehicleJ=45000, facilityJ=40000, rush=90., p95=152, p99=160,
        maximum=170, steps=450, branches=4, reviews=3, attempt=1, candSix=1,
        candFinish=1, candEarly=24, candLate=8, candRush=0, candWorst=5, cap=5, accept=1)
    return base._replace(**kw)


class TestGate(unittest.TestCase):
    def test_threshold(self):
        audit_gate(M, candidate(), ())
        audit_gate(M, candidate(candEarly=23, cap=4, accept=0), ())
        audit_gate(M, candidate(candEarly=8, cap=3, candWorst=3), ())
        audit_gate(M, candidate(candEarly=120, cap=12), ())
        audit_gate(M, candidate(candFinish=-1, cap=3, candSix=0, accept=0), ())
        audit_gate(M, candidate(candEarly=0, candLate=0, candWorst=0, candFinish=0, cap=0), ())
        for x in (candidate(candEarly=23), candidate(candWorst=6), candidate(candRush=1),
                  candidate(candLate=25), candidate(candSix=0), candidate(accept=0)):
            with self.assertRaises(ValueError):
                audit_gate(M, x, ())

    def test_gate_only(self):
        rejected = candidate(candLate=25, accept=0)
        self.assertEqual(gate_info(rejected)[10], 1)
        audit_gate(M, rejected, ())
        audit_gate(T, rejected._replace(accept=1), ())
        blocked = candidate(candRush=1, accept=0)
        audit_gate(T, blocked, ())
        audit_gate(M, blocked, ())
        self.assertEqual(gate_info(blocked)[8], 1)
        decision_pair(candidate(), candidate(), SimpleNamespace(priority=10), ())
        with self.assertRaises(ValueError):
            decision_pair(candidate(), candidate(steps=449), SimpleNamespace(priority=10), ())

    def test_disagreement(self):
        base = candidate(candEarly=40, candLate=8, candWorst=7, cap=7)
        fixed = base._replace(cap=5, accept=0)
        audit_gate(M, base, ())
        audit_gate(T, fixed, ())
        row, high, low = gate_switch(base, fixed)
        self.assertEqual((row[:7], high, low), ((1,0,0,1,0,1,0), 14, 0))
        base = candidate(candEarly=4, candLate=6, candWorst=3, cap=2, accept=0)
        fixed = base._replace(cap=5, accept=1)
        audit_gate(M, base, ())
        audit_gate(T, fixed, ())
        row, high, low = gate_switch(base, fixed)
        self.assertEqual((row[-2:], high, low), ((1,1), 0, 6))

    def test_incomplete(self):
        timeout = candidate(timeout=1, cap=-1, accept=0, candSix=0, candFinish=0,
                            candEarly=0, candLate=0, candWorst=0)
        audit_gate(M, timeout, ())
        audit_gate(G, timeout._replace(cap=5), ())
        audit_gate(F, timeout._replace(timeout=0, attempt=0), ())
        with self.assertRaises(ValueError):
            audit_gate(M, timeout._replace(candEarly=1), ())
        with self.assertRaises(ValueError):
            audit_record(M, candidate(steps=801), SimpleNamespace(priority=10,last=20), ())

    def test_order_counters(self):
        same = candidate()
        audit_delta(same, same, Ledger(0,0,0,0,0,0), 10, ())
        moved = same._replace(rush=90.1)
        audit_delta(moved, same, Ledger(0,1,1,1,1,0), 10, ())
        with self.assertRaises(ValueError):
            audit_delta(moved, same, Ledger(0,1,0,1,1,0), 10, ())
        with self.assertRaises(ValueError):
            audit_delta(same._replace(p95=150), same, Ledger(0,1,0,2,2,0), 10, ())

    def test_time_weighting(self):
        first, second = Daily(), Daily()
        for day, rate in ((1, 8), (1, 8), (120, 2)):
            first.add(day, [rate]*len(NAMES))
            second.add(day, [6]*len(NAMES))
        for d in (first, second):
            d.finish()
        summary, stable = contrasts(first, second, ())
        self.assertEqual(first.means[0], 5)
        self.assertEqual(summary["delta_rate"], -1)
        self.assertEqual(stable["months"], 2)
        self.assertEqual(stable["omit_max_delta_rate"], 2)
        self.assertEqual(stable["omit_min_delta_rate"], -4)
        self.assertIn("dev", list(scopes(SimpleNamespace(day=120,outage=0), 5)))
        self.assertIn("joint", list(scopes(SimpleNamespace(day=121,outage=1), 6)))
        points = [0]*len(NAMES)
        report = paired_info((1,1,1,1,4,7), (2,2,2,2,3,6), points, points)
        self.assertEqual(report[:5], (False, False, True, True, True))
        self.assertEqual(report[9:11], (True, True))


if __name__ == "__main__":
    unittest.main()
