"""Validate released V35 episodes and reproduce all descriptive tables and the plot."""
import argparse
import csv
import gzip
import io
import math
from collections import defaultdict
from itertools import product
from statistics import stdev

from episodes import (FLEETS, HEADER, HERE, LAYOUTS, LOG, METHODS, PRIMARY, PULSES, ROOT,
                      check_files, require, windows)
from figure import render

METRICS = ("rate", "wh", "rush_s", "p95_s", "p99_s", "maximum_s", "utility",
           "reviews", "steps", "overrides")
GUARDS = {"Fixed34": ("Neural34", 4), "Four35": ("Neural35", 4), "Fixed35": ("Neural35", 6)}
PAIRS = (("Neural35", "Neural34"), ("Neural35", "Hard34"), ("Fixed35", "Fixed34"),
         ("Neural35", "Bias35"), ("Neural35", "Static35"), ("Neural35", "NoTail35"),
         ("Neural35", "NoPrice35"), ("Neural35", "Hard35"), ("Neural35", "Fixed34"),
         ("Fixed35", "Neural35"), ("Four35", "Neural35"), ("Fixed35", "Four35"),
         ("Neural34", "ResidualConstant"), ("Neural35", "ResidualConstant"),
         ("Fixed34", "Neural34"))
SCOPES = ("all", "retained", "extra", "clean") + tuple(f"layout_{l}" for l in LAYOUTS)
ANCHORS = {(972001, 32, 1, 0), (974230, 128, 8, 1), (974958, 128, 8, 1)}


def audit_demand(index):
    """The day column of the task file numbers windows. Use the index for dates."""
    with (ROOT / "data/holdout35.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for i, w in enumerate(index, 1):
            times, priority = [], 0
            for line in range(1, 193):
                seed, number, pos, sec, t, sku, qty, kg, urgent = map(int, next(rows))
                require((seed, number, pos) == (w["seed"], i, line), "Task order")
                require(t == (sec+45)//90 and urgent in (0, 1) and 10 <= kg <= 90,
                        "Invalid task")
                times.append(t)
                priority += urgent
            require(0 < priority < 192 and times[0] == 0 and times == sorted(times),
                    "Invalid release order or classes")
            require(sum(8 <= t < 52 for t in times) == w["changed"], "Invalid pulse")
            w["priority"] = priority
            w["last"] = times[-1]
        require(next(rows, None) is None, "Extra tasks")
    require(sum(w["changed"] > 0 for w in index) == 2391 and
            sum(w["changed"] for w in index) == 269896, "Pulse totals")


def score(row, window, key):
    finish, vehicle, facility = map(int, row[5:8])
    rush = float(row[8])
    p95, p99, maximum, count, steps, changes, eligible, work = map(int, row[9:])
    require(window["last"] + 31 <= finish <= 4000 and vehicle > 0 and facility > 0, key)
    require(31 <= p95 <= p99 <= maximum <= finish and 31 <= rush <= finish, key)
    ticks = rush * window["priority"]
    require(abs(ticks - round(ticks)) < 1e-8, key)
    require(count == (min(2, eligible) if key[-1] in GUARDS else 0) and
            0 <= changes <= count <= eligible <= 16 and 2*count <= steps <= 3600*count and
            work % 2 == 0 and 2*count <= work <= 32*count, key)
    rate = 19200 / finish
    wh = (vehicle / .9 + facility) / 3600 / 192
    utility = rate - 26*(wh-8.4) - 1.3*(rush-66) - .48*(p95-175)
    return rate, wh, 2*rush, 2*p95, 2*p99, 2*maximum, utility, count, steps, changes


def audit_guards(batch, key):
    for method, (parent, width) in GUARDS.items():
        a, b = batch[method], batch[parent]
        require(a[0] >= b[0] and all(a[i] <= b[i] for i in range(1, width)),
                (key, method, "guard violation"))
        if a[-1]:
            require(a[6] > b[6] + 1e-9, (key, method, "no score improvement"))
        else:
            require(a[:7] == b[:7], (key, method, "drift without override"))


class Summary:
    """Accumulate equal-weight daily means, keeping raw counts separate."""
    def __init__(self):
        self.by_date = defaultdict(lambda: [0.] * len(METRICS) + [0])
        self.runs = self.changed = self.reviewed = 0

    def add(self, day, values):
        r = self.by_date[day]
        for i, x in enumerate(values):
            r[i] += x
        r[-1] += 1
        self.runs += 1
        self.reviewed += values[7] > 0
        self.changed += values[9] > 0

    def daily(self, i):
        return [r[i] / r[-1] for r in self.by_date.values()]

    def record(self, scope, n, p, method):
        size = len(self.by_date)
        means = {m: math.fsum(self.daily(i))/size for i, m in enumerate(METRICS)}
        return dict(scope=scope, fleet=n, pulse=p, method=method, days=size,
                    windows=self.runs // (1 if scope.startswith("layout_") else 8),
                    runs=self.runs, **means, reviewed_runs=self.reviewed,
                    changed_runs=self.changed)


def aggregate(index):
    logs = defaultdict(Summary)
    risks = defaultdict(lambda: [0, 0, 0, 0])
    anchors = [HEADER]
    with gzip.open(LOG, "rt", encoding="ascii", newline="") as f:
        require(f.readline() == HEADER, "Unexpected log columns")
        rows = csv.reader(f)
        for w, n, l in product(index, FLEETS, LAYOUTS):
            base = {}
            for p in PULSES:
                batch = {}
                for m in METHODS:
                    r = next(rows)
                    k = (w["seed"], n, l, p, m)
                    require(tuple(map(int, r[:4])) + (r[4],) == k, k)
                    batch[m] = score(r, w, k)
                    if k[:4] in ANCHORS and m in PRIMARY:
                        anchors.append(",".join(r) + "\n")
                    if not p:
                        base[m] = r[5:]
                    elif not w["changed"]:
                        require(base[m] == r[5:], (k, "unchanged pulse drift"))
                audit_guards(batch, k[:4])
                if p and not w["changed"]:
                    continue
                scopes = ["all", f"layout_{l}", "extra" if w["extra"] else "retained"]
                if w["clean"]:
                    scopes.append("clean")
                for scope in scopes:
                    for m, values in batch.items():
                        logs[scope, n, p, m].add(w["day"], values)
                    for model, ref in PAIRS:
                        x, y = batch[model], batch[ref]
                        up, down = x[3] < y[3], x[4] > y[4]
                        t = risks[scope, n, p, model, ref]
                        t[0] += up
                        t[1] += up and down
                        t[2] += down
                        t[3] += x[5] > y[5]
        require(next(rows, None) is None, "Extra episodes")
    require(len(anchors) == 1 + len(ANCHORS)*len(PRIMARY), "Incomplete MATLAB references")
    return logs, risks, "".join(anchors)


def report(logs, risks):
    records = {k: logs[k].record(*k) for k in product(SCOPES, FLEETS, PULSES, METHODS)}
    pooled = [r for k, r in records.items() if k[0] == "all"]
    detail = [r for k, r in records.items() if k[0] != "all"]
    require(sum(r["runs"] for r in pooled) == 1027008, "Wrong reporting denominator")
    paired = []
    for scope, fleet, pulse, (model, reference) in product(SCOPES, FLEETS, PULSES, PAIRS):
        group = scope, fleet, pulse
        k, j = group + (model,), group + (reference,)
        a, b = records[k], records[j]
        require(list(logs[k].by_date) == list(logs[j].by_date), "Unpaired days")
        u, t, v, w = risks[group + (model, reference)]
        rec = dict(scope=scope, fleet=fleet, pulse=pulse, model=model, reference=reference,
                   days=a["days"], runs=a["runs"], p95_wins=u, p95_win_p99_loss=t,
                   p99_losses=v, max_losses=w)
        for i, metric in enumerate(METRICS):
            rec["delta_"+metric] = a[metric] - b[metric]
            if i < 2:
                rec["pct_"+metric] = 100 * (a[metric] / b[metric] - 1)
            if i < 6:
                values = [x-y for x, y in zip(logs[k].daily(i), logs[j].daily(i), strict=True)]
                rec["day_se_"+metric] = stdev(values) / math.sqrt(len(values))
                sign = 1 if i == 0 else -1
                rec["days_won_"+metric] = sum(d*sign > 1e-9 for d in values)
                rec["days_lost_"+metric] = sum(d*sign < -1e-9 for d in values)
        paired.append(rec)
    return pooled, detail, paired


def csv_text(records):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, list(records[0]), lineterminator="\n")
    writer.writeheader()
    for r in records:
        writer.writerow({k: f"{v:.9f}" if isinstance(v, float) else v for k, v in r.items()})
    return stream.getvalue()


def main(write):
    check_files()
    index = windows()
    audit_demand(index)
    logs, risks, anchors = aggregate(index)
    pooled, detail, paired = report(logs, risks)
    files = {"results.csv": csv_text(pooled), "layouts.csv": csv_text(detail),
             "paired.csv": csv_text(paired), "overview.svg": render(paired), "anchors.csv": anchors}
    for name, data in files.items():
        path = HERE / name
        if write:
            path.write_text(data, encoding="utf-8", newline="\n")
        else:
            require(path.read_text(encoding="utf-8") == data, f"Reproduction failed for {name}")
    print("PASS. Audited 567,936 tasks and 1,135,872 episodes. Scored 1,027,008 episodes.")
    print("P95 improvements with P99 regressions relative to Neural35")
    for r in paired:
        if r["scope"] == "all" and r["reference"] == "Neural35":
            print(f"fleet {r['fleet']:3}, pulse {r['pulse']}, {r['model']:7}  "
                  f"{r['p95_win_p99_loss']:,} / {r['p95_wins']:,}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="Regenerate the four CSVs and figure")
    main(p.parse_args().write)
