"""Recompute paired evidence for the 128-robot V40 replay offline."""
import argparse
import csv
import io
import math
from operator import add
import sys
from collections import defaultdict
from statistics import median

sys.dont_write_bytecode = True
from audit40 import (HERE, DATES, NAMES, COUNTS, G, H, V, C, A, B, D, E, F, THRESHOLDS,
                     INSPECTED, REPEATS, development, episodes, require)
from stability40 import RelativeRisk, METRICS, gain, sensitivity, percentile

VARS = ("rate", "wh", "rush_s", "p95_s", "p99_s", "maximum_s", "pre95_s",
        "pre99_s", "premax_s", "steps", "branches",
        "reviews", "wait_s", "finish_s", "clear_s", "drive_wh", "facility_wh", "pre120", "pre180")
CORE = ((F,G),(F,H),(F,V),(F,C))
PAIRS = CORE + ((F,A),(F,B),(F,D),(F,E))
LEDGERS = tuple((k,j) for k in (F,A,B,D,E) for j in (G,H,V,C))+((H,G),(V,G),(C,G))
DETAIL = ("all","dev","test","joint","inspected")
CUTS = ("test_fault","test_clear")+tuple("test_L"+str(i) for i in range(1,9))
SCOPES = DETAIL+CUTS
WINS = ("win_three","hold_three","pareto_six","dominated_six","mixed_six","tie_six","any_loss","p95_win_p99_loss",
        "fewer_steps","more_steps") + tuple(sign+"_"+v for v in VARS[:6] for sign in ("win","lose"))
LIMITS = [2*t for t in THRESHOLDS]
TOTALS = ("early", "late", "late_urgent", "delay_s", "advance_s", "shifts_late",
          "shifts_late_urgent")+tuple("orders_gt_"+str(t)+"s" for t in LIMITS)+tuple(
          "shifts_gt_"+str(t)+"s" for t in LIMITS)


def scopes(seed,w,layout):
    yield "all"
    if development(seed,w.day,layout):
        yield "dev"
        if seed in INSPECTED:
            yield "inspected"
        return
    yield "test"
    yield "test_L"+str(layout)
    yield "test_fault" if w.outage else "test_clear"
    if w.day>120 and layout>5:
        yield "joint"


def values(x):
    drive = x.vehicleJ/(.9*3600*192)
    facility = x.facilityJ/(3600*192)
    return (19200/x.finish,drive+facility,2*x.rush,2*x.p95,2*x.p99,2*x.maximum,
            2*x.pre95,2*x.pre99,2*x.premax,x.steps,x.branches,x.reviews,2*x.wait,
            2*x.finish,2*x.clear,drive,facility,x.pre120,x.pre180)


def costs(x,priority):
    # All six costs minimize. Integer numerators make exact ties reproducible.
    return (x.finish,10*x.vehicleJ+9*x.facilityJ,round(priority*x.rush),
            x.p95,x.p99,x.maximum,x.steps)


def paired(a,b):
    sign = [(x<y)-(x>y) for x,y in zip(a,b)]
    lo, hi = min(sign[:6]), max(sign[:6])
    return (min(sign[:3])>0,min(sign[:3])>=0,lo>=0 and hi>0,hi<=0 and lo<0,
            lo<0<hi,lo==hi==0,
            lo<0,sign[3]>0>sign[4],sign[6]>0,sign[6]<0,
            *(flag for s in sign[:6] for flag in (s>0,s<0)))


def counts(d):
    return (d.early,d.late,d.lateRush,2*d.sumLate,2*d.sumEarly,d.late>0,d.lateRush>0,
            *d[6:11],*(x>0 for x in d[6:11]))


def accumulate(bucket, vals):
    bucket[:] = map(add,bucket,vals)


def model_rows(pair):
    return dict(model=NAMES[pair[0]],reference=NAMES[pair[1]])


def avg(rows):
    return [math.fsum(col)/len(rows) for col in zip(*rows)]


class Pool:
    def __init__(self,scope):
        self.days = defaultdict(lambda: [0]+[[0.]*len(VARS) for _ in NAMES])
        self.matches = {pair:[0]*len(WINS) for pair in (PAIRS if scope in DETAIL else CORE)}
        self.counts = {pair:[0]*len(TOTALS) for pair in (LEDGERS if scope in DETAIL else CORE)}
        self.peak = {pair:(0,0,0,0,0,0) for pair in self.counts}
        self.risk = {i:RelativeRisk() for i in (H,V,C)} if scope in ("test","joint") else {}
        self.runs = self.urgent = 0
        self.seeds = set()
        self.max_steps = [0]*len(NAMES)
        self.active = [0]*len(NAMES)
        self.total_steps = [0]*len(NAMES)
        self.wait120 = [0]*len(NAMES)
        self.wait180 = [0]*len(NAMES)
        self.max_pre = [0]*len(NAMES)

    def add(self,key,w,xs,orders,points,wins,diffs):
        seed,_,layout,_ = key
        for i,risk in self.risk.items():
            risk.add(DATES[w.day][:7],w.day,xs[i].g[6:11],xs[F].g[6:11])
        self.seeds.add(seed)
        self.runs += 1
        self.urgent += w.priority
        group = self.days[w.day]
        group[0] += 1
        for i,x in enumerate(xs):
            accumulate(group[i+1],points[i])
            self.max_steps[i] = max(self.max_steps[i],x.steps)
            self.active[i] += x.reviews>0
            self.total_steps[i] += x.steps
            self.wait120[i] += x.pre120
            self.wait180[i] += x.pre180
            self.max_pre[i] = max(self.max_pre[i],2*x.premax)
        for k,bucket in self.matches.items():
            accumulate(bucket,wins[k])
        for k,bucket in self.counts.items():
            d,totals = diffs[k]
            accumulate(bucket,totals)
            if d.worst*2 > self.peak[k][0]:
                self.peak[k] = (d.worst*2,seed,w.day,layout,d.worstID,orders[d.worstID][1])

    def finish(self,scope,pulse,out):
        key = dict(scope=scope,pulse=pulse,days=len(self.days),seeds=len(self.seeds),runs=self.runs)
        daily = {day:{name:[x/row[0] for x in group] for name,group in zip(NAMES,row[1:])}
                 for day,row in sorted(self.days.items())}
        self.days.clear()
        means = [avg([rows[name] for rows in daily.values()]) for name in NAMES]
        for i,name in enumerate(NAMES):
            out["metrics"].append(dict(**key,model=name,**dict(zip(VARS,means[i])),
                                       active_reviews=self.active[i],max_steps=self.max_steps[i],
                                       total_steps=self.total_steps[i],ordinary=192*self.runs-self.urgent,
                                       total_pre120=self.wait120[i],total_pre180=self.wait180[i],
                                       peak_pre_s=self.max_pre[i]))
        for pair,bucket in self.matches.items():
            i,j = pair
            a,b = means[i],means[j]
            changes = {"delta_"+v:x-y for v,x,y in zip(VARS,a,b)}
            wins = dict(zip(WINS,bucket))
            require(wins["pareto_six"]+wins["tie_six"]+wins["any_loss"]==self.runs,"Pair counts")
            require(wins["dominated_six"]+wins["mixed_six"]==wins["any_loss"],"Dominance counts")
            for item in ("pareto_six","dominated_six","mixed_six","tie_six"):
                wins[item+"_pct"] = 100*wins[item]/self.runs
            days = [[(x-y)*(1 if k==0 else -1) for k,(x,y) in enumerate(
                zip(rows[NAMES[i]][:6],rows[NAMES[j]][:6]))] for rows in daily.values()]
            for k,v in enumerate(VARS[:6]):
                wins["days_win_"+v] = sum(row[k]>1e-9 for row in days)
                wins["days_lose_"+v] = sum(row[k]< -1e-9 for row in days)
            wins["days_pareto_six"] = sum(min(row)>=-1e-9 and max(row)>1e-9 for row in days)
            wins["days_dominated_six"] = sum(max(row)<=1e-9 and min(row)<-1e-9 for row in days)
            wins["days_win_three"] = sum(min(v[:3])>1e-9 for v in days)
            out["paired"].append(dict(**key,**model_rows(pair),
                throughput_gain_pct=100*(a[0]-b[0])/b[0],energy_saving_pct=100*(b[1]-a[1])/b[1],
                urgent_saved_s=b[2]-a[2],**changes,**wins))
        for pair,bucket in self.counts.items():
            peak = dict(zip(("worst_s","peak_seed","peak_day","peak_layout","peak_line","peak_urgent"),
                            self.peak[pair]))
            item = dict(zip(TOTALS,bucket))
            out["orders"].append(dict(**key,**model_rows(pair),orders=self.runs*192,
                urgent=self.urgent,**item,**peak,per_100k_gt_240s=item["orders_gt_240s"]*1e5/(192*self.runs)))
        if scope in ("test","joint"):
            seed = 400000+2*int(scope=="joint")+pulse
            pairs = [(NAMES[i],NAMES[j]) for i,j in CORE]
            stability = sensitivity(daily,DATES,scope,pulse,pairs,seed)
            for k,r in enumerate(stability):
                i,j = CORE[k//len(METRICS)]
                expected = gain(means[i],means[j])[k%len(METRICS)]
                require(abs(r["estimate"]-expected)<1e-8,"Month aggregation")
            out["stability"].extend(stability)
            for i,risk in self.risk.items():
                for j,r in enumerate(risk.summary(scope,pulse,seed,NAMES[i])):
                    require(r["ref_orders"]==self.counts[i,G][j+7] and
                            r["model_orders"]==self.counts[F,G][j+7] and
                            r["orders"]==192*self.runs,"Pooled risk")
                    out["risk"].append(r)


def timing_rows(samples):
    rows = []
    require(len(samples)==384,"Clock rows")
    # Only measured cases can support claims on the seventh dimension.
    records = [(p,dev,dup,(ticks,[costs(x,u)[:6] for x in xs]))
               for p,dev,dup,ticks,u,xs in samples]
    for scope,target in (("all",(192,160)),("test",(159,132))):
        scored = [(p,t) for p,dev,dup,t in records if not dup and (scope=="all" or not dev)]
        for label,desired,data in [
                ("raw",384,[t for _,_,_,t in records]),
                ("active",sum(target),[t for p,t in scored]),
                ("natural",target[0],[t for p,t in scored if not p]),
                ("burst",target[1],[t for p,t in scored if p])]:
            if label=="raw" and scope!="all":
                continue
            n = len(data)
            require(n==desired,"Timing coverage",(scope,label))
            for i,j in PAIRS:
                a = [t[i]/(REPEATS*1000) for t,_ in data]
                b = [t[j]/(REPEATS*1000) for t,_ in data]
                diff = [x-y for x,y in zip(a,b)]
                ratios = [100*(y-x)/y for x,y in zip(a,b)]
                counts7 = [0]*4
                for ns,c in data:
                    d = [y-x for x,y in zip(c[i],c[j])]+[ns[j]-ns[i]]
                    both,opposite = min(d),max(d)
                    idx = (0 if both>=0 and opposite>0 else 1 if opposite<=0 and both<0
                           else 2 if both<0<opposite else 3)
                    counts7[idx] += 1
                rows.append(dict(scope=scope,sample=label,**model_rows((i,j)),runs=n,repeats=REPEATS,
                      mean_us=math.fsum(a)/n,reference_us=math.fsum(b)/n,median_us=median(a),
                      reference_median_us=median(b),p95_us=percentile(sorted(a),.95),
                      reference_p95_us=percentile(sorted(b),.95),
                      total_saving_pct=-100*math.fsum(diff)/math.fsum(b),
                      median_pair_saving_pct=median(ratios),median_pair_delta_us=median(diff),
                      faster=sum(x<0 for x in diff),slower=sum(x>0 for x in diff),ties=diff.count(0),
                      pareto_seven=counts7[0],dominated_seven=counts7[1],mixed_seven=counts7[2],
                      tie_seven=counts7[3],pareto_seven_pct=100*counts7[0]/n,
                      dominated_seven_pct=100*counts7[1]/n))
    return rows


def calculate(clock):
    timing = [] if clock else None
    pools = {(scope,p):Pool(scope) for scope in SCOPES for p in (0,1)}
    for key,w,tasks,xs in episodes(timing):
        seed,_,layout,p = key
        points = list(map(values,xs))
        comparisons = [costs(x,w.priority) for x in xs]
        wins = {(i,j):paired(comparisons[i],comparisons[j]) for i,j in PAIRS}
        diffs = {}
        for i,j in LEDGERS:
            d = xs[i][-4+j]
            diffs[i,j] = (d,counts(d))
        for scope in scopes(seed,w,layout):
            pools[scope,p].add(key,w,xs,tasks,points,wins,diffs)
    out = defaultdict(list)
    for p in (0,1):
        for scope,counts_by_release in COUNTS.items():
            require(pools[scope,p].runs==counts_by_release[p], "Cohort size",(scope,p))
        require(sum(pools["test_L"+str(i),p].runs for i in range(1,9))==pools["test",p].runs and
                pools["test_fault",p].runs+pools["test_clear",p].runs==pools["test",p].runs,
                "Evaluation partition",p)
    for (scope,p),pool in pools.items():
        pool.finish(scope,p,out)
    # The evaluation split changed, but the full deduplicated population
    # did not. Its archived date means are an independent denominator check.
    controls = {(r["model"],r["pulse"]):r for r in out["metrics"]
                if r["scope"]=="all" and r["model"] in NAMES[:4]}
    with (HERE.parents[1]/"v39/analysis/metrics39.csv").open(encoding="ascii",newline="") as f:
        for row in csv.DictReader(f):
            if row["scope"]!="all" or row["model"] not in NAMES[:4]:
                continue
            key = (row["model"],int(row["pulse"]))
            actual = controls.pop(key)
            require(all(abs(actual[k]-float(row[k]))<1e-8 for k in actual
                        if k in row and k not in ("scope","model")),"Frozen mean",key)
    require(not controls,"Missing control means")
    if timing is not None:
        out["time"] = timing_rows(timing)
    return out


def serialize(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({k:f"{x:.9f}" if type(x) is float else x for k,x in r.items()})
    return buf.getvalue()


def verify_or_write(name,text,write):
    path = HERE/name
    if write:
        path.write_text(text,encoding="utf-8",newline="\n")
    else:
        require(path.read_text(encoding="utf-8")==text,"Out of date",name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="Regenerate instead of comparing")
    parser.add_argument("--no-clock",action="store_true",help="Skip timings, overview and README")
    args = parser.parse_args()
    tables = calculate(not args.no_clock)
    for name,rows in tables.items():
        verify_or_write(name+"40.csv",serialize(rows),args.write)
        print(f"{name} verified ({len(rows)} rows)")
    if not args.no_clock:
        from figure40 import render
        from report40 import report
        verify_or_write("overview40.svg",render(tables),args.write)
        verify_or_write("README.md",report(tables),args.write)
    for row in tables["paired"]:
        if row["scope"]=="test" and row["model"]=="Main40" and row["reference"] in NAMES[:4]:
            print(f'pulse {row["pulse"]} vs {row["reference"]} gain (%) '
                  f'{row["throughput_gain_pct"]:+.5f}, saved (%) {row["energy_saving_pct"]:+.5f}, '
                  f'urgent saved (s) {row["urgent_saved_s"]:+.5f}')
    print("PASS, 47328 raw, 42792 retained, 36437 outside development.")


if __name__=="__main__":
    main()
