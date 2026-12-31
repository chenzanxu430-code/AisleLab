"""Small fixtures for boundary, budget and pairing checks."""
import sys
import unittest
from types import SimpleNamespace

sys.dont_write_bytecode = True
from audit40 import Record,Delay,audit,audit_delay,development,check_pre
from verify40 import paired,counts,costs,values,timing_rows
from stability40 import RelativeRisk,gain,percentile,block_sum,effects

TAG = (123,128,3,0,"fixture")
TASKS = [None]+[(0,0)]*172+[(0,1)]*20
ZERO = Delay(*([0]*12))
BASE = Record(300,5000,2000,65.,60,100,200,0,0,0,40,310,10,15,20,0,0,ZERO,ZERO,ZERO,ZERO)


def summary(durations):
    return Delay(0,len(durations),0,max(durations),sum(durations),0,
                 *(sum(v>t for v in durations) for t in (5,12,30,60,120)),1)


class Check(unittest.TestCase):
    def test_reconstruct_delays(self):
        from verify_orders40 import delays,service
        prior = [100]*192
        ready = [0]*192
        urgent = [1]+[0]*191
        altered = [221,221,220,105,106,95]+[100]*186
        d = delays(altered,prior,urgent)
        self.assertEqual((d["worstID"],d["over240"],d["over10"],d["sumEarly"]),(1,2,4,5))
        self.assertEqual((d["lateRush"],d["early"],d["late"]),(1,1,5))
        self.assertEqual(delays(prior,prior,urgent)["worstID"],0)
        self.assertEqual(service(altered,ready,urgent),
                         dict(finish=221,rush=221.,p95=100,p99=220,maximum=221))


    def test_thresholds(self):
        d = summary([5,6,12,13,30,31,60,61,120,121])
        self.assertEqual(d[6:11],(9,7,5,3,1))
        self.assertEqual(counts(d)[7:12],(9,7,5,3,1))
        audit_delay(BASE,BASE,d,20,TASKS,TAG)

    def test_corrupt_histogram_and_peak(self):
        d = summary([120])
        audit_delay(BASE,BASE,d,20,TASKS,TAG)
        for changed in (d._replace(over240=1),d._replace(sumLate=121),d._replace(sumLate=119),
                        d._replace(over10=0),d._replace(worstID=0),d._replace(worstID=192),
                        d._replace(lateRush=1),d._replace(worstID=193),d._replace(sumEarly=10)):
            with self.assertRaises(ValueError):
                audit_delay(BASE,BASE,changed,20,TASKS,TAG)

    def test_burst_shift(self):
        tasks = TASKS[:]
        tasks[1] = (9,0)
        x = BASE._replace(finish=201,maximum=180)
        audit_delay(x,x,summary([120]),20,tasks,TAG)
        with self.assertRaises(ValueError):
            audit_delay(x,x,summary([120]),20,tasks,(123,128,3,1,"fixture"))

    def test_physical_and_cost(self):
        key = TAG[:4]
        w = SimpleNamespace(last=60, priority=20)
        xs = [BASE]*9
        audit(key,w,TASKS,xs)
        for change in (dict(reviews=1,branches=2,steps=100),dict(clear=290),dict(steps=801),
                       dict(p99=59),dict(wait=100),dict(rush=65.025)):
            with self.assertRaises(ValueError):
                audit(key,w,TASKS,xs[:-1]+[BASE._replace(**change)])
        self.assertEqual(values(BASE)[:1],(64.,))
        self.assertAlmostEqual(values(BASE)[1],(5000/.9+2000)/691200)
        c = costs(BASE,20)
        self.assertEqual(paired(c,c)[:5],(False,True,False,False,False))
        self.assertEqual(paired((290,100,50,55,101,180,0),c)[:6],
                         (True,True,False,False,True,False))

    def test_assignment_boundaries(self):
        x=BASE._replace(pre95=60,pre99=90,premax=91,pre120=8,pre180=1)
        check_pre(x,172,TAG)
        for y in (x._replace(pre120=9),x._replace(pre180=2),x._replace(premax=90)):
            with self.assertRaises(ValueError):
                check_pre(y,172,TAG)

    def test_dominance(self):
        better = (1,1,1,1,1,1,800)
        worse = (1,1,1,2,1,1,0)
        self.assertEqual(paired(better,worse)[2:6],(True,False,False,False))
        self.assertEqual(paired(worse,better)[2:6],(False,True,False,False))
        self.assertEqual(paired(better,better)[2:6],(False,False,False,True))

    def test_partitions(self):
        self.assertTrue(development(972128,12,8))
        self.assertTrue(development(974517,478,8))
        self.assertTrue(development(123,120,5))
        self.assertFalse(development(123,121,5))
        self.assertFalse(development(123,120,6))

    def test_month_sums(self):
        # Two represented dates in one month, one in the other. Dividing by
        # three rather than two preserves the target per-day weighting.
        a,b = (110,9,18,50,70,80,10,20,30),(100,10,21,49,70,81,11,19,33)
        heavy = block_sum([a+b+(1,),a+b+(1,)])
        light = b+b+(1,)
        x = effects(block_sum([heavy,light]),[(0,1)])
        self.assertAlmostEqual(x[0],100/15)
        self.assertEqual(x[2],2.)
        self.assertEqual(gain(a,b),(10.,10.,3.,-1.,0.,1.,1.,-1.,3.))
        self.assertAlmostEqual(percentile([1,5,9],.125),2.)

    def test_pooled_risk(self):
        histogram = RelativeRisk()
        one = [1]*5
        zero = [0]*5
        histogram.add("2001-01",1,one,zero)
        histogram.add("2001-01",2,one,zero)
        histogram.add("2001-02",3,zero,one)
        rows = list(histogram.summary("fixture",0,71,"Main38"))
        self.assertAlmostEqual(rows[-1]["saved_per_100k"],1e5/576)
        self.assertLess(rows[-1]["omit_min"],0.)
        self.assertGreater(rows[-1]["omit_max"],0.)
        self.assertEqual(rows[0]["ref_only_shifts"],2)
        self.assertEqual(rows[-1]["threshold_s"],240)

    def test_paired_clock(self):
        times = (8000,4000,5000,5000,5000,5000,13000,5300,2000)
        samples = [(p,i<dev,False,times) for p,n,dev in ((0,192,33),(1,160,28)) for i in range(n)]
        samples += [(1,False,True,times)]*32
        samples = [(*s,20,[BASE]*9) for s in samples]
        row = next(r for r in timing_rows(samples) if r["scope"]=="test" and r["sample"]=="active"
                   and r["model"]=="Main40" and r["reference"]=="Carry36")
        self.assertEqual((row["pareto_seven"],row["dominated_seven"]),(291,0))
        self.assertEqual((row["faster"],row["total_saving_pct"],row["mean_us"]),(291,75,.5))


if __name__=="__main__":
    unittest.main()
