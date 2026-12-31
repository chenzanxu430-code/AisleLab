"""Calendar-block sensitivity of paired performance measures. Python 3.10+."""
import math
import random
from collections import defaultdict

N = 10000
METRICS = ("throughput_gain_pct", "energy_saving_pct", "urgent_saved_s",
           "p95_saved_s", "p99_saved_s", "maximum_saved_s", "pre95_saved_s",
           "pre99_saved_s","premax_saved_s")
WIDTH = len(METRICS)


def percentile(sorted_values, fraction):
    rank = fraction*(len(sorted_values)-1)
    lo = int(rank)
    return sorted_values[lo]+(rank-lo)*(sorted_values[math.ceil(rank)]-sorted_values[lo])


def gain(a, b, n=1):
    """a and b hold totals of daily averages over n dates. Positive favors a."""
    return (100*(a[0]-b[0])/b[0], 100*(b[1]-a[1])/b[1],
            *((b[j]-a[j])/n for j in range(2,WIDTH)))


def block_sum(vectors):
    return tuple(map(math.fsum, zip(*vectors)))


def effects(block, pairs):
    out = []
    for i, j in pairs:
        out.extend(gain(block[WIDTH*i:WIDTH*(i+1)], block[WIDTH*j:WIDTH*(j+1)], block[-1]))
    return out


def sensitivity(daily, dates, scope, pulse, pairs, seed):
    """Resample whole months jointly for all supplied policies and measures.

    Daily maps date ID to {policy name: vector of daily means}. The last
    element of a block counts represented dates so long months keep their
    appropriate weight. The target remains an equally weighted date mean.
    """
    policies = tuple(dict.fromkeys(p for pair in pairs for p in pair))
    indices = [(policies.index(a), policies.index(b)) for a, b in pairs]
    buckets = defaultdict(list)
    for day, rows in sorted(daily.items()):
        flat = tuple(x for p in policies for x in rows[p][:WIDTH])
        buckets[dates[day][:7]].append(flat+(1,))
    months = sorted(buckets)
    blocks = [block_sum(buckets[m]) for m in months]
    total = block_sum(blocks)
    point = effects(total, indices)
    by_month = [effects(b, indices) for b in blocks]
    minus_one = [effects([x-y for x,y in zip(total,b)],indices) for b in blocks]
    n = len(months)
    rand = random.Random(seed).random
    draws = [[] for _ in point]
    for _ in range(N):
        sample = block_sum([blocks[int(rand()*n)] for _ in range(n)])
        for series,x in zip(draws,effects(sample,indices)):
            series.append(x)
    result = []
    for i, (model,ref) in enumerate(pairs):
        start = i*WIDTH
        def held(row):
            return min(row[start:start+3]) > 1e-9
        key = dict(scope=scope, pulse=pulse, model=model, reference=ref,
                   days=len(daily), months=n, bootstrap=N, seed=seed,
                   months_win3=sum(map(held,by_month)), omit_win3=sum(map(held,minus_one)))
        for j, name in enumerate(METRICS,start):
            series = [v[j] for v in by_month]
            omit = [v[j] for v in minus_one]
            samples = sorted(draws[j])
            result.append(dict(**key, measure=name, estimate=point[j],
                               low_025=percentile(samples,.025), high_975=percentile(samples,.975),
                               months_won=sum(x>1e-9 for x in series),
                               months_lost=sum(x< -1e-9 for x in series),
                               worst_month=months[series.index(min(series))],
                               month_min=min(series), month_max=max(series),
                               omit_min=min(omit), omit_max=max(omit)))
    return result


class RelativeRisk:
    """Compare a prior policy and Main39 on a common Carry36 clock.

    A positive effect counts fewer orders above a delay threshold. The
    denominator is all retained order instances. This is a pooled incidence
    estimand, unlike the date-weighted means in the primary tables.
    """
    def __init__(self):
        self.monthly = defaultdict(lambda:[0]*11)
        self.wins, self.losses = [0]*5,[0]*5
        self.reference_only, self.model_only = [0]*5,[0]*5
        self.ref_days,self.days = [set() for _ in range(5)],[set() for _ in range(5)]

    def add(self,month,day,old,new):
        total = self.monthly[month]
        total[-1] += 192
        for j,(a,b) in enumerate(zip(old,new)):
            total[j] += a
            total[j+5] += b
            self.wins[j] += a>b
            self.losses[j] += a<b
            self.reference_only[j] += a>0 and b==0
            self.model_only[j] += b>0 and a==0
            if a:
                self.ref_days[j].add(day)
            if b:
                self.days[j].add(day)

    @staticmethod
    def rates(v):
        return [100000*(v[j]-v[j+5])/v[-1] for j in range(5)]

    def summary(self,scope,pulse,seed,reference):
        months = sorted(self.monthly)
        blocks = [self.monthly[k] for k in months]
        n = len(months)
        total = list(map(sum,zip(*blocks)))
        base = self.rates(total)
        effects = [self.rates(b) for b in blocks]
        omitted = [self.rates([x-y for x,y in zip(total,b)]) for b in blocks]
        draws = [[] for _ in range(5)]
        rand = random.Random(seed).random
        for _ in range(N):
            sample = [blocks[int(rand()*n)] for _ in range(n)]
            delta = self.rates(list(map(sum,zip(*sample))))
            for series,value in zip(draws,delta):
                series.append(value)
        for j,t in enumerate((10,24,60,120,240)):
            monthly = [v[j] for v in effects]
            left = [v[j] for v in omitted]
            series = sorted(draws[j])
            yield dict(scope=scope,pulse=pulse,threshold_s=t,anchor="Carry36",orders=total[-1],
                       reference=reference,model="Main39",ref_orders=total[j],model_orders=total[j+5],
                       ref_days_hit=len(self.ref_days[j]),model_days_hit=len(self.days[j]),
                       fewer_in_shift=self.wins[j],more_in_shift=self.losses[j],
                       ref_only_shifts=self.reference_only[j],model_only_shifts=self.model_only[j],
                       saved_per_100k=base[j],low_025=percentile(series,.025),high_975=percentile(series,.975),
                       months=n,months_won=sum(x>0 for x in monthly),months_lost=sum(x<0 for x in monthly),
                       omit_min=min(left),omit_max=max(left),bootstrap=N,seed=seed)
