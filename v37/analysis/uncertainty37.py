"""Paired month bootstrap for dispatch outcomes. Python 3.10+, standard library."""
import argparse
import csv
import gzip
import io
import itertools
import json
import math
import random
import sys
from collections import defaultdict

sys.dont_write_bytecode = True
from audit37 import (SOURCE, HERE, ROOT, KEYS, FIELDS, PREFIXES, input_hashes, demand, require)

N = 10000
METHODS = ("Fixed35", "Carry36", "Main37", "Tight37")
MEASURES = ("throughput_gain_pct", "energy_saving_pct", "urgent_reduction_s")
COUNTS = {("test",0):20219, ("test",1):16328, ("joint",0):6807, ("joint",1):5493}


def quantile(values, p):
    """Linear percentile at rank p*(n-1), with a zero-based index."""
    i = (len(values)-1)*p
    k = math.floor(i)
    return values[k]+(i-k)*(values[math.ceil(i)]-values[k])


def groups():
    input_hashes()
    index = demand()
    dates = json.loads((ROOT/"data"/"source35.json").read_text("utf-8-sig"))["dayDates"]
    result = {key:defaultdict(lambda: [0.]*12+[0]) for key in COUNTS}
    order = itertools.product(index, (128,), range(1,9), (0,1))
    with gzip.open(SOURCE, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        require(header == list(KEYS)+[p+"_"+k for p in PREFIXES for k in FIELDS], "Header")
        indices = [header.index(p+"_finish") for p in "fgmb"]
        previous = None
        for key, row in zip(order, reader, strict=True):
            require(tuple(map(int,row[:4])) == key and len(row)==len(header), "Key", key)
            seed, _, layout, pulse = key
            w = index[seed]
            if not pulse:
                previous = row
            if pulse and not w.changed:
                require(row[4:] == previous[4:], "Duplicate burst", key)
                continue
            if w.day <= 120 and layout <= 5:
                continue
            vals = []
            for i in indices:
                vals.extend((19200/int(row[i]), (int(row[i+1])/.9+int(row[i+2]))/(3600*192),
                            2*float(row[i+3])))
            scopes = ("test", "joint") if w.day>120 and layout>5 else ("test",)
            for scope in scopes:
                day = result[scope,pulse][dates[w.day]]
                for j,x in enumerate(vals):
                    day[j] += x
                day[-1] += 1
    return result


def blocks(days):
    # One vote per day, even in months containing different numbers of scenarios.
    buckets = defaultdict(list)
    for date, row in sorted(days.items()):
        buckets[date[:7]].append([x/row[-1] for x in row[:-1]])
    return [tuple(map(math.fsum,zip(*v))) + (len(v),) for _,v in sorted(buckets.items())]


def effects(totals):
    # The count of days cancels for the two relative measures.
    ans = []
    for i in (6,9):
        for j in (0,3):
            ans.extend((100*(totals[i]-totals[j])/totals[j],
                        100*(totals[j+1]-totals[i+1])/totals[j+1],
                        (totals[j+2]-totals[i+2])/totals[-1]))
    return ans


def boot(days, seed):
    monthly = blocks(days)
    n = len(monthly)
    rand = random.Random(seed).random
    point = effects(tuple(map(math.fsum,zip(*monthly))))
    dist = [[] for _ in point]
    for _ in range(N):
        sample = [monthly[int(rand()*n)] for _ in range(n)]
        draw = effects(tuple(map(math.fsum,zip(*sample))))
        for values, x in zip(dist,draw):
            values.append(x)
    for values in dist:
        values.sort()
    return n, point, dist


def estimate():
    with (HERE/"paired37.csv").open(encoding="ascii",newline="") as f:
        pairs = {(r["scope"],int(r["pulse"]),r["model"],r["reference"]):r for r in csv.DictReader(f)}
    result = []
    for idx, ((scope,p),days) in enumerate(groups().items()):
        seed = 370100+idx
        runs = sum(x[-1] for x in days.values())
        require(runs==COUNTS[scope,p], "Scenario count")
        n, points, draws = boot(days,seed)
        pos = 0
        for model,ref in itertools.product(METHODS[2:],METHODS[:2]):
            source = pairs[scope,p,model,ref]
            require(int(source["days"])==len(days) and int(source["runs"])==runs,"Day count")
            expected = float(source["pct_rate"]), -float(source["pct_wh"]), -float(source["delta_rush_s"])
            for measure, old in zip(MEASURES,expected):
                value = points[pos]
                require(abs(value-old)<1.e-8,"Weighted comparison drift",(scope,p,model,ref,measure))
                series = draws[pos]
                low,high = quantile(series,.025),quantile(series,.975)
                require(math.isfinite(low) and low<=high and math.isfinite(high), "Range")
                result.append(dict(scope=scope,pulse=p,model=model,reference=ref,measure=measure,
                    scenarios=runs,days=len(days),months=n,resamples=N,seed=seed,
                    estimate=value,lower_025=low,upper_975=high))
                pos += 1
    require(len(result)==48, "Comparison coverage")
    return result


def table(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({k:f"{x:.8f}" if type(x) is float else x for k,x in r.items()})
    return f.getvalue()


def details(rows):
    sections = []
    for scope,title in (("test","Outside the development region"),("joint","Both date IDs and layouts outside development")):
        data = [r for r in rows if r["scope"]==scope]
        natural,burst = data[0],data[12]
        sections += [f"## {title}", "",
            f'Natural releases cover {natural["scenarios"]:,} scenarios on {natural["days"]} dates. '
            f'Changed bursts cover {burst["scenarios"]:,} scenarios on {burst["days"]} dates. '
            f'Each release pattern spans {natural["months"]} calendar months.', "",
            "| Release | Model | Reference | Throughput gain (%) | Energy saving (%) | Urgent time saved (s) |",
            "|---|---|---|---:|---:|---:|"]
        for i in range(0,len(data),3):
            triple = data[i:i+3]
            r = triple[0]
            release = "Burst" if r["pulse"] else "Natural"
            cells = [f'{v["estimate"]:.3f} [{v["lower_025"]:.3f}, {v["upper_975"]:.3f}]' for v in triple]
            sections.append(f'| {release} | {r["model"]} | {r["reference"]} | '+" | ".join(cells)+" |")
        sections.append("")
    positive = sum(r["lower_025"]>0 for r in rows)
    return f"""# How much do the averages depend on the months in the replay?

We resampled complete calendar months 10,000 times within each release pattern and evaluation subset. Each cell reports the original day-weighted estimate followed by its **95% bootstrap percentile interval**. Positive values favor the model in all three columns. Energy savings refer to Wh per task. Urgent time saved measures the reduction in mean urgent latency.

The lower endpoint was above zero in {positive} of {len(rows)} individual comparisons. This is a sensitivity check on averages within the same historical input. A specific order can still arrive later, and a particular shift can lose on all three measures. See the [case index](cases37.csv) for examples of individual losses.

{chr(10).join(sections)}
The second table is a subset of the first. The development region combines date IDs 1–120 with layouts 1–5. The first table excludes that intersection. The second requires date IDs above 120 and layouts 6–8. Date IDs are not chronological, and earlier project versions used these transaction windows. Tight37 uses the smaller observed branch-step count of the two references as a retrospective budget. The complete [study](README.md) and [timing report](runtime.md) cover the actual computation costs.

## Paired resampling

1. Read [the 128-robot replay](../episodes37.csv.gz) and the [window index](../../data/windows35.csv). Check all 47,328 scenario keys. Remove 4,536 unchanged bursts after testing equality with the matching natural cases. Use the [calendar mapping](../../data/source35.json) to convert date IDs to year and month.
2. For each release pattern and evaluation subset, average outcomes over that date's retained scenarios. Each trading date has equal weight. Divide 19,200 by the last exit tick for throughput. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 and 192 for Wh per order. Convert mean urgent latency from ticks to seconds.
3. Keep every date within its calendar month. With K observed months, draw K whole months uniformly with replacement. A sampled month contributes all its represented dates once per appearance. Divide the sum of their daily means by the number of date occurrences. Longer months contribute more dates, which preserves the day weighting. All four policies and all outcomes share month draws within a row group. This preserves the pairing of each scenario and co-movement within months.
4. On each draw, compute throughput gain as 100 × (model / reference − 1) and energy saving as 100 × (1 − model / reference), using the resampled day-weighted means. Urgent time saved equals reference minus model in seconds. These percentage changes use a ratio of means. They are not averages of shift-level ratios.
5. Sort the 10,000 estimates of each effect and take the 2.5th and 97.5th percentiles by linear interpolation at zero-based rank p × 9,999. The reported point estimate uses every retained date exactly once. The script checks all 48 original estimates against the [paired results](paired37.csv) to within 1e−8.

## Interpretation and reproduction

The calculation treats observed months as exchangeable sampling blocks. Its 20–25 blocks come from one retailer. Dependence across months, seasonal ordering and rare events outside the sample remain sources of uncertainty. Repeated layouts use the same transaction lines. The intervals are marginal, overlap in data and have no adjustment for multiple comparisons. They do not cover policy re-selection, execution time, simulated physics errors, tail guarantees or deployment in a different warehouse. No controller is fitted or re-executed during resampling.

From the repository root, run `python -B v37/analysis/uncertainty37.py` with Python 3.10+ and its standard library. The default checks the [interval CSV](intervals37.csv) and this report. Add `--write` to rebuild both outputs. The CSV records the random seed for each group, sample size and values to eight decimals. The script also tests unequal month sizes and paired differences on synthetic data.
"""


def checks():
    # With two dates contributing three units and one contributing zero,
    # the pooled day-weighted mean is two, despite one month having more dates.
    day1 = [3.]*12+[1]
    day2 = [30.]*12+[10]
    day3 = [0.]*12+[1]
    chunks = blocks({"2001-01-01":day1, "2001-01-02":day2, "2001-02-04":day3})
    require(chunks[0][-1]==2 and chunks[1][-1]==1 and
            sum(x[0] for x in chunks)/sum(x[-1] for x in chunks)==2, "Weighting")
    example = (10,20,22)*2+(11,19,18)*2+(2,)
    require(effects(example)==[10.,5.,2.]*4, "Paired changes")
    require(quantile([1,2,3],.25)==1.5, "Percentile")


def main(write):
    checks()
    rows = estimate()
    for name, data in (("intervals37.csv",table(rows)),("uncertainty.md",details(rows))):
        file = HERE/name
        if write:
            file.write_text(data,encoding="utf-8",newline="\n")
        else:
            require(file.read_text(encoding="utf-8")==data,"Reproduction mismatch",name)
    print("PASS. All 48 paired estimates match. Four groups of 10,000 monthly draws.")
    for r in rows:
        if r["scope"]=="test" and r["model"]=="Main37" and r["reference"]=="Carry36":
            print(f'{r["pulse"]} {r["measure"]:20} {r["estimate"]:.6f} '
                  f'[{r["lower_025"]:.6f}, {r["upper_975"]:.6f}]')


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true",help="Regenerate intervals37.csv and uncertainty.md")
    main(cli.parse_args().write)
