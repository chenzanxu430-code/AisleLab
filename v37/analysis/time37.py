"""Verify V37 elapsed times and first-review diagnostics with Python 3.10+."""
import argparse
import csv
import gzip
import io
import itertools
import math
import sys
from collections import Counter, defaultdict
from statistics import median

sys.dont_write_bytecode = True
from audit37 import (HERE, SOURCE, FIELDS, KEYS, POLICIES, PREFIXES, F, G, B, M,
                     require, demand, input_hashes)

CLOCK = HERE.parent / "clock37.csv.gz"
DATA = HERE.parent / "episodes37-diagnostics.csv.gz"
TIMED_DATA = HERE.parent / "clock37-diagnostics.csv.gz"
REPEATS = 4
GRID = list(KEYS) + [p+"_"+k for p in PREFIXES for k in FIELDS]
DIAG = ("seed layout pulse urgent g_eligible g_pending g_unfinished m_eligible "
        "m_pending m_unfinished m_wait g_wait b_halt").split()
BY_SCOPE = {"all": (352, 192, 160, 384), "test": (297, 162, 135, 324)}
SAMPLES = ("active", "natural", "burst", "raw")


def pair_rows(path, diagnostics, seeds, timed=False):
    expected = itertools.product(seeds, [128], range(1,9), (0,1))
    with gzip.open(path, "rt", encoding="ascii", newline="") as f, \
         gzip.open(diagnostics, "rt", encoding="ascii", newline="") as g:
        data, notes = csv.reader(f), csv.reader(g)
        fields = GRID + ([p+"_ns" for p in PREFIXES] if timed else [])
        require(next(data) == fields and next(notes) == DIAG, "Invalid schema")
        for key, row, line in zip(expected, data, notes, strict=True):
            require(len(row) == len(fields) and tuple(map(int, row[:4])) == key, "Replay order", key)
            require(len(line) == len(DIAG) and tuple(map(int, line[:3])) == (key[0], *key[2:]),
                    "Diagnostic order", key)
            yield key, row, line


def cohort(day, layout):
    return ("all", "test") if day > 120 or layout > 5 else ("all",)


class Diagnostics:
    def __init__(self):
        self.count = Counter()
        self.wait = defaultdict(list)

    def add(self, d, row, day, prefix):
        eligible = d[prefix+"_eligible"] > 0
        pending = d[prefix+"_pending"]
        unfinished = d[prefix+"_unfinished"]
        wall = d[prefix+"_wait"]*2
        self.wait[day].append(wall)
        c = self.count
        c["runs"] += 1
        c["urgent"] += d["urgent"]
        c["steps"] += int(row[prefix+"_steps"])
        c["reviews"] += int(row[prefix+"_reviews"])
        c["tight"] += int(row["b_steps"])
        c["more"] += int(row["m_steps"]) > int(row["g_steps"])
        c["over_fixed"] += int(row["m_steps"]) > int(row["f_steps"])
        c["wait_s"] += wall
        c["stopped"] += d["b_halt"]
        if eligible:
            c["seen"] += 1
            c["review_urgent"] += d["urgent"]
            c["pending"] += pending
            c["pending_cases"] += pending > 0
            c["unfinished"] += unfinished
            c["unfinished_cases"] += unfinished > 0

    @property
    def weighted(self):
        return math.fsum(sum(w)/len(w) for w in self.wait.values()) / len(self.wait)


def collect():
    input_hashes()
    index = demand()
    subset = list(index)[::127]
    require(len(subset) == 24 and len({index[k].day for k in subset}) == 24 and
            sum(bool(index[k].changed) for k in subset) == 20, "Unexpected timing selection")
    timed = {k: (r,d) for k,r,d in pair_rows(CLOCK, TIMED_DATA, subset, True)}
    seen = defaultdict(list)
    summaries = defaultdict(Diagnostics)
    duplicate = {}
    for key, row, line in pair_rows(SOURCE, DATA, index):
        seed, _, layout, pulse = key
        w = index[seed]
        record = dict(zip(GRID, row))
        d = dict(zip(DIAG, map(int, line)))
        groups = cohort(w.day, layout)
        if key in timed:
            measured, extra = timed.pop(key)
            require(measured[:-8] == row and extra == line, "Timing replay drift", key)
            elapsed = list(map(int, measured[-8:]))
            require(min(elapsed)>0, "Missing duration", key)
            steps = [int(record[p+"_steps"]) for p in PREFIXES]
            for group in groups:
                seen[group,"raw"].append((elapsed, steps))
                if not pulse or w.changed:
                    seen[group,"active"].append((elapsed, steps))
                    seen[group,"burst" if pulse else "natural"].append((elapsed, steps))
        require(d["urgent"] == w.priority and d["b_halt"] in (0,1), "Urgency or halt flag", key)
        for prefix in "gm":
            eligible, pending, unfinished = (d[prefix+suffix] for suffix in
                                              ("_eligible","_pending","_unfinished"))
            reviews = int(record[prefix+"_reviews"])
            require(0 <= reviews <= min(3, eligible) and eligible <= 16 and
                    bool(eligible) == bool(reviews), "Review count", (key,prefix))
            require(0 <= pending <= min(16, unfinished) and unfinished <= w.priority
                    and (eligible or unfinished == 0), "Urgent counts", (key,prefix))
            require(0 <= d[prefix+"_wait"]*64 <= int(record[prefix+"_vehicleJ"]),
                    "Wait exceeds energy allowance", (key,prefix))
        charged = [int(record[p+"_steps"]) for p in "fgmb"]
        require(max(charged)<=800 and min(charged)>=0 and charged[-1]==min(charged[:3]),
                "Budget mismatch", key)
        if not w.changed:
            if pulse:
                require(duplicate.pop(key[:3]) == (row[4:],line[3:]), "Duplicate burst drift", key)
                continue
            duplicate[key[:3]] = (row[4:],line[3:])
        for scope in groups:
            for sample in ("active", "burst" if pulse else "natural"):
                for prefix in "gm":
                    summaries[scope,sample,prefix].add(d, record, w.day, prefix)
    require(not timed and not duplicate, "Incomplete replay")
    for group, count in (("all",42792),("test",36547)):
        for prefix in "gm":
            require(summaries[group, "active", prefix].count["runs"] == count,
                    "Wrong scored denominator")
    # Independent totals must agree with the pre-existing paired analysis.
    with (HERE/"gates37.csv").open(encoding="ascii",newline="") as f:
        checked = 0
        for r in csv.DictReader(f):
            if r["scope"] not in BY_SCOPE or r["model"] not in ("Carry36","Main37"):
                continue
            code = "g" if r["model"]=="Carry36" else "m"
            sample = "burst" if int(r["pulse"]) else "natural"
            c = summaries[r["scope"],sample,code].count
            require(all(c[k] == int(r[k]) for k in ("runs","reviews","steps")),
                    "Gate counts changed")
            checked += 1
        require(checked==8,"Gate cross-check incomplete")
    return seen, summaries


def timings(samples):
    rows = []
    for scope, expected in BY_SCOPE.items():
        for sample, n in zip(SAMPLES, expected):
            values = samples[scope,sample]
            require(len(values) == n, "Timing cohort", (scope,sample))
            scale = REPEATS*1000
            for ref in (F,G):
                time_base = sum(t[ref] for t,_ in values)
                step_base = sum(s[ref] for _,s in values)
                for i, policy in enumerate(POLICIES):
                    times = [t[i] for t,_ in values]
                    diff = [t[i]-t[ref] for t,_ in values]
                    pct = [100*(t[i]-t[ref])/t[ref] for t,_ in values]
                    steps = sum(s[i] for _,s in values)
                    rows.append(dict(scope=scope,fleet=128,sample=sample,model=policy,
                                  reference=POLICIES[ref],scenarios=n,repeats=REPEATS,
                                  executions=n*REPEATS,mean_us=sum(times)/(scale*n),
                                  median_us=median(times)/scale,mean_diff_us=sum(diff)/(scale*n),
                                  median_pair_diff_us=median(diff)/scale,
                                  total_time_change_pct=100*sum(diff)/time_base,
                                  median_pair_change_pct=median(pct),faster=sum(v<0 for v in diff),
                                  tied=diff.count(0),slower=sum(v>0 for v in diff),
                                  branch_steps=steps,total_step_change_pct=100*(steps-step_base)/step_base))
    return rows


def table(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({k:f"{v:.6f}" if isinstance(v,float) else v for k,v in r.items()})
    return buffer.getvalue()


def report(rows, groups):
    by = {(r["scope"],r["sample"],r["model"],r["reference"]): r for r in rows}

    def run(scope, policy=M, sample="active", reference=G):
        return by[scope,sample,POLICIES[policy],POLICIES[reference]]

    names = {"all":"All", "test":"Outside development"}
    title = {"natural":"Natural", "burst":"Burst"}
    times, first, waits, branch = [], [], [], []
    for scope in BY_SCOPE:
        cohort_name = names[scope]
        for policy in (F,G,M,B):
            r = run(scope, policy)
            times.append(f'| {cohort_name} | {r["model"]} | {r["mean_us"]:,.2f} | '
                         f'{r["median_us"]:,.2f} | {r["mean_diff_us"]:+.2f} | '
                         f'{r["total_time_change_pct"]:+.2f}% | {r["faster"]} / {r["scenarios"]} | '
                         f'{r["total_step_change_pct"]:+.2f}% |')
        for p, model in (("g","Carry36"),("m","Main37")):
            c = groups[scope,"active",p].count
            first.append(f'| {cohort_name} | {model} | {c["runs"]-c["seen"]:,} | {c["seen"]:,} | '
                         f'{c["review_urgent"]:,} | {c["pending"]:,} ({c["pending_cases"]:,}) | '
                         f'{c["unfinished"]:,} ({c["unfinished_cases"]:,}) |')
        g = groups[scope,"active","g"].count
        m = groups[scope,"active","m"].count
        branch.append(f'| {cohort_name} | {m["runs"]:,} | {g["steps"]:,} | {m["steps"]:,} | '
                      f'{m["tight"]:,} | {m["more"]:,} | {m["over_fixed"]:,} |')
        for pattern in title:
            left, right = (groups[scope,pattern,p] for p in "gm")
            waits.append(f'| {cohort_name} | {title[pattern]} | {left.count["wait_s"]:,} | '
                         f'{right.count["wait_s"]:,} | {left.weighted:,.2f} | {right.weighted:,.2f} | '
                         f'{right.weighted-left.weighted:+.2f} |')

    def lines(items):
        return "\n".join(items)

    def change(scope, sample="active", reference=G):
        return f'{run(scope, M, sample, reference)["total_time_change_pct"]:+.2f}%'

    test = groups["test","active","g"].count
    pct = 100*test["pending"]/test["review_urgent"]
    return f"""# Runtime and urgent orders at the first review

## How late in the shift is the first review?

Outside development, just **{test['pending']:,} of {test['review_urgent']:,} urgent order instances** ({pct:.4f}%) were still awaiting assignment when Carry36 first compared two plans. Another {test['unfinished']-test['pending']:,} had already been assigned but had yet to exit. The late intervention could still affect their queues. It had very few chances to change which robot picked up an urgent job. The [ablation results](README.md) measure the larger effect of earlier dispatch changes.

| Scope | Policy | No review | At least one | Urgent instances in reviewed shifts | Unassigned (shifts) | Unfinished (shifts) |
|---|---|---:|---:|---:|---:|---:|
{lines(first)}

The last two columns give order counts, then the number of shifts with at least one such order. Unfinished includes unassigned orders. A newly assigned order counts as unfinished until its conveyor exit. The two policies can reach their first eligible decision at different times and sometimes only one policy reaches it. There is no first-review snapshot in a shift with no review. Such shifts are excluded from the urgent-order denominators in this table.

The [controller](../engine37.cpp) records the snapshot before applying the first eligible dispatch. All orders have arrived, at most 16 remain unassigned and the clock has reached tick 112. Urgency is synthetic. Counts refer to simulated instances, including repeated inputs across layouts and release patterns.

## Did waiting fall?

| Scope | Release | Carry36 total | Main37 total | Carry36 mean | Main37 mean | Mean change |
|---|---|---:|---:|---:|---:|---:|
{lines(waits)}

Each waiting robot contributes two robot-seconds per simulation tick. The [plant counter](../../benchmark/fast35.cpp) adds waiting for inspection or packing and time frozen by modeled disruptions, including blocked motion. It does not count time spent awaiting initial assignment. Totals pool all robot-seconds, so dates with more windows contribute more. Means average robot-seconds per shift within a date and give dates equal weight. Including development changes the sign of the burst result. A short final exit time can coincide with more waiting elsewhere.

## Simulated branch steps

| Scope | Shifts | Carry36 total | Main37 total | Tight37 total | Main37 above Carry36 | Main37 above Fixed35 |
|---|---:|---:|---:|---:|---:|---:|
{lines(branch)}

The last two columns count shifts. Main37 can spend more than the matched control in individual shifts while respecting the same four-branch, 800-step ceiling. Tight37 is a retrospective test with the smaller realized step budget of the two controls. The checker verifies that its charged steps equal the minimum of the Main37, Fixed35 and Carry36 counts on every shift. Inputs for this tighter budget would require both controls to run first.

## Whole-episode C++ timing

The full timing sample gives **{change("all")}** for Main37 against Carry36 and **{change("all",reference=F)}** against Fixed35. On the subset outside development these changes are **{change("test")}** and **{change("test",reference=F)}**. Negative differences save time. Fewer branch steps do not establish a reduction in elapsed time. Main37 also evaluates bids and station costs earlier in the episode.

| Scope | Policy | Mean µs | Median µs | Mean change µs | Time change | Faster shifts | Step change |
|---|---|---:|---:|---:|---:|---:|---:|
{lines(times)}

The reference for the comparison columns is Carry36, including its own zero difference. Each observation is the mean over four repetitions of one 192-order episode. Relative to Carry36, Main37 changed measured time by {change("all","natural")} under natural releases and {change("all","burst")} in changed bursts. Outside development the corresponding differences were {change("test","natural")} and {change("test","burst")}.

### What the clock covers

1. [run37.py](../run37.py) samples every 127th window starting at the first, sets one worker and requests four repetitions. The 24 windows represent 24 trading dates and cover all eight layouts and both release patterns. The 384 raw scenarios include 32 duplicate bursts, leaving 352 scored scenarios (192 natural, 160 burst). Outside development 297 remain (162 natural, 135 burst). These two samples overlap. The [timing CSV](time37.csv) reports all eight policies against both controls and includes each release pattern and the raw sample.
2. [engine37.cpp](../engine37.cpp) first runs each policy once to obtain the reference outcome for that scenario and the Tight37 allowance. This initial round is excluded from accumulated times. Each of four subsequent rounds rotates the policy order by scenario index, reversing it on even rounds and changing its starting offset for rounds three and four. That produces 12,288 timed executions on the raw grid. The simulator checks physical outcome and step count against the initial run.
3. The steady clock brackets policy construction and execution through fleet return, including dispatch, plant updates and reviews. Shared table setup, input files, cross-policy checks and result writing are outside the interval. The Tight37 figure excludes the cost of obtaining its allowance. This benchmark covers whole C++ shifts. It cannot establish a dispatch deadline or determine MATLAB and Simulink times.
4. Each nanosecond sum is divided by 4,000 to get one mean duration in microseconds. The median summarizes those scenario means. Percent changes compare sums over matched scenarios with equal scenario weight. The median of within-scenario changes can differ from the difference between policy medians. A single local sample and the aggregate duration of four runs cannot establish hardware-independent performance, individual execution tails or between-session uncertainty.

## Verify the evidence

From the repository root, run `python -B v37/analysis/time37.py` using Python 3.10+ and its standard library. Use `--write` to regenerate the CSV and this report from the existing logs.

The [checker](time37.py) compares all 260 common columns of each [timed replay](../clock37.csv.gz) with the [study archive](../episodes37.csv.gz), and all 13 fields of its [diagnostics](../clock37-diagnostics.csv.gz) with the [full diagnostic table](../episodes37-diagnostics.csv.gz). It checks the exact sample, full scenario keys, duplicate bursts, urgent counts against task inputs, review eligibility against logged reviews and the matched step allowances. The diagnostic counts are aggregate simulator outputs. The check does not reconstruct unlogged event histories.
"""


def main(write):
    samples, groups = collect()
    rows = timings(samples)
    files = {"time37.csv": table(rows), "runtime.md": report(rows,groups)}
    for name, content in files.items():
        path = HERE / name
        if write:
            path.write_text(content,encoding="utf-8",newline="\n")
        else:
            require(path.read_text(encoding="utf-8")==content, "Timing report mismatch", name)
    print("PASS. 384 timing scenarios match 260 study fields and 13 diagnostic fields each.")
    print("47,328 full diagnostic rows checked, 42,792 scored and 36,547 outside development.")
    for r in rows:
        if r["sample"]=="active" and r["reference"]=="Carry36" and r["model"] in ("Main37","Tight37"):
            print(f'{r["scope"]:6} {r["model"]:8} {r["scenarios"]} pairs '
                  f'{r["mean_us"]:.3f} us, time {r["total_time_change_pct"]:+.3f}%, '
                  f'steps {r["total_step_change_pct"]:+.3f}%')


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true",help="Replace time37.csv and runtime.md")
    main(cli.parse_args().write)
