"""Recompute all V37 tables from the archived paired experiments with Python 3.10+."""
import argparse
import csv
import io
import json
import math
import sys
from collections import defaultdict

sys.dont_write_bytecode = True
from audit37 import (
    HERE, ROOT, POLICIES, F, G, A, H, E, T, M, B, SCORED,
    costs, delay, episodes, require, require_close, values,
)
from figure37 import render

NAMES = ("rate", "wh", "rush_s", "p95_s", "p99_s", "maximum_s", "utility",
         "steps", "branches", "reviews", "finish_s")
COST_SIGN = (1, -1, -1, -1, -1, -1)
PAIRS = ((M, F), (M, G), (M, A), (M, H), (M, E), (M, T), (M, B), (G, F),
         (A, G), (T, G), (B, F), (B, G), (H, G), (E, G))
BASIC = ("all", "dev", "test", "test_dates", "test_layouts", "joint",
         "date_only", "layout_only", "outage", "clear")
SCOPES = BASIC + tuple("layout_"+str(i) for i in range(1, 9))
MONTH = json.loads((ROOT/"data"/"source35.json").read_text("utf-8-sig"))["dayDates"]


def scopes(w, layout):
    yield "all"
    yield "layout_"+str(layout)
    yield "outage" if w.outage else "clear"
    if w.day <= 120 and layout <= 5:
        yield "dev"
    else:
        yield "test"
        if w.day > 120:
            yield "test_dates"
        if layout > 5:
            yield "test_layouts"
        if layout > 5 and w.day > 120:
            yield "joint"
        else:
            yield "date_only" if layout <= 5 else "layout_only"


def mean(xs):
    return math.fsum(xs) / len(xs)


def pct(a, b):
    return 100*a/b if b else ""


def csv_text(records):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        writer.writerow({k: f"{v:.10f}" if type(v) is float else v for k, v in rec.items()})
    return f.getvalue()


def update(total, items):
    for i, value in enumerate(items):
        total[i] += value


def day_template():
    return [0.] * (len(NAMES) + 1)


class Daily:
    def __init__(self):
        self.data = defaultdict(day_template)

    def add(self, day, points):
        row = self.data[day]
        update(row, points)
        row[-1] += 1

    def finish(self):
        self.days = sorted(self.data)
        self.series = [[self.data[d][i] / self.data[d][-1] for d in self.days]
                       for i in range(len(NAMES))]
        self.data.clear()
        self.means = list(map(mean, self.series))


GATES = ("steps", "branches", "reviews", "attempts", "completed", "timeouts", "six_pass",
         "failed_six", "veto_urgent", "veto_cap", "veto_net", "accepted", "cap_sum_s")
ORDERS = ("early", "late", "late_urgent", "delay_s", "advance_s", "runs_with_late",
          "runs_with_late_urgent", "runs_over_10s")
POINTS = ("strict_pareto", "all_six_equal", "any_regression", "all_three_won", "all_three_held",
          "win_utility", "lose_utility", "fewer_steps", "more_steps",
          "p95_win_p99_loss", "p95_win_max_loss") + tuple(
    "runs_"+sign+"_"+k for k in NAMES[:6] for sign in ("won", "lost"))


GATE_PAIRS = ((M, T), (A, G))
GATE_SWITCH = ("completed", "both_accept", "neither_accept", "adaptive_only",
               "fixed_only", "adaptive_only_faster", "fixed_only_faster",
               "adaptive_only_delay_s", "fixed_only_delay_s",
               "adaptive_only_advance_s", "fixed_only_advance_s",
               "fixed_only_negative_net", "fixed_only_lower_limit")


def gate_switch(adapt, fixed):
    done = adapt.attempt - adapt.timeout
    gain = int(adapt.candFinish > 0)
    added = int(adapt.accept > fixed.accept)
    dropped = int(adapt.accept < fixed.accept)
    summary = (done, adapt.accept and fixed.accept, done and not (adapt.accept or fixed.accept),
               added, dropped, added*gain, dropped*gain, added*2*adapt.candLate,
               dropped*2*adapt.candLate, added*2*adapt.candEarly, dropped*2*adapt.candEarly,
               dropped*(adapt.candLate > adapt.candEarly), dropped*(adapt.candWorst > adapt.cap))
    return summary, added*2*adapt.candWorst, dropped*2*adapt.candWorst


def gate_info(x):
    done = x.attempt-x.timeout
    rush_veto = x.candSix and x.candRush > 0
    cap_veto = x.candSix and not rush_veto and x.candWorst > x.cap
    net_veto = x.candSix - rush_veto - cap_veto - x.accept
    require(net_veto >= 0, "Wrong rejection counts")
    return (x.steps, x.branches, x.reviews, x.attempt, done, x.timeout, x.candSix,
            done-x.candSix, rush_veto, cap_veto, net_veto, x.accept, 2*x.cap*done)


def order_info(x, ref):
    d = delay(x, ref)
    return (d.early, d.late, d.urgent, 2*d.delay, 2*d.advance, d.late > 0,
            d.urgent > 0, d.worst > 5), 2*d.worst


def paired_info(a, b, va, vb):
    signs = [(x > y) - (x < y) for x, y in zip(a, b)]
    lost = 1 in signs
    won = -1 in signs
    return (won and not lost, not won and not lost, lost, max(signs[:3]) == -1,
            max(signs[:3]) <= 0, va[6] > vb[6]+1e-9, va[6] < vb[6]-1e-9, va[7] < vb[7],
            va[7] > vb[7], signs[3] < 0 < signs[4], signs[3] < 0 < signs[5],
            *(flag for s in signs for flag in (s < 0, s > 0)))


def contrasts(first, second, tag):
    require(first.days == second.days, "Unpaired dates", tag)
    summary, stability, diffs = {}, {}, []
    for i, name in enumerate(NAMES):
        delta = first.means[i]-second.means[i]
        summary["delta_"+name] = delta
        if i < 3:
            summary["pct_"+name] = pct(delta, second.means[i])
        if i >= 6:
            continue
        daily = [x-y for x, y in zip(first.series[i], second.series[i])]
        diffs.append(daily)
        summary["days_won_"+name] = sum(d*COST_SIGN[i] > 1e-9 for d in daily)
        summary["days_lost_"+name] = sum(d*COST_SIGN[i] < -1e-9 for d in daily)

    def win3(d):
        return d[0] > 1e-9 and d[1] < -1e-9 and d[2] < -1e-9

    summary["days_all_three_won"] = sum(win3(row) for row in zip(*diffs[:3]))
    summary["steps_saved_pct"] = pct(-summary["delta_steps"], second.means[7])
    by_month = defaultdict(list)
    for i, day in enumerate(first.days):
        by_month[MONTH[day][:7]].append(i)
    if len(by_month) < 2:
        return summary, None
    stability.update(months=len(by_month))
    monthly, without = [], []
    for indices in by_month.values():
        monthly.append([mean([v[t] for t in indices]) for v in diffs])
        without.append([(math.fsum(v)-math.fsum(v[t] for t in indices))/(len(v)-len(indices))
                        for v in diffs])
    stability["months_all_three_won"] = sum(win3(v) for v in monthly)
    stability["omissions_all_three_won"] = sum(win3(v) for v in without)
    for i, name in enumerate(NAMES[:6]):
        stability["months_won_"+name] = sum(v[i]*COST_SIGN[i] > 1e-9 for v in monthly)
        stability["months_lost_"+name] = sum(v[i]*COST_SIGN[i] < -1e-9 for v in monthly)
        stability["omit_min_delta_"+name] = min(v[i] for v in without)
        stability["omit_max_delta_"+name] = max(v[i] for v in without)
    return summary, stability


def select_limits():
    return defaultdict(lambda: [0]*len(GATES))


class Pool:
    def __init__(self):
        self.groups = [Daily() for _ in POLICIES]
        self.steps = [0] * len(POLICIES)
        self.gates = [[0]*len(GATES) for _ in POLICIES]
        self.limits = [select_limits() for _ in POLICIES]
        self.pairs = [[0]*len(POINTS) for _ in PAIRS]
        self.order = [[0]*len(ORDERS) for _ in range(2*len(POLICIES))]
        self.worst = [0]*len(self.order)
        self.switches = [[0]*len(GATE_SWITCH) for _ in GATE_PAIRS]
        self.extremes = [[0, 0] for _ in GATE_PAIRS]
        self.windows = set()
        self.runs = self.urgent = 0

    def add(self, seed, w, points, gates, comparisons, ledgers, switches):
        self.windows.add(seed)
        self.runs += 1
        self.urgent += w.priority
        for i, (v, g) in enumerate(zip(points, gates)):
            self.groups[i].add(w.day, v)
            self.steps[i] = max(self.steps[i], g[0])
            update(self.gates[i], g)
            if g[4]:
                update(self.limits[i][g[-1]], g)
        for j, (vector, high, low) in enumerate(switches):
            update(self.switches[j], vector)
            self.extremes[j][0] = max(self.extremes[j][0], high)
            self.extremes[j][1] = max(self.extremes[j][1], low)
        for group, val in zip(self.pairs, comparisons):
            update(group, val)
        for j, (v, worst) in enumerate(ledgers):
            update(self.order[j], v)
            self.worst[j] = max(self.worst[j], worst)

    def report(self, scope, pulse, output):
        for g in self.groups:
            g.finish()
        common = dict(scope=scope, fleet=128, pulse=pulse, days=len(self.groups[F].days),
                      windows=len(self.windows), runs=self.runs)
        for i, name in enumerate(POLICIES):
            tag = dict(common, model=name)
            output["metrics"].append(dict(tag, **dict(zip(NAMES, self.groups[i].means))))
            scores = dict(zip(GATES, self.gates[i]))
            cap_total = scores.pop("cap_sum_s")
            scores["mean_limit_s"] = cap_total/scores["completed"] if scores["completed"] else ""
            output["gates"].append(dict(tag, max_steps=self.steps[i], **scores))
            for cap, row in sorted(self.limits[i].items()):
                rec = dict(zip(GATES, row))
                output["limits"].append(dict(tag, limit_s=cap,
                    **{k: rec[k] for k in GATES[4:-1] if k != "timeouts"}))
            for ref in (F, G):
                if i == ref:
                    continue
                idx = 2*i+ref
                totals = dict(zip(ORDERS, self.order[idx]))
                net = totals["advance_s"]-totals["delay_s"]
                output["orders"].append(dict(tag, reference=POLICIES[ref], orders=self.runs*192,
                     urgent_orders=self.urgent, worst_delay_s=self.worst[idx], net_advance_s=net, **totals))
        for k, (i, j) in enumerate(GATE_PAIRS):
            tag = dict(common, model=POLICIES[i], reference=POLICIES[j])
            gate = dict(zip(GATE_SWITCH, self.switches[k]))
            require(gate["completed"] == sum(self.switches[k][1:5]), "Missing gate cases", tag)
            delay_delta = gate["adaptive_only_delay_s"] - gate["fixed_only_delay_s"]
            net_delta = gate["adaptive_only_advance_s"] - gate["fixed_only_advance_s"] - delay_delta
            actual = self.order[2*i]
            control = self.order[2*j]
            require(net_delta == (actual[4]-actual[3]) - (control[4]-control[3]),
                    "Net order clocks disagree with gate decisions", tag)
            output["gate_pairs"].append(dict(tag, **gate,
                adaptive_only_worst_s=self.extremes[k][0], fixed_only_worst_s=self.extremes[k][1],
                change_in_third_delay_s=delay_delta, change_in_net_advance_s=net_delta))
        for p, (i, j) in enumerate(PAIRS):
            tag = dict(common, model=POLICIES[i], reference=POLICIES[j])
            summary, stability = contrasts(self.groups[i], self.groups[j], tag)
            counts = dict(zip(POINTS, self.pairs[p]))
            require(sum(self.pairs[p][:3]) == self.runs, "Paired outcomes incomplete", tag)
            output["paired"].append(dict(tag, **counts, **summary))
            if stability:
                output["robust"].append(dict(tag, **stability))


class Selection:
    """Post-hoc illustrations confined to the evaluation region."""
    def __init__(self):
        self.best = {}

    def consider(self, key, w, xs, points, obj):
        seed, _, layout, p = key
        if w.day <= 120 and layout <= 5:
            return
        m, t = xs[M], xs[T]

        def pick(reason, measure=0):
            selection = (p, reason)
            rank = (-measure, key)
            if selection not in self.best or rank < self.best[selection][0]:
                self.best[selection] = (rank, key, w, xs, points)

        if m.accept > t.accept:
            pick("first_adaptive_only")
        if m.accept < t.accept:
            pick("first_fixed_only")
        if m.steps <= min(xs[F].steps, xs[G].steps) and all(
                obj[M][j] < min(obj[F][j], obj[G][j]) for j in range(3)):
            pick("first_three_gains_within_both_budgets")
        if m.gWorst:
            pick("largest_order_delay_vs_Carry36", m.gWorst)
        if obj[M][2] > obj[G][2]:
            pick("largest_urgent_mean_loss_vs_Carry36", points[M][2]-points[G][2])
        if m.p95 < xs[G].p95 and m.p99 > xs[G].p99:
            pick("first_p95_win_p99_loss_vs_Carry36")

    def rows(self):
        for (p, case), (_, key, w, xs, vals) in sorted(self.best.items()):
            m = xs[M]
            row = dict(case=case, pulse=p, seed=key[0], fleet=key[1], layout=key[2], day=w.day,
                       outage=w.outage, urgency_count=w.priority, accepted_adaptive=m.accept,
                       accepted_fixed=xs[T].accept, third_complete=m.attempt-m.timeout,
                       limit_s=2*m.cap if m.cap >= 0 else "",
                       candidate_worst_s=2*m.candWorst, candidate_advance_s=2*m.candEarly,
                       candidate_delay_s=2*m.candLate, candidate_last_exit_gain_s=2*m.candFinish,
                       later_than_Carry36=m.gLate, later_urgent_than_Carry36=m.gLateRush,
                       worst_delay_vs_Carry36_s=2*m.gWorst)
            for i in (F, G, T, M, B):
                for j in (0, 1, 2, 3, 4, 5, 7, 10):
                    row[POLICIES[i]+"_"+NAMES[j]] = vals[i][j]
            yield row


def aggregate(stream):
    selected = Selection()
    pools = defaultdict(Pool)
    for key, w, xs in stream:
        seed, n, layout, pulse = key
        points = [values(x) for x in xs]
        obj = [costs(x, w.priority) for x in xs]
        selected.consider(key, w, xs, points, obj)
        comparisons = [paired_info(obj[i], obj[j], points[i], points[j]) for i, j in PAIRS]
        gates = [gate_info(x) for x in xs]
        ledgers = [order_info(x, ref) for x in xs for ref in (F, G)]
        switches = [gate_switch(xs[i], xs[j]) for i, j in GATE_PAIRS]
        for scope in scopes(w, layout):
            pools[scope, pulse].add(seed, w, points, gates, comparisons, ledgers, switches)
    tables = defaultdict(list)
    for scope in SCOPES:
        for pulse in (0, 1):
            if (scope, pulse) in pools:
                pools[scope, pulse].report(scope, pulse, tables)
    tables["cases"] = list(selected.rows())
    return tables


def reference_checks(tables):
    lookup = {(r["scope"], r["pulse"], r["model"]): r for r in tables["metrics"]}
    require(len(lookup) == 2*len(POLICIES)*len(SCOPES), "Missing scenarios or strata")
    for p, expected in ((0, (23664, 3445, 20219, 6807)), (1, (19128, 2800, 16328, 5493))):
        for s, total in zip(("all", "dev", "test", "joint"), expected):
            for model in POLICIES:
                require(lookup[s,p,model]["runs"] == total, "Unexpected stratum size", (s,p))
    prior = ROOT/"upgrade"/"analysis"/"metrics36.csv"
    checked = 0
    with prior.open(encoding="ascii", newline="") as f:
        for row in csv.DictReader(f):
            if row["fleet"] != "128" or row["model"] not in POLICIES[:2]:
                continue
            scope = {"no_outage": "clear", "heldout_6_8": "test_layouts"}.get(row["scope"], row["scope"])
            label = (scope, int(row["pulse"]), row["model"])
            if label in lookup:
                for field in ("days", "windows", "runs", *NAMES[:-1]):
                    require_close(lookup[label][field], float(row[field]), (*label, field))
                checked += 1
    require(checked == 48, "Frozen summary coverage")
    require(sum(r["runs"] for r in tables["metrics"] if r["scope"] == "all") ==
            SCORED*len(POLICIES), "Mismatched scored totals")
    for r in tables["gates"]:
        require(r["attempts"] == r["timeouts"]+r["completed"] and
                r["completed"] == r["six_pass"]+r["failed_six"] and
                r["six_pass"] == sum(r[k] for k in ("accepted","veto_urgent","veto_cap","veto_net")),
                "Unaccounted decision", r)


def print_summary(tables):
    print("PASS. 47,328 scenarios matched frozen controls. 4,536 unchanged bursts removed.")
    print("Day-weighted deltas relative to Carry36. Throughput and energy in percent. Latencies in seconds.")
    for r in tables["paired"]:
        if r["scope"] in ("all", "test", "joint") and r["model"] in ("Main37","Tight37") and r["reference"]=="Carry36":
            print(f'{r["scope"]:6}  pulse {r["pulse"]}  {r["model"]:10}  '
                  f'{r["pct_rate"]:+.4f}%  {r["pct_wh"]:+.4f}%  {r["delta_rush_s"]:+.3f}  '
                  f'{r["delta_p95_s"]:+.3f}  {r["delta_p99_s"]:+.3f}  {r["delta_maximum_s"]:+.3f}')


def main(write):
    result = aggregate(episodes())
    reference_checks(result)
    files = {k+"37.csv": csv_text(rows) for k, rows in result.items()}
    files["overview37.svg"] = render(result)
    for name, content in files.items():
        dest = HERE / name
        if write:
            dest.write_text(content, encoding="utf-8", newline="\n")
        else:
            require(dest.read_text(encoding="utf-8") == content, "Reproduction mismatch", name)
    print_summary(result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="Replace V37 tables and chart")
    main(cli.parse_args().write)
