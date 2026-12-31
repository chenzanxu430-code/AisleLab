"""Recompute the matched V36 benchmark in Python 3.10+ without external libraries."""
import argparse
import csv
import io
import math
from collections import Counter, defaultdict
from itertools import product

from audit36 import HERE, POLICIES, ROOT, SCORED, costs, episodes, metrics, require
from figure36 import render

METRICS = ("rate", "wh", "rush_s", "p95_s", "p99_s", "maximum_s", "utility",
           "steps", "branch_jobs", "branches", "reviews", "hits", "saved", "spent")
PAIRS = ((1, 0), (2, 0), (3, 0), (3, 2), (3, 1))
SCOPES = ("all", "fit_1_5", "heldout_6_8", "retained", "extra", "clean",
          "outage", "no_outage") + tuple(f"layout_{i}" for i in range(1, 9))
COUNTS = ("steps", "saved", "spent", "hits", "reviews", "overrides", "attempt",
          "accept", "timeout", "early", "late", "lateRush", "same")


def strata(w, layout):
    yield "all"
    yield "fit_1_5" if layout <= 5 else "heldout_6_8"
    yield "extra" if w.extra else "retained"
    if w.clean:
        yield "clean"
    yield "outage" if w.outage else "no_outage"
    yield f"layout_{layout}"


def pct(x, y):
    return 100*x/y if y else ""


class Group:
    def __init__(self):
        self.days = defaultdict(lambda: [0.] * len(METRICS) + [0])
        self.windows = set()
        self.runs = self.worst = 0
        self.raw = Counter()

    def add(self, seed, day, values, counts, worst):
        self.windows.add(seed)
        r = self.days[day]
        for i, value in enumerate(values):
            r[i] += value
        r[-1] += 1
        self.runs += 1
        self.raw.update(counts)
        self.worst = max(self.worst, worst)

    def summarize(self, scope, n, p, model):
        self.index = tuple(sorted(self.days))
        self.daily = [[self.days[d][i]/self.days[d][-1] for d in self.index]
                      for i in range(len(METRICS))]
        self.means = [math.fsum(v)/len(v) for v in self.daily]
        self.days.clear()
        common = dict(scope=scope, fleet=n, pulse=p, model=model, days=len(self.index),
                      windows=len(self.windows), runs=self.runs)
        summary = dict(common, **dict(zip(METRICS, self.means)))
        c = self.raw
        raw = dict(common, steps=c["steps"], saved=c["saved"], spent=c["spent"],
                   net_steps_saved=c["saved"]-c["spent"],
                   total_steps_saved_pct=pct(c["saved"]-c["spent"], c["fixed_steps"]),
                   reviews=c["reviews"], overrides=c["overrides"], branches=c["branches"],
                   hits=c["hits"], runs_with_hits=c["cached"], attempts=c["attempt"],
                   completed=c["attempt"]-c["timeout"], timeouts=c["timeout"],
                   accepted=c["accept"], accepted_pct_attempts=pct(c["accept"], c["attempt"]),
                   changed_delivery_runs=self.runs-c["same"], unchanged_delivery_runs=c["same"],
                   earlier_orders=c["early"], later_orders=c["late"], later_urgent=c["lateRush"],
                   later_ordinary=c["late"]-c["lateRush"], runs_with_delays=c["delay_runs"],
                   runs_with_urgent_delays=c["urgent_runs"], runs_over_10s=c["long_runs"],
                   runs_violating_either_limit=c["violations"], worst_delay_s=2*self.worst,
                   total_delay_s=2*c["sumLate"], total_advance_s=2*c["sumEarly"],
                   net_advance_s=2*(c["sumEarly"]-c["sumLate"]))
        return summary, raw


class Match:
    """Count paired outcomes on individual scenarios before any date weighting."""
    def __init__(self):
        self.weak = self.strict = self.over = self.cheaper = self.ties = 0
        self.wins = [0]*6
        self.losses = [0]*6

    def add(self, changes, step_diff):
        worse = 1 in changes
        better = -1 in changes
        self.weak += not worse
        self.strict += better and not worse
        self.over += step_diff > 0
        self.cheaper += step_diff < 0
        self.ties += not better and not worse
        for i, sign in enumerate(changes):
            self.wins[i] += sign < 0
            self.losses[i] += sign > 0

    def report(self, scope, n, p, model, ref, a, b):
        require(a.index == b.index and a.runs == b.runs and a.windows == b.windows,
                "Mismatched comparison")
        rec = dict(scope=scope, fleet=n, pulse=p, model=model, reference=ref, days=len(a.index),
                   windows=len(a.windows), runs=a.runs, no_regression=self.weak,
                   strict_pareto=self.strict, all_six_equal=self.ties,
                   any_regression=a.runs-self.weak, fewer_steps=self.cheaper, more_steps=self.over,
                   steps_saved_pct=pct(b.means[7]-a.means[7], b.means[7]))
        for i, name in enumerate(METRICS):
            delta = a.means[i]-b.means[i]
            rec["delta_"+name] = delta
            if i in (0, 1):
                rec["pct_"+name] = pct(delta, b.means[i])
            if i < 6:
                rec["runs_won_"+name] = self.wins[i]
                rec["runs_lost_"+name] = self.losses[i]
            if i < 6 or i == 7:
                differences = [x-y for x, y in zip(a.daily[i], b.daily[i])]
                sign = 1 if i == 0 else -1
                rec["days_won_"+name] = sum(d*sign > 1e-9 for d in differences)
                rec["days_lost_"+name] = sum(d*sign < -1e-9 for d in differences)
                count = len(differences)
                ss = math.fsum((d-delta)**2 for d in differences)
                rec["day_se_"+name] = math.sqrt(ss/(count*(count-1))) if count > 1 else ""
        return rec


def counters(x, baseline):
    return dict({k: getattr(x, k) for k in COUNTS}, fixed_steps=baseline.steps,
                branches=2*x.reviews-x.hits, cached=int(x.hits > 0), sumEarly=x.sumEarly,
                sumLate=x.sumLate, delay_runs=int(x.late > 0), urgent_runs=int(x.lateRush > 0),
                long_runs=int(x.worst > 5), violations=int(x.lateRush > 0 or x.worst > 5))


def example(key, w, xs, ys):
    s, n, l, p = key
    f, c, u, g = xs
    cause = []
    if u.lateRush:
        cause.append("urgent")
    if u.worst > 5:
        cause.append("over_10s")
    row = dict(seed=s, fleet=n, layout=l, pulse=p, date_id=w.day, outage=w.outage,
               accepted_by_carry=g.accept, blocked_by="+".join(cause),
               fixed_steps=f.steps, cached_steps=c.steps, final_steps=u.steps,
               earlier=u.early, later=u.late, later_urgent=u.lateRush,
               worst_delay_s=2*u.worst, total_delay_s=2*u.sumLate, total_advance_s=2*u.sumEarly)
    for i, m in enumerate(METRICS[:7]):
        row["free_minus_fixed_"+m] = ys[2][i]-ys[0][i]
    return row


def aggregate():
    groups = defaultdict(Group)
    paired = defaultdict(Match)
    examples = []
    for key, w, xs in episodes():
        seed, n, layout, p = key
        ys = [metrics(x) for x in xs]
        counts = [counters(x, xs[0]) for x in xs]
        objective = [costs(x, w.priority) for x in xs]
        contrasts = []
        for i, j in PAIRS:
            signs = [(a > b)-(a < b) for a, b in zip(objective[i], objective[j])]
            contrasts.append((i, j, signs, xs[i].steps-xs[j].steps))
        if xs[2].accept:
            examples.append(example(key, w, xs, ys))
        for scope in strata(w, layout):
            for i, x in enumerate(xs):
                groups[scope, n, p, i].add(seed, w.day, ys[i], counts[i], x.worst)
            for i, j, signs, steps in contrasts:
                paired[scope, n, p, i, j].add(signs, steps)

    means, reviews, differences = [], [], []
    for scope, n, p in product(SCOPES, (32, 128), (0, 1)):
        for i, m in enumerate(POLICIES):
            rec, raw = groups[scope, n, p, i].summarize(scope, n, p, m)
            means.append(rec)
            reviews.append(raw)
        for i, j in PAIRS:
            d = paired[scope, n, p, i, j]
            rec = d.report(scope, n, p, POLICIES[i], POLICIES[j],
                           groups[scope, n, p, i], groups[scope, n, p, j])
            differences.append(rec)
    examples.sort(key=lambda r: tuple(r[k] for k in ("seed", "fleet", "layout", "pulse")))
    require(sum(r["runs"] for r in means if r["scope"] == "all") == 4*SCORED,
            "Incorrect active denominator")
    require(len(examples) == sum(r["accepted"] for r in reviews if r["scope"] == "all"
                                and r["model"] == "Free36"), "Missing case")
    return means, differences, reviews, examples


def csv_text(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({k: f"{v:.10f}" if isinstance(v, float) else v for k, v in r.items()})
    return f.getvalue()


def check_fixed_means(means):
    actual = {(r["scope"], r["fleet"], r["pulse"]): r for r in means if r["model"] == "Fixed35"}
    seen = set()
    for name in ("results.csv", "layouts.csv"):
        with (ROOT / "benchmark" / name).open(encoding="ascii", newline="") as f:
            for old in csv.DictReader(f):
                if old["method"] != "Fixed35":
                    continue
                key = old["scope"], int(old["fleet"]), int(old["pulse"])
                require(key not in seen, "Duplicate archived group", key)
                seen.add(key)
                for field in ("days", "runs", "windows", *METRICS[:8], "reviews"):
                    require(abs(actual[key][field]-float(old[field])) < 1e-8,
                            "V35 grouped mean mismatch", (*key, field))
    require(len(seen) == 48, "Expected 48 archived Fixed35 groups")


def main(write=False):
    means, paired, reviews, examples = aggregate()
    check_fixed_means(means)
    files = {"metrics36.csv": csv_text(means), "paired36.csv": csv_text(paired),
             "review36.csv": csv_text(reviews), "changes36.csv": csv_text(examples),
             "overview36.svg": render(means, paired, reviews)}
    create = not any((HERE / f).exists() for f in files)
    for name, text in files.items():
        path = HERE / name
        if write or create:
            path.write_text(text, encoding="utf-8", newline="\n")
        else:
            require(path.read_text(encoding="utf-8") == text, "Reproduction failure", name)
    print("PASS. 94,656 matches with V35. Excluded 9,072 unchanged bursts. Scored 85,584 scenarios.")
    print("Day-weighted reduction in branch steps relative to Fixed35")
    for r in paired:
        if r["scope"] == "all" and r["reference"] == "Fixed35" and r["model"] != "Free36":
            print(f"{r['fleet']:3} robots  pulse {r['pulse']}  {r['model']}  "
                  f"{r['steps_saved_pct']:8.4f}%   {r['strict_pareto']:,} strict improvements")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate the CSVs and SVG")
    main(parser.parse_args().write)
