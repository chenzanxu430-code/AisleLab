"""Build or verify the offline V40 dispatch and delay study. Python 3.10+."""
import argparse
import csv
import gzip
import json
import math
import re
from functools import lru_cache
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "Replay40.html"
# Only these runs supply stage times and candidate probes. Others supply exit times only.
CASES = ((974125, 8, 0, (111, 136), ("Main38", "Main39", "Fixed39", "Main40")),
         (974189, 5, 0, (93, 171), ("Carry36", "Main38", "Main39", "Main40")),
         (972128, 8, 1, (157,), ("Main40",)))
CODES = {"Carry36":"g", "Main38":"h", "Main39":"v", "Fixed39":"c", "NoGroup40":"a",
         "NoSlack40":"b", "NoRoute40":"d", "NoFast40":"e", "Main40":"f"}
REFERENCES = tuple(CODES)[:4]
JOB = "order release urgent dispatch robot qc pack delivered".split()
STAGES = "arrivePick arriveQC startQC arrivePack startPack startBelt returned".split()
MEASURES = "rate wh rush_s pre95_s pre99_s premax_s p95_s p99_s maximum_s steps".split()


def check(test, text):
    if not test:
        raise ValueError(text)


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read(name):
    return json.loads((ROOT / name).read_text("utf-8-sig"))


@lru_cache(maxsize=2)
def settings(version):
    """Read integer literals from the archived pricing configuration."""
    folder = ROOT if version == 40 else ROOT.parent / "v39"
    source = (folder / "matlab" / f"config{version}.m").read_text(encoding="utf-8-sig")
    source = "\n".join(line.split("%", 1)[0] for line in source.splitlines())
    return {name: int(value) for name, value in
            re.findall(r"\bf\.(\w+)\s*=\s*(-?\d+)\s*;", source)}


def verify_bid(r, label):
    """Reprice the ordinary order using only the selected decision state."""
    old, new = settings(39), settings(40)
    check(old["B"] == old["H"] == old["I"] == 0, label)
    size = r["samePickup"]
    group = 0
    if size > 1 and r["remaining"] <= new["To"]:
        group = new["Group"] * min(new["Cap"], size - 1) + new["Same"] * r["firstInGroup"]

    def cutoff(c):
        return c["T"] - math.trunc((c["C"]*min(80, r["pending"]) + c["S"]*r["span"]) / 10)

    def credit(c):
        return old["W"] * max(0, r["age"]-cutoff(c)) * old["A"] // 100

    slack = credit(new) - credit(old)
    if r["remaining"] > 96:
        slack += (new["E"] - old["E"]) * r["bestPickup"]
    if r["pending"] <= 48:
        slack += new["Brake"] * r["bestPickup"]
    check((r["deadline"], r["groupBid"], r["slackBid"]) == (cutoff(new), group, slack), label)


def ledger(trace, path, prefix, native_only):
    model, seed = trace["method"], trace["seed"]
    jobs = []
    for i, job in enumerate(trace["jobs"], 1):
        row = {k: int(job[{"order": "job", "dispatch": "tick"}.get(k, k)]) for k in JOB + STAGES}
        row["waitPack"] = row["startPack"] - row["arrivePack"]
        row["waitQC"] = row["startQC"] - row["arriveQC"]
        check(row["order"] == i and 1 <= row["robot"] <= 128 and row["urgent"] in (0, 1)
              and row["release"] <= row["dispatch"] <= row["arrivePick"] <= row["arriveQC"]
              <= row["startQC"] <= row["arrivePack"] <= row["startPack"] < row["startBelt"]
              and row["startBelt"] + 8 == row["delivered"] and row["dispatch"] % 2 == 0,
              f"{path} order {i}")
        jobs.append(row)
    check(len(jobs) == 192 and trace["stats"]["finish"] == max(j["delivered"] for j in jobs), path)
    if native_only:
        return jobs
    report = read(prefix + ".json")
    h = report["host"]
    check(report["seed"] == seed and report["layout"] == trace["layout"] and report["pulse"] == trace["pulse"]
          and report["policy"] == model and report["tickSeconds"] == 2 and report["robots"] == 128
          and report["orders"] == 192 and report["outages"] == trace["outages"], prefix)
    check((ROOT / (prefix + ".slx")).is_file() and h["model"] == Path(prefix).name, prefix)
    check(h["engine"] == "Simulink" and h["mode"] == "normal" and h["reopened"] and h["matchedStates"]
          and h["matchedCache"] and h["matchedDiagnostics"] and h["samples"] == len(trace["ticks"])
          and h["maxActionError"] == h["maxKpiError"] == 0, prefix)
    check(all(trace["stats"][k] == report["stats"][k] for k in ("finish", "steps", "branches")), prefix)
    host_jobs = [{k: int(v) for k, v in r.items()} for r in rows(prefix + "_orders.csv")]
    check(jobs == host_jobs, f"{prefix} host order times")
    return jobs


def diagnostics(file, history, jobs, order):
    """Keep every tick, including times with no actual dispatch opportunity."""
    j = jobs[order-1]
    probes = [{k: int(v) for k, v in row.items()} for row in rows(file)]
    for t, r in zip(range(j["release"], j["dispatch"]+1), probes, strict=True):
        label = f"{file} at tick {t}"
        check(r["order"] == order and r["tick"] == t and r["age"] == t - j["release"], label)
        pending = sum(job["release"] <= t <= job["dispatch"] for job in jobs)
        # In these recorded intervals eight robots remain at their chargers.
        check(history[t]["tick"] == t and history[t]["active"] + r["free"] == 120, label)
        check(all(r[k] in (0, 1) for k in ("opportunity", "seeded", "inPool", "immediate",
                                          "selected")), label)
        ready = t % 2 == 0 and pending > 0 and r["free"] > 0
        check(r["pending"] == pending == history[t]["pending"] and r["opportunity"] == int(ready), label)
        issued = sum(job["dispatch"] == t for job in jobs)
        check(issued == (min(r["free"], pending, 4) if ready else 0), label)
        check(0 <= r["poolPosition"] <= r["poolSize"] <= pending and
              (r["poolPosition"] > 0) == bool(r["inPool"]), label)
        check(r["selected"] == int(t == j["dispatch"]) and
              r["robot"] == (j["robot"] if r["selected"] else 0), label)
        check(not (r["immediate"] or r["seeded"] or r["selected"]) or r["inPool"], label)
        check(r["poolSize"] == (min(16, pending) if ready else 0), label)
        check(r["seeded"] == int(0 < r["poolPosition"] <= issued), label)
        if not ready or r["seeded"]:
            check(r["fillRank"] == 0, label)
        else:
            check(0 < r["fillRank"] <= pending - issued, label)
            check(r["poolPosition"] == (issued + r["fillRank"]
                  if issued + r["fillRank"] <= r["poolSize"] else 0), label)
    return probes


def scenario(seed, layout, pulse, orders, methods, native_only):
    runs = []
    for model in methods:
        old = seed == 974189 and model != "Main40"
        version = 39 if old else 40
        folder = "../v39/" if old else ""
        stem = f"{folder}host/Aisle{version}_{model}_L{layout}_N128_S{seed}_P{pulse}"
        path = f"{folder}matlab/traces/{seed}_{model}_P{pulse}"
        trace = read(path + ".json")
        check([trace[k] for k in ("seed", "layout", "pulse", "fleet", "method", "tickSeconds")]
              == [seed, layout, pulse, 128, model, 2] and trace["outages"], path)
        jobs = ledger(trace, path, stem, native_only)
        probes = {}
        for order in orders:
            if old and order == 171:
                continue  # V39 archived only the #93 candidate history.
            diagnostic = path + f"_order{order}.csv"
            log = diagnostics(diagnostic, trace["ticks"], jobs, order)
            gap = path + f"_gap{order}.csv" if model != "Carry36" else None
            if gap:
                for r, raw in zip((r for r in log if r["inPool"]), rows(gap), strict=True):
                    item = {k: int(v) for k, v in raw.items()}
                    check(item["tick"] == r["tick"] and item["order"] == order and
                          item["forcedCost"] - item["decidedCost"] == item["gap"] >= 0 and
                          (not r["selected"] or item["gap"] == 0), gap)
                    r.update(item)
            if model == "Main40":
                for r in log:
                    if not r["opportunity"]:
                        continue
                    t = r["tick"]
                    group = [j["order"] for j, pos in zip(jobs, trace["pick"], strict=True)
                             if not j["urgent"] and j["release"] <= t <= j["dispatch"]
                             and pos == trace["pick"][order-1]]
                    check(order in group and len(group) == r["samePickup"] and
                          r["remaining"] == sum(j["dispatch"] >= t for j in jobs) and
                          r["pickupRoom"] == max(0, 18-r["bestPickup"]), diagnostic)
                    check(r["firstInGroup"] == int(order == min(group)), diagnostic)
                    check(len(group) > 1 or r["groupBid"] == 0, diagnostic)
                    verify_bid(r, f"{diagnostic} tick {t}")
            probes[order] = dict(rows=log, source=diagnostic, gapSource=gap)
        stats = trace["stats"]
        for i in orders:
            j = jobs[i-1]
            j.update(kg=trace["jobs"][i-1]["kg"], xy=trace["pick"][i-1])
        runs.append(dict(name=model, jobs=jobs, probes=probes, version=version, trace=path + ".json",
                         host=None if native_only else stem, steps=stats["steps"],
                         finish=stats["finish"], samples=len(trace["ticks"])))
    for each in zip(*(run["jobs"] for run in runs), strict=True):
        check(len({(j["release"], j["urgent"]) for j in each}) == 1, str(seed))
    for i in orders:
        check(len({(r["jobs"][i-1]["kg"], tuple(r["jobs"][i-1]["xy"])) for r in runs}) == 1,
              "Pickup or weight changed")
    return dict(seed=seed, layout=layout, pulse=pulse, orders=orders, runs=runs,
                exits={name: [] for name in CODES})


def check_stories(stories):
    primary, prior, burst = stories
    old = primary["runs"][1]
    for order, kg, pickup, end in ((111, 30, 53, 219), (136, 16, 56, 222)):
        job = old["jobs"][order-1]
        check(job["release"] == job["urgent"] == job["waitQC"] == job["waitPack"] == 0 and
              job["xy"] == [3, 7] and job["kg"] == kg and job["dispatch"] == 128 and
              job["arrivePick"] - job["dispatch"] == pickup and job["delivered"] == end,
              f"Main39 order {order} changed")
        log = old["probes"][order]["rows"]
        check([log[t]["bestPickup"] for t in (120, 126, 128)] == [10, 11, 30] and
              all(log[t]["inPool"] and not log[t]["selected"] for t in (120, 126)),
              f"Main39 opportunities for {order} changed")
    check(prior["exits"]["Main38"][92] == 444 and prior["exits"]["Main38"][170] == 124 and
          prior["exits"]["Main39"][92] == 142 and prior["exits"]["Main39"][170] == 432,
          "Prior transfer changed")
    check(burst["exits"]["Main39"][156] - burst["exits"]["Carry36"][156] == 274,
          "Burst reference changed")
    check(all(s["exits"]["NoGroup40"][i-1] == s["exits"]["Main40"][i-1]
              for s in (primary, prior) for i in s["orders"]), "Paired ablation changed")
    group_events = {i: [p for p in log["rows"] if p["groupBid"]]
                    for s in stories for i, log in s["runs"][-1]["probes"].items()}
    check(not any(group_events[i] for i in (111, 136, 93, 171)), "Unexpected group adjustment")
    marks = group_events[157]
    check(len(marks) == 18 and marks[0]["tick"] == 84 and marks[0]["samePickup"] == 5
          and marks[-1]["selected"] and not marks[-1]["immediate"]
          and burst["exits"]["NoGroup40"][156] == 320 and burst["exits"]["Main40"][156] == 368,
          "Burst dispatch changed")
    check(primary["runs"][-1]["jobs"][110]["dispatch"] == 12
          and primary["runs"][-1]["jobs"][135]["dispatch"] == 18
          and primary["runs"][-1]["probes"][111]["rows"][12]["poolPosition"] == 2
          and primary["runs"][-1]["probes"][136]["rows"][12]["poolPosition"] == 7,
          "Early decision changed")


def add_exits(stories):
    """Reconcile compiled exit records with each complete native history."""
    cases = {(s["seed"], s["layout"], s["pulse"]): s for s in stories}
    for raw in rows("case_orders40.csv"):
        key = tuple(int(raw[k]) for k in ("seed", "layout", "pulse"))
        if key not in cases:
            continue
        story = cases[key]
        i = int(raw["id"])
        check(i == 1 + len(story["exits"]["Main40"]) and i <= 192, key)
        for model, code in CODES.items():
            value = int(raw[code])
            check(value > int(raw["release"]), model)
            story["exits"][model].append(2*value)
        for run in story["runs"]:
            j = run["jobs"][i-1]
            check([int(raw[k]) for k in ("id", "release", "rush", CODES[run["name"]])]
                  == [j[k] for k in ("order", "release", "urgent", "delivered")], key)
    check(all(len(v) == 192 for s in stories for v in s["exits"].values()), "Exit ledger coverage")


def study():
    def table(name):
        return [r for r in rows("analysis/" + name + "40.csv") if r["scope"] == "test"]

    metrics, pairs, orders, stability = map(table, ("metrics", "paired", "orders", "stability"))
    layout = [r for r in rows("analysis/paired40.csv") if r["scope"].startswith("test_L")]
    results = []
    for p, count in enumerate((20152, 16285)):
        def get(data, model, ref=None):
            r, = [r for r in data if int(r["pulse"]) == p and r["model"] == model
                  and r.get("reference") == ref]
            check(int(r["runs"]) == count, model)
            return r

        names = [r["model"] for r in metrics if int(r["pulse"]) == p]
        means = {name: [float(get(metrics, name)[k]) for k in MEASURES] for name in names}
        checks = {}
        for ref in REFERENCES:
            pair, delays = get(pairs, "Main40", ref), get(orders, "Main40", ref)
            check(all(math.isclose(x-y, float(pair["delta_"+name]), abs_tol=1e-7)
                      for name, x, y in zip(MEASURES, means["Main40"], means[ref])), ref)
            check(int(delays["orders"]) == count*192, ref)
            checks[ref] = {k: int(delays[k]) for k in ("late", "late_urgent", "worst_s", "orders_gt_240s")}
            interval, = [r for r in stability if r["measure"] == "throughput_gain_pct"
                         and int(r["pulse"]) == p and r["model"] == "Main40" and r["reference"] == ref]
            scores = {int(r["scope"][6:]): float(r["delta_rate"]) for r in layout
                      if r["reference"] == ref and r["model"] == "Main40" and int(r["pulse"]) == p}
            check(sorted(scores) == list(range(1, 9)), ref)
            check(sum(int(pair[k]) for k in ("pareto_six", "dominated_six", "mixed_six", "tie_six"))
                  == count, f"{ref} dominance counts")
            checks[ref].update(lo=float(interval["low_025"]), hi=float(interval["high_975"]),
                               lost=sorted(i for i, d in scores.items() if d < 0),
                               anyLoss=int(pair["any_loss"]), win=int(pair["win_three"]),
                               worse=int(pair["dominated_six"]), better=int(pair["pareto_six"]),
                               mixed=int(pair["mixed_six"]), tied=int(pair["tie_six"]))
        over = {name: int(get(metrics, name)["total_pre180"]) for name in names}
        results.append(dict(runs=count, days=int(get(metrics, "Main40")["days"]),
                            means=means, changes=checks, over=over))
    return results


def crossings():
    """Rebuild threshold membership by scenario and original order ID.

    The compressed ledger retains all lines where any policy exceeded the
    two-minute threshold against Carry36. Missing lines cross neither cutoff.
    """
    labels = ("Main39", "Fixed39", "Main38", "NoGroup40", "NoSlack40", "NoRoute40")
    totals = {name: [[0, 0, 0, 0] for _ in range(2)] for name in labels}
    seen = set()
    with gzip.open(ROOT / "transfer/crossings40.csv.gz", "rt", encoding="ascii", newline="") as f:
        data = csv.reader(f)
        fields = next(data)
        check(fields == ["seed","layout","pulse","id","release","rush",*CODES.values()],
              "Crossing file header")
        col = {name: fields.index(code) - 6 for name, code in CODES.items()}
        # Use bit sets of the original IDs. They preserve membership even
        # when each controller serves different customers in its longest tail.
        for key, group in groupby(data, key=lambda r: tuple(r[:3])):
            check(key not in seen, "Repeated scenario in crossing ledger")
            seen.add(key)
            masks = [[0, 0] for _ in CODES]
            previous = 0
            for record in group:
                i = int(record[3])
                check(previous < i <= 192 and len(record) == len(fields), "Order key")
                previous = i
                exits = list(map(int, record[6:]))
                cap = exits[0]
                check(max(exits) > cap+60 and exits[-1] == exits[-2], "Crossing scope")
                for values, exit_tick in zip(masks, exits):
                    if exit_tick > cap+60:
                        values[1] |= 1 << i
                    if exit_tick > cap+120:
                        values[0] |= 1 << i
            current = masks[col["Main40"]]
            for name in labels:
                for row, old, new in zip(totals[name], masks[col[name]], current):
                    removed, added = old & ~new, new & ~old
                    row[0] += removed.bit_count()
                    row[1] += (old & new).bit_count()
                    row[2] += added.bit_count()
                    row[3] += bool(removed and added)
    records = [r for r in rows("analysis/orders40.csv")
               if r["scope"] == "test" and r["reference"] == "Carry36"]
    for name, cases in totals.items():
        for seconds, (resolved, persistent, new, both) in zip((240, 120), cases):
            field = f"orders_gt_{seconds}s"
            for policy, expected in ((name, resolved+persistent), ("Main40", new+persistent)):
                check(sum(int(r[field]) for r in records if r["model"] == policy) == expected,
                      f"{policy} threshold {seconds}")
            check(both <= min(resolved, new), "Transfer count")
    return totals


def episode_times():
    """Verify the displayed full-episode means against the retained clock rows."""
    inspected = {974517, 974189, 973785, 974507, 972725, 974125, 974833, 972788, 972128}
    windows = {int(r["seed"]): r for r in rows("../data/windows35.csv")}
    totals = {model: 0 for model in CODES}
    counts, seen = [0, 0], set()
    with gzip.open(ROOT / "clock40.csv.gz", "rt", encoding="ascii", newline="") as f:
        for row in csv.DictReader(f):
            seed, layout, pulse = key = tuple(int(row[k]) for k in ("seed","layout","pulse"))
            check(key not in seen and int(row["fleet"]) == 128, "Clock sample key")
            seen.add(key)
            window = windows[seed]
            if (seed in inspected or (int(window["day"]) <= 120 and layout <= 5) or
                    (pulse and not int(window["changed"]))):
                continue
            counts[pulse] += 1
            for model, code in CODES.items():
                totals[model] += int(row[code+"_ns"])
    check(len(seen) == 384 and counts == [159,132], "Clock sample coverage")
    times = [r for r in rows("analysis/time40.csv") if r["scope"] == "test"
             and r["sample"] == "active" and r["model"] == "Main40"]
    for r in times:
        check(int(r["runs"]) == sum(counts) and int(r["repeats"]) == 4, "Timing denominator")
        for model, field in (("Main40", "mean_us"), (r["reference"], "reference_us")):
            expected = totals[model] / (4 * 1000 * sum(counts))
            check(math.isclose(float(r[field]), expected, rel_tol=0, abs_tol=1e-6),
                  f"Stale episode timing for {model}. Recompute analysis/time40.csv from clock40.csv.gz.")
    timing = {r["reference"]: [int(r["runs"]), float(r["mean_us"]), float(r["reference_us"])]
              for r in times if r["reference"] in REFERENCES}
    check(set(timing) == set(REFERENCES), "Timing coverage")
    return timing


def dispatch_costs(path):
    costs, direct = {}, {}
    for r in rows(path):
        if r["group"] == "combined":
            check(int(r["scenarios"]) == 291 and int(r["calls"]) == 4*int(r["ticks"]), r["policy"])
            costs[r["policy"]] = [float(r[k]) for k in ("p50_us", "p95_us", "p99_us", "max_us")] + [int(r["calls"])]
            if r["policy"] == "Main40":
                direct = dict(ticks=int(r["ticks"]), delta=float(r["equal_tick_delta_us"]),
                              faster=int(r["equal_tick_faster"]), tied=int(r["equal_tick_ties"]))
    check(set(costs) == set(CODES), "Dispatch timing coverage")
    check(costs["Main40"][4] == costs["NoFast40"][4] and
          0 <= direct["faster"] + direct["tied"] <= direct["ticks"], "Paired timing coverage")
    return costs, direct


def collect(native_only=False):
    timing = episode_times()
    stories = [scenario(*case, native_only) for case in CASES]
    add_exits(stories)
    check_stories(stories)
    costs, direct = dispatch_costs("latency/latency40.csv")
    shared, paired = dispatch_costs("latency/shared_latency40.csv")
    check(all(costs[k][4] == shared[k][4] for k in CODES), "Different numbers of timed calls")
    check(all(s["exits"]["Main40"] == s["exits"]["NoFast40"] for s in stories),
          "Implementation-only control changed exit records")
    return dict(stories=stories, results=study(), timing=timing, costs=costs, direct=direct,
                crossing=crossings(), shared=shared, paired=paired,
                groupStart=settings(40)["To"], nativeOnly=native_only)


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AisleLab 40 · Who took the delay?</title>
<style>
:root{color-scheme:dark;--bg:#071620;--panel:#102736;--line:#2c495a;--ink:#f6fbfd;--muted:#bad0dc;--blue:#8dcfff;--mint:#66edc7;--gold:#ffd180;--salmon:#ff9f86;--label:#9ab8ca}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{margin:auto;width:min(1210px,94%);padding:17px 0 36px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(30px,4.2vw,54px);line-height:1.09;letter-spacing:-.04em;margin:12px 0}
h2{font-size:clamp(21px,2.5vw,26px);line-height:1.24;letter-spacing:-.025em}h3{font-size:17px}
p,small,label{color:var(--muted)}b,strong{color:var(--ink)}
a{color:var(--blue);text-underline-offset:4px}a:hover,.positive,.accent{color:var(--mint)}.negative{color:var(--salmon)}.gold{color:var(--gold)}
.row,.keys,header,nav,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.row,header,footer{justify-content:space-between}
header,footer{font-size:14px}header{padding-bottom:13px;border-bottom:1px solid var(--line)}header b{font-size:22px;letter-spacing:-.03em}
footer{margin-top:18px}
.tag{font:600 12px/1.42 Consolas,monospace;letter-spacing:.07em;text-transform:uppercase;color:var(--blue);margin-bottom:7px}
.hero{padding:20px 0 3px}.hero p{font-size:17px;max-width:1030px}
.hero .keys{margin-top:11px}.hero button{padding:6px 11px}.hero .keys small{flex:1 1 275px}
button,select,input{font:inherit;cursor:pointer;accent-color:var(--mint);max-width:100%;min-width:0}
button,select{background:#081c2a;color:var(--ink);font-size:14px;font-weight:600;border:1px solid #476779;padding:8px 12px;border-radius:7px}
button:hover,select:hover{border-color:var(--mint)}
button[aria-pressed=true]{background:var(--mint);color:#09252b;border-color:var(--mint)}
button:disabled{opacity:.5;cursor:default}:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
label{font-size:14px;display:flex;align-items:center;gap:7px}
section,article{background:var(--panel);border:1px solid var(--line);border-radius:15px;min-width:0;padding:19px}
section,.pair{margin-top:15px;scroll-margin-top:10px}
.pair,.grid,.tables{display:grid;grid-template-columns:minmax(0,1.68fr) minmax(0,1fr);gap:14px}
.pair>article:nth-child(2){background:#102d40}
.legend{display:flex;align-items:center;flex-wrap:wrap;gap:5px 12px;font-size:13px;color:var(--muted);margin:12px 0 8px}
.legend i{display:inline-block;width:12px;height:11px;border-radius:2px;margin-right:5px;vertical-align:middle}
.blocked{background:repeating-linear-gradient(125deg,#375365 0 2px,#0a1a25 2px 5px)}
.out{background:#537489}.pool{background:var(--blue)}.instant{background:var(--gold)}.sent{background:var(--mint)}
.lane{margin-top:11px}
.lane b{font-size:15px}.lane small{font-size:13px}
.track{display:grid;position:relative;gap:1px;height:21px;background:#081c29;border-radius:3px;margin-top:4px}
.track button{padding:0;min-width:0;border:none;border-radius:1px;line-height:0}
.track button:hover,.track button:focus-visible{outline:2px solid white;z-index:3}
.track .sent{box-shadow:inset 0 0 0 1px #c3ffee}
.track .blank{background:transparent}
.track i{position:absolute;top:-4px;height:29px;border:1.5px solid white;box-shadow:0 0 4px #06212e;pointer-events:none;z-index:2}
#axis{display:flex;justify-content:space-between;color:var(--muted);font:13px/1.2 Consolas,monospace;margin:9px 0}
#clock{width:100%;margin:3px 0 9px}
#play{min-width:84px}.compact{gap:6px}
#moment{font:bold 21px Consolas,monospace;color:var(--mint)}
#jump{margin-top:9px}#jump button,.shortcut{padding:5px 9px;font-size:13px}
#live{margin-top:11px}
.tagline{font-size:14px;line-height:1.35}
.outcome{border-top:1px solid var(--line);padding:10px 0}.outcome small{display:block;margin-top:3px}
.explain{border-left:3px solid var(--gold);padding-left:12px;margin-top:12px;color:var(--muted);font-size:15px}
.explain b{color:var(--gold)}
details{font-size:15px;color:var(--muted);margin-top:12px}summary{cursor:pointer;color:var(--blue);font-weight:600}
details p{margin:8px 0}.scroll{overflow:auto;min-width:0;margin:9px 0;max-height:420px}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:right;white-space:nowrap}
th,td{border-bottom:1px solid var(--line);padding:7px 6px}
th{color:var(--label);font-weight:600}th:first-child,td:first-child{text-align:left}
.current{background:#123c48;color:var(--mint);font-weight:600}
.sources{font-size:14px}.sources a{display:inline-block;margin-right:11px}
.grid{grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);gap:22px;margin:17px 0}
#cells{display:grid;grid-template-columns:repeat(16,1fr);gap:4px;margin:12px 0 0}
#cells button{aspect-ratio:1;min-width:0;padding:0;border-radius:3px;border:none;max-height:26px}
#cells .rush{border-radius:50%;box-shadow:inset 0 0 0 2px var(--bg)}
#cells button:hover,#cells button[aria-current=true]{outline:2px solid white;outline-offset:1px}
#cells button:focus-visible{outline:3px solid var(--gold)}
#hint{display:block;min-height:2.9em;margin:8px 0 5px}
#stats{font-size:14px}
#bars{margin:8px 0 0}
.bar{display:flex;background:#071924;height:18px;border-radius:4px;overflow:hidden;margin:3px 0 10px}
.pre{background:var(--gold)}.move{background:#5992bb}.wait{background:var(--salmon)}.after{background:var(--mint)}
#breakdown{min-width:0}.gap{margin:9px 0}
.tables{grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;margin:18px 0}
.tables>div{min-width:0}.tables small{display:block;margin-top:9px}.tables h3{margin-bottom:4px}
.note{border:1px solid var(--line);padding:13px;border-radius:10px;background:#0a202f}
#penalties p+p{margin-top:9px}
#study .keys,#cases .keys{margin-top:10px}
@media(max-width:950px){.pair,.tables,.grid{grid-template-columns:minmax(0,1fr)}#cells{grid-template-columns:repeat(24,1fr)}.hero p{font-size:16px}}
@media(max-width:600px){main{width:95%;padding-top:10px}article,section{padding:13px}.keys{gap:6px}
nav{gap:9px;font-size:13px}button,select{font-size:13px;padding:8px}#cells{grid-template-columns:repeat(16,1fr)}
label{flex-wrap:wrap}.tagline,th,td{font-size:13px}.track{gap:0}.track button{border-radius:0}
.lane .row{gap:2px}.lane small{font-size:12px}.lane b{font-size:14px}#moment{font-size:18px}#play{min-width:66px}
.row{gap:8px}#jump button{font-size:12px;padding:6px}#controls{gap:8px}.bar{height:16px}}

.hero{padding:13px 0 0}.hero h1{font-size:clamp(30px,4vw,47px);margin:0 0 10px}.hero .keys{margin:0}
#storyLabel{margin:10px 0 3px}.hero .intro{font-size:15px;max-width:none}
#cards{display:grid;grid-template-columns:1fr 1fr 1.2fr;gap:11px;margin-top:12px}
#cards button,#cards .total{display:block;text-align:left;border-radius:11px;background:var(--panel);padding:11px 15px;font-weight:400;color:var(--ink);font-size:16px}
#cards .total{border:1px solid #365260;background:#102e3e}
#cards button:hover,#cards button[aria-pressed=true]{border-color:var(--mint);background:#123440}
#cards button[aria-pressed=true]{box-shadow:inset 3px 0 0 0 var(--mint)}
#cards strong{font-size:21px;line-height:1.2}
#cards small{display:block;margin-top:4px;font-size:13px}
#cards .row{gap:5px}#cards .name{font-weight:650;font-size:15px}
#controls label{font-size:13px}#controls select{padding:6px 10px}
#jump button{padding:5px 8px}#jump{gap:5px}
#detail h3{margin-top:12px}
#focus{margin-bottom:5px}.trigger{margin:12px 0 8px}
#snapshot th,#snapshot td{padding:7px 5px}
#logPolicy{margin:5px 0}
#hint{min-height:2.8em}#cases .keys,#study .keys{margin-top:10px}
table#events thead{position:sticky;top:0;background:#0a202f}
#costTable tr:first-child,#costTable tr:last-child{font-weight:600}
#cpu{margin-top:16px}
#legendNote{margin:8px 0 0}
#footnotes{margin-top:10px}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.metrics div{background:#0a202f;padding:9px 11px;border-radius:8px}
.metrics b,.metrics small{display:block}
#dominance h3{margin-bottom:7px}
#dominance .bar{height:14px;margin:4px 0 8px}
#dominance .legend{margin:0 0 14px;gap:4px 14px}
.mixed{background:#5c88a3}.neutral{background:#a6b7c2}
@media(max-width:730px){#cards{grid-template-columns:1fr 1fr;gap:7px}#cards .total{grid-column:1/-1}
#cards button,#cards .total{padding:8px 11px;font-size:14px}#cards small{font-size:12px}#cards strong{font-size:18px}
#cards button .name{font-size:14px}.metrics{grid-template-columns:1fr 1fr}
#controls{gap:7px}.hero .keys{gap:6px}.hero button{font-size:13px;padding:6px 9px}}
</style>
</head>
<body>
<main>
__STATUS__
<header><b><span class="accent">▥</span> AisleLab <span class="accent">40</span></b>
<nav><a href="#choices">Dispatch replay</a><a href="#cases">Order costs</a><a href="#transfers">Delay limits</a><a href="#cpu">Compute cost</a><a href="#study">Test results</a></nav></header>
<noscript>Enable JavaScript for offline playback or read the <a href="analysis/README.md">study</a>.</noscript>
<div class="hero">
<h1>Did the delay disappear or move?</h1>
<div class="row" id="controls">
<div class="keys" id="topics">
<button id="story0">01 · #111 &amp; #136</button>
<button id="story1">02 · #93 &amp; #171</button>
<button id="story2">03 · #157</button>
</div>
<label>Compare Main40 with<select id="headlineRef"></select></label>
</div>
<div class="tag" id="storyLabel"></div>
<p class="intro" id="intro"></p>
<div id="cards"></div>
</div>
<div class="pair" id="choices">
<article>
<h2 id="focus"></h2>
<div class="legend">
<span><i class="blocked"></i>No free robot</span><span><i class="out"></i>Outside pool</span><span><i class="pool"></i>In pool</span><span><i class="instant"></i>Immediate pick only</span><span><i class="sent"></i>Dispatched</span>
</div>
<div id="lanes"></div>
<div id="axis"></div>
<input id="clock" type="range" min="0" step="2" value="0" aria-label="Dispatch tick">
<div class="row"><div class="keys compact"><button id="play">▶ Play</button><button id="prev">‹ Back</button><button id="next">Next ›</button></div><b id="moment"></b></div>
<div id="jump" class="keys compact"></div>
<small id="axisNote"></small>
</article>
<article>
<div class="tag" id="stamp"></div><h2 id="event"></h2>
<div id="live"></div>
<p class="explain" id="context"></p>
</article>
</div>
<section id="detail">

<div class="row"><h2>Inside the matching decision</h2><b class="accent" id="instantTime"></b></div>
<div class="scroll"><table id="snapshot" aria-label="Candidate data for the current tick"></table></div>
<p class="tagline">At most four greedy pairs seed the pool. The dispatcher adds other candidates by rank. An immediate pick uses current robot slots only. The final assignment can differ after accounting for future slots.</p>
<p class="tagline gap"><b>Cost gap</b> measures the extra modeled cost of forcing the selected order into the current assignment. A zero can mean a tie. Costs are model units. Compare within a policy and tick.</p>
<div class="note trigger" id="trigger"></div>
<details><summary>Inspect every tick and the decision rules</summary>
<p>An opportunity needs an even tick, a pending order and a free robot. The pool holds up to 16 orders. Its position column records admission order. A fill rank is reported for nonseed candidates. The actual command gives the dispatched robot ID.</p>
<p>Nearest pickup time uses the closest available robot. The joint assignment may send a different robot to serve other orders in the same batch. Models follow independent trajectories and may have different robots available at the same clock time.</p>
<p>For an in-pool order, the offline audit places it in each available current slot, solves the remaining assignment again and keeps the lowest total cost. This calculation holds the policy’s candidate set and cost matrix fixed. It cannot determine the downstream result of forcing a dispatch.</p>
<p>Each replay uses the same releases and plant. Past actions can change which robots are available. Equal clock times need not mean equal states. These logs reconstruct each controller’s own decisions from native simulation states.</p>
<label>Full log for<select id="logPolicy"></select></label>
<div class="scroll"><table id="events" aria-label="Candidate decisions by tick"></table></div>
<div class="keys sources"><a href="matlab/probe40.m">Diagnostic code</a><a href="matlab/proposal40.m">Assignment code</a></div>
</details>
</section>
<section id="cases">
<div class="tag">192 orders · Select a cell to inspect the stages</div>
<h2>Who left earlier, and who waited longer?</h2>
<div class="keys" id="examples"><button id="case0">01 · #111 &amp; #136</button><button id="case1">02 · #93 &amp; #171</button><button id="case2">03 · #157</button></div>
<div class="row gap"><b id="caseLabel"></b><label>Compare Main40 with<select id="baseline"></select></label></div>
<div class="grid">
<div>
<div class="row" id="stats"></div>
<div id="cells" role="group" aria-label="Order exit changes in ID order. Use arrow keys to move."></div>
<small id="hint"></small><div class="keys" id="picks"></div>
</div>
<div id="breakdown">
<div class="row"><label>Order<select id="inspect"></select></label><b id="delta"></b></div>
<div class="legend"><span><i class="pre"></i>Before dispatch</span><span><i class="move"></i>To packing</span><span><i class="wait"></i>Packing wait</span><span><i class="after"></i>Service to exit</span></div>
<div id="bars"></div>
<small>Each bar starts at release. The blue segment includes pickup, inspection and travel. Labels show absolute times from shift start.</small>
<p id="effect" class="explain"></p>
</div>
</div>
<div class="scroll"><table id="ledger" aria-label="Order journey in seconds"></table></div>
<small>Time in seconds. Waiting times are elapsed durations. Other columns show time from shift start.</small>
<div class="metrics gap" id="totals"></div>
<p id="limits" class="note gap"></p>
<details><summary>Compare exit times across all nine policies</summary>
<div class="scroll"><table id="ablations" aria-label="Exit times across nine policies"></table></div>
<p>These exits come from the <a href="case_orders40.csv">compiled order ledger</a>. The traces below cover a subset of policies. The other policies supply exit times only.</p></details>
<details><summary>Check the source records and reopened models</summary><div id="proof" class="sources"></div></details>
</section>
<section id="transfers">
<div class="tag">36,437 evaluation scenarios · Common reference · Carry36</div>
<div class="row"><h2>Which orders crossed the delay limits?</h2>
<label>Previous policy<select id="prior"></select></label></div>
<p class="gap">Compare each order’s exit with its own Carry36 exit. A delay exactly on the limit stays below the cutoff for this count. This comparison tracks the same order IDs in the same scenarios.</p>
<div class="scroll"><table id="crossings" aria-label="Changes in the sets of orders exceeding each delay cutoff"></table></div>
<p id="movement" class="note gap"></p>
<small>Resolved orders can still be slower than Carry36. A scenario with both changes contains at least one resolution and one new crossing. It cannot establish that one order caused another to wait. <a href="transfer/README.md">Read the transfer analysis</a> or <a href="transfer/crossings40.csv.gz">inspect the order IDs</a>.</small>
</section>
<section id="cpu">
<div class="tag">Timed dispatch cycles</div>
<h2>What does a decision cost?</h2>
<p class="gap">The primary run uses each version’s implementation. The shared run offers every policy except NoFast40 the same optimized scans and vectorized matching routine. Compare policies within each run. Both include the plant update on ticks that issued assignments.</p>
<div id="cpuCompare"></div>
<p class="note gap" id="pairedCost"></p>
<details><summary>All measured policies and percentiles</summary>
<h3>Primary run</h3>
<div class="scroll"><table id="costTable" aria-label="Primary dispatch durations in microseconds"></table></div>
<h3>Shared routines</h3>
<div class="scroll"><table id="sharedTable" aria-label="Shared dispatch durations in microseconds"></table></div>
<p>Measurements include the plant update on ticks that issue assignments. Policies can issue different numbers of batches. The observed maximum depends on this host and workload. It cannot certify a real-time deadline.</p>
<div class="keys"><a href="latency/README.md">Primary timing method</a><a href="latency/shared.md">Shared routines</a></div></details>
</section>
<section id="study">
<div class="row"><div><span class="tag" id="runCount"></span><h2>How often did the change help?</h2></div>
<label>Compare Main40 with<select id="ref"></select></label></div>
<p class="gap">Each trading date carries equal weight. Change means Main40 minus the reference. Dispatch times measure how long ordinary orders waited before assignment. Higher throughput and lower energy, latency and review work are favorable.</p>
<div class="tables" id="tables"></div>
<div id="dominance"></div>
<div class="note" id="penalties"></div>
<details><summary>Every policy, the evaluation split and limitations</summary>
<div id="allMetrics"></div>
<p>Each episode serves 192 orders. Pre-dispatch and end-to-end percentiles refer to ordinary orders and are calculated within each episode. End-to-end latency runs from release to conveyor exit. Energy includes the robot’s return.</p>
<p>We exclude all nine inspected windows plus date IDs 1–120 on layouts 1–5. The burst variant moves releases from ticks 8–51 to tick 52. Unchanged copies do not count twice.</p>
<p>Sales lines from a single retailer were transformed into simulated orders. Layouts, travel, priority, equipment faults and energy are modeled. The examples above were inspected during development. The evaluation reuses historical inputs from earlier versions. It cannot establish a guaranteed delay bound, physical safety or transfer to another retailer.</p>
<p>Strict dominance here means improving at least one of throughput, energy, urgent mean, ordinary P95, P99 and maximum without worsening any of the other five. A mixed result includes both gains and losses.</p>
</details>
<div class="keys sources"><a href="analysis/README.md">Methods and limits</a><a href="transfer/README.md">Delay transfers</a><a href="analysis/overview40.svg">Overview</a><a href="analysis/metrics40.csv">Policy means</a><a href="analysis/paired40.csv">Paired effects</a><a href="analysis/orders40.csv">Order delays</a><a href="analysis/stability40.csv">Monthly sensitivity</a><a href="analysis/time40.csv">Runtime</a><a href="case_orders40.csv">Inspected windows</a></div>
</section>
<footer><span>AisleLab · Warehouse Robotics Simulation</span><a href="../NOTICES.md">Data and attribution</a></footer>
</main>
<script>
"use strict";
const db=__DATA__;
const $=id=>document.getElementById(id);
const comma=n=>n.toLocaleString("en-US");
const sign=(n,p=0,up=false)=>`<span class="${n===0?"":(n>0)===up?"positive":"negative"}">${n===0?"":n>0?"+":"−"}${Math.abs(n).toFixed(p)}</span>`;
const options=items=>items.map(x=>`<option>${x}</option>`).join("");
const delta=v=>v===0?"at the same time":`${Math.abs(v)} s ${v>0?"later":"earlier"}`;
const headers=names=>`<thead><tr>${names.map(name=>`<th>${name}</th>`).join("")}</tr></thead>`;
const cells=values=>values.map(x=>`<td>${x}</td>`).join("");
function button(text,fn){
  const el=document.createElement("button"); el.textContent=text;el.onclick=fn;return el;
}
const yes=v=>v?"Yes":"No", number=n=>n||"–";
const references=["Main39","Main38","Fixed39","Carry36"];
let index=0,story=db.stories[0],tracked=111,selected=111,base="Main39",clock=126;
let playback=null,first=0,last=0,nTicks=0,measured=[],diffs=[];
const latest=()=>story.runs.at(-1);
const focus=r=>r.jobs[tracked-1];
const series=r=>r.probes[tracked]?.rows;
const probe=(r,t)=>series(r)?.[t-focus(r).release];
const state=r=>!r?"blank":r.selected?"sent":r.immediate?"instant":r.inPool?"pool":r.opportunity?"out":"blocked";
const describe=r=>!r?"Already sent":r.selected?"Sent with R"+r.robot:!r.opportunity?r.tick%2?"Between decisions":"No free robot":r.immediate?"Immediate pick only":r.inPool?"In pool":"Outside pool";
const label=()=>`${story.seed} · Layout ${story.layout} · ${story.pulse?"Burst":"Natural"} · 128 robots`;
const diff=(id,reference=base)=>story.exits.Main40[id-1]-story.exits[reference][id-1];
const tickLabel=t=>`${2*t} s`;
const secs=(n,p=0)=>`${sign(n,p)} s`;
const stage=(r,t)=>{
  const j=focus(r);
  return t>=j.delivered?"Shipped":t>=j.startBelt?"On belt":t>=j.startPack?"Packing":t>=j.arrivePack?"At packing":t>=j.startQC?"After QC start":t>=j.arriveQC?"At QC":t>=j.arrivePick?"At pickup or in transit":"To pickup";
};
function stop(){
  clearInterval(playback);playback=null;$("play").textContent="▶ Play";
}
function jump(t){
  stop();setClock(t);
}
function intro(){
  $("storyLabel").textContent=label()+` · ${base} → Main40 · Development example`;
  const j=focus(latest());
  $("intro").innerHTML=[
    "Two ordinary orders shared pickup (3, 7) and a release time of 0 s. Main39 sent both robots at 256 s. Neither order waited at inspection or packing.",
    "In V39, one order gained 302 s and another lost 308 s against Main38. They shared the same pickup and release time. Check what changed for both.",
    "With burst arrivals, Main39 shipped #157 a full 274 s later than Carry36. This example has a detailed trace for Main40 and exit records for all nine policies."
  ][index];
  const cards=story.orders.map(id=>{
    const old=story.exits[base][id-1],now=story.exits.Main40[id-1],job=latest().jobs[id-1];
    const el=button("",()=>track(id,true));el.setAttribute("aria-pressed",String(id===tracked));
    el.innerHTML=`<div class="row"><span class="name">#${id} · ${job.kg} kg</span><strong>${secs(now-old)}</strong></div>
      <small>Exit ${old} → ${now} s · Sent at ${job.dispatch*2} s in Main40</small>`;
    return el;
  });
  const total=document.createElement("div");total.className="total";
  if(story.orders.length===2){
    const sum=name=>story.orders.reduce((s,id)=>s+story.exits[name][id-1]-latest().jobs[id-1].release*2,0);
    const a=sum(base),b=sum("Main40");
    total.innerHTML=`<div class="row"><span class="name">Combined latency</span><strong>${secs(b-a)}</strong></div><small>${a} → ${b} s · Both orders, release to exit</small>`;
  }else{
    const ref=Math.max(...story.exits[base]),now=Math.max(...story.exits.Main40);
    const shift=document.createElement("div");shift.className="total";
    shift.innerHTML=`<div class="row"><span class="name">Last exit</span><strong>${secs(now-ref)}</strong></div><small>${ref} → ${now} s · All 192 orders</small>`;
    cards.push(shift);
    total.innerHTML=`<div class="row"><span class="name">#${tracked} in Main40</span><strong>${2*(j.dispatch-j.release)} s</strong></div>
      <small>Before dispatch · Released at ${2*j.release} s</small>`;
  }
  $("cards").replaceChildren(...cards,total);
}
function decision(t){
  const main=latest(),job=focus(main),now=probe(main,t);
  if(index===0&&t===126)return ["A nearby robot was available",
    "Main39 included both orders in the pool. The nearest available robot was 11 ticks from pickup. The joint match assigned neither order on this tick."];
  if(index===0&&t===128)return ["The nearby option vanished",
    "Main39’s nearest available robot was now 30 ticks away. Its actual assignments needed 53 ticks to reach #111 and 56 for #136. A single robot cannot serve both jobs at once."];
  if(index===0&&t===120)return ["Two candidates, three free robots",
    "The nearest free robot was ten ticks from pickup. Main39 considered both orders but committed the current robots to different work."];
  if(index===0&&t===12)return ["Both candidates, one dispatch",
    "Main40 put #111 in slot 2 and #136 in slot 7. Only #111 received a robot. Main38 and Fixed39 also sent #111. Main39 left both orders outside its pool."];
  if(index===2&&t===84)return ["Five orders shared one pickup",
    "The group adjustment became active for #157. The order entered the pool but did not get a robot on this tick."];
  if(index===2&&now?.selected)return ["The final match adds #157",
    "The immediate match left this order out. Matching current and future slots together sent it with robot 18. The group adjustment was active, yet removing it improved this order’s exit time."];
  if(index===1&&t===14&&tracked===93)return ["An equal-cost alternative",
    "Main38 skipped #93. Requiring immediate dispatch would have given the same total modeled cost. Equal cost does not guarantee equal exit times."];
  if(now?.selected)return [`Main40 sends #${tracked}`,
    `Robot ${job.robot} takes ${job.arrivePick-job.dispatch} ticks to reach pickup. The nearest available robot needed ${now.bestPickup}. Order #${tracked} leaves at ${2*job.delivered} s.`];
  if(!now)return ["After Main40 dispatches",
    `#${tracked} left the assignment pool at ${job.dispatch*2} s. The exit came at ${job.delivered*2} s. Later blank columns add no further dispatch opportunities.`];
  if(!now.opportunity)return ["No idle robot in Main40","This column does not count as a dispatch opportunity for Main40. The order remains pending."];
  if(!now.inPool)return ["The pool is the first filter",`#${tracked} is outside the Main40 pool. At this tick it cannot win a robot slot.`];
  return ["A candidate can still wait",`Main40 includes this order ${now.seeded?"as a greedy seed":"by fill rank"}. ${now.immediate?"The initial match changes before dispatch.":"Other orders take the current slots."}`];
}
function setClock(t){
  clock=t;$("clock").value=t;$("prev").disabled=t===first;$("next").disabled=t===last;
  $("moment").textContent=tickLabel(t);$("instantTime").textContent=`Tick ${t} · ${2*t} s`;
  $("stamp").textContent=`Tick ${t} · #${tracked} · ${2*(t-focus(latest()).release)} s since release`;
  const [title,note]=decision(t);$("event").textContent=title;$("context").textContent=note;
  document.querySelectorAll(".pointer").forEach(el=>el.style.left=`calc(${100*((t-first)/2+.5)/nTicks}% - 1px)`);
  $("live").innerHTML=story.runs.map(run=>{
    const r=probe(run,t),job=focus(run),issued=t>=job.dispatch;
    const summary=r?describe(r):issued?stage(run,t):"No candidate log";
    const note=r?.opportunity?`${r.free} free · Nearest pickup ${r.bestPickup} ticks · ${r.inPool?`Pool ${r.poolPosition}/${r.poolSize}`:"Outside pool"}`:
      r?`${r.pending} pending · ${r.free} free`:`Sent at ${job.dispatch*2} s · Exit ${job.delivered*2} s`;
    return `<div class="outcome"><div class="row"><b>${run.name}</b><b class="tagline ${r?.selected?"positive":r?.immediate?"gold":""}">${summary}</b></div><small>${note}</small></div>`;
  }).join("");
  $("snapshot").innerHTML=headers(["Policy","Pending","Free","Nearest (ticks)","Seed","Fill rank","Pool slot","Immediate pick","Cost gap","Sent now"])+
    "<tbody>"+measured.map(run=>{
      const r=probe(run,t);
      const data=!r?["–","–","–","–","–","–","–","–",`At ${focus(run).dispatch*2} s`]:
        !r.opportunity?[r.pending,r.free,"–","–","–","–","–","–","No robot"]:
        [r.pending,r.free,r.bestPickup,yes(r.seeded),number(r.fillRank),r.inPool?`${r.poolPosition} / ${r.poolSize}`:"Out",yes(r.immediate),r.gap===undefined?"–":comma(r.gap),r.selected?"R"+r.robot:"No"];
      return `<tr class="${r?.selected?"current":""}">${cells([run.name,...data])}</tr>`;
    }).join("")+"</tbody>";
  const current=probe(latest(),t),r=current?.opportunity?current:series(latest()).at(-1);
  const values=[["Same pickup",r.samePickup],["Orders still unassigned",r.remaining],["First in group",yes(r.firstInGroup)],
    ["Group adjustment",comma(r.groupBid)],["Slack adjustment",comma(r.slackBid)],["Pickup margin",r.pickupRoom+" ticks"]];
  const noSlack=story.exits.NoSlack40[tracked-1],currentExit=story.exits.Main40[tracked-1];
  const effects=index===2?
    "Order #157 received a group adjustment on 18 opportunities. It shipped at 368 s. Without the group adjustment, it shipped at 320 s, 48 s earlier.":
    `Neither highlighted order received a group adjustment. Removing that rule gave the same exit times. Without the slack adjustments, #${tracked} left ${delta(noSlack-currentExit)} (${noSlack} s).`;
  $("trigger").innerHTML=`<h3>Main40 · ${r.tick===t?"Selected opportunity":"Actual dispatch"} at ${r.tick*2} s</h3>
    <div class="metrics gap">${values.map(([name,value])=>`<div><small>${name}</small><b>${value}</b></div>`).join("")}</div>
    <p class="tagline">The group contains ordinary orders waiting at this pickup. The lowest ID comes first. Group bids activate with at most ${db.groupStart} unassigned orders, counting future releases. The pickup margin is 18 ticks minus the nearest pickup time, floored at zero. Positive adjustments favor dispatch without guaranteeing selection.</p>
    <p class="tagline gap">The slack adjustment compares travel and waiting credits against the V39 formula applied to this same state. The actual Main39 run can follow a different path.</p>
    <p class="explain"><b>Remove one component</b><br>${effects} Each variant replays the entire episode, so earlier decisions can also change.</p>`;
}
function drawTimeline(){
  measured=story.runs.filter(r=>series(r));
  first=2*Math.ceil(focus(latest()).release/2);
  last=Math.max(...measured.map(r=>focus(r).dispatch));nTicks=(last-first)/2+1;
  $("clock").min=first;$("clock").max=last;
  $("focus").textContent=`#${tracked} · From release to dispatch`;
  $("lanes").innerHTML=measured.map(run=>{
    const count=k=>series(run).reduce((s,t)=>s+t[k],0);
    const text=`${count("opportunity")} chances · ${count("inPool")} in pool · ${count("immediate")} immediate · Sent ${2*focus(run).dispatch} s`;
    const blocks=Array.from({length:nTicks},(_,i)=>{
      const t=first+i*2,r=probe(run,t),hint=`${run.name} · ${t*2} s · ${describe(r)}`;
      return `<button tabindex="-1" data-tick="${t}" title="${hint}" aria-label="${hint}" class="${state(r)}"></button>`;
    }).join("");
    return `<div class="lane"><div class="row"><b>${run.name}</b><small>${text}</small></div>
      <div class="track" style="grid-template-columns:repeat(${nTicks},minmax(0,1fr))">${blocks}<i class="pointer"></i></div></div>`;
  }).join("");
  $("lanes").querySelectorAll("button").forEach(el=>el.onclick=()=>jump(+el.dataset.tick));
  const ticks=new Set(Array.from({length:5},(_,i)=>first+2*Math.round(i*(nTicks-1)/4)));
  $("axis").innerHTML=Array.from(ticks,t=>`<span>${t*2} s</span>`).join("");
  $("axisNote").textContent="Each tick lasts two seconds. Each column marks a decision time four seconds apart. Blank cells follow dispatch. "+
    (measured.length<story.runs.length?"Only Main40 has a candidate log for this order.":"Select a column or move the slider.");
  const marks=index===0?[[12,"First of pair"],[120,"Near"],[126,"Still waiting"],[128,"Main39 sends"]]:
    index===1&&tracked===93?[[14,"Equal cost"],[16,"Main39 sends"]]:[[first,"First check"]];
  if(index===2)marks.push([84,"Group active"]);
  const at=focus(latest()).dispatch,old=marks.find(pair=>pair[0]===at);
  if(old)old[1]=index===1?"Both send":"Main40 sends";
  else marks.push([at,"Main40 sends"]);
  $("jump").replaceChildren(...marks.sort((a,b)=>a[0]-b[0]).map(([t,name])=>button(`${name} · ${2*t} s`,()=>jump(t))));
  $("logPolicy").innerHTML=options(measured.map(r=>r.name));$("logPolicy").value="Main40";log();
}
$("clock").oninput=e=>jump(+e.target.value);
$("prev").onclick=()=>jump(Math.max(first,clock-2));$("next").onclick=()=>jump(Math.min(last,clock+2));
$("play").onclick=()=>{
  if(playback!==null){stop();return}
  if(clock===last)setClock(first);
  $("play").textContent="Ⅱ Pause";
  playback=setInterval(()=>{setClock(Math.min(last,clock+2));if(clock===last)stop()},220);
};
function log(){
  const run=measured.find(r=>r.name===$("logPolicy").value);
  const table=headers(["Tick","Time (s)","Age (s)","Pending","Free","Nearest","Seed","Fill rank","Pool","Immediate","Chosen cost","Forced cost","Gap","Outcome"]);
  $("events").innerHTML=table+"<tbody>"+series(run).map(r=>{
    const tick=r.tick%2?r.tick:`<button class="shortcut" data-tick="${r.tick}">${r.tick}</button>`;
    return `<tr class="${r.selected?"current":""}">${cells([tick,r.tick*2,r.age*2,r.pending,r.free,
      r.opportunity?r.bestPickup:"–",r.opportunity?yes(r.seeded):"–",number(r.fillRank),number(r.poolPosition),r.opportunity?yes(r.immediate):"–",
      ...[r.decidedCost,r.forcedCost,r.gap].map(v=>v===undefined?"–":comma(v)),describe(r)])}</tr>`;
  }).join("")+"</tbody>";
  $("events").querySelectorAll("button").forEach(el=>el.onclick=()=>{jump(+el.dataset.tick);$("choices").scrollIntoView()});
}
$("logPolicy").onchange=log;
const caption=i=>`#${i+1} · ${latest().jobs[i].urgent?"Urgent":"Ordinary"} · ${delta(diffs[i])}`;
function hint(){
  $("hint").textContent="Order IDs increase left to right. Circles mark urgent orders. Choose a cell or use the arrow keys.";
}
function inspect(id){
  selected=id;$("inspect").value=id;
  const idx=id-1,js=story.runs.map(r=>r.jobs[idx]),ref=story.runs.find(r=>r.name===base)?.jobs[idx],now=js.at(-1),name=base;
  const scale=Math.max(...js.map(j=>j.delivered-j.release));
  $("delta").innerHTML=`${now.urgent?"Urgent":"Ordinary"} · Exit ${sign(diffs[idx])} s`;
  $("bars").innerHTML=js.map((j,i)=>{
    const span=(kind,duration)=>`<span class="${kind}" style="width:${100*duration/scale}%" title="${2*duration} seconds"></span>`;
    const parts=span("pre",j.dispatch-j.release)+span("move",j.arrivePack-j.dispatch)+
      span("wait",j.waitPack)+span("after",j.delivered-j.startPack);
    return `<div class="row"><b>${story.runs[i].name}</b><small>Sent ${2*j.dispatch} s · Exit ${2*j.delivered} s</small></div>
      <div class="bar">${parts}</div>`;
  }).join("");
  const sent=ref?2*(now.dispatch-ref.dispatch):0,later=diffs[idx]-sent;
  $("effect").innerHTML=!ref?`<b>Exit comparison only</b><br>${name} shipped #${id} at ${story.exits[name][idx]} s. Its dispatch time is unavailable here. Main40 sent R${now.robot} at ${2*now.dispatch} s.`:`<b>Order #${id} against ${name}</b><br>Time before dispatch ${sign(sent)} s · Time after dispatch ${sign(later)} s.<br>
    Main40 assigned robot ${now.robot} and shipped the order ${delta(diffs[idx])}.`;
  $("ledger").innerHTML=headers(["Policy","Robot","Release","Dispatch","Pickup","QC wait","Pack","At pack","Pack wait","Start","Belt","Exit"])+
    "<tbody>"+js.map((j,i)=>`<tr class="${i===js.length-1?"current":""}">${cells([story.runs[i].name,"R"+j.robot,2*j.release,2*j.dispatch,2*j.arrivePick,
      2*j.waitQC,"P"+j.pack,2*j.arrivePack,2*j.waitPack,2*j.startPack,2*j.startBelt,2*j.delivered])}</tr>`).join("")+"</tbody>";
  const all=story.exits;
  $("ablations").innerHTML=headers(["Order #"+id,...Object.keys(all)])+"<tbody><tr>"+
    cells(["Exit (s)",...Object.values(all).map(values=>values[idx])])+"</tr><tr>"+
    cells(["vs "+name+" (s)",...Object.values(all).map(values=>sign(values[idx]-all[base][idx]))])+"</tr></tbody>";
  Array.from($("cells").children).forEach((el,i)=>{el.setAttribute("aria-current",String(i===idx));el.tabIndex=i===idx?0:-1});
  hint();
}
function compare(){
  const goal=latest(),exits=story.exits;
  diffs=exits.Main40.map((v,i)=>v-exits[base][i]);
  const lo=Math.min(...diffs),hi=Math.max(...diffs),peak=Math.max(1,-lo,hi);
  const earlier=diffs.filter(x=>x<0).length,later=diffs.filter(x=>x>0).length;
  $("stats").innerHTML=`<b class="positive">${earlier} earlier</b><span>${192-earlier-later} tied</span><b class="negative">${later} later</b>`;
  const map=$("cells");map.replaceChildren();
  diffs.forEach((v,i)=>{
    const el=button("",()=>inspect(i+1));
    el.title=caption(i);el.setAttribute("aria-label",caption(i));
    el.className=goal.jobs[i].urgent?"rush":"";
    el.style.backgroundColor=v===0?"#456071":`rgba(${v<0?"102,237,199":"255,159,134"},${.43+.57*Math.sqrt(Math.abs(v)/peak)})`;
    el.onmouseenter=el.onfocus=()=>$("hint").textContent=caption(i);
    el.onmouseleave=el.onblur=hint;
    el.onkeydown=e=>{
      const size=getComputedStyle(map).gridTemplateColumns.split(" ").length;
      const step={ArrowLeft:-1,ArrowRight:1,ArrowUp:-size,ArrowDown:size}[e.key];
      if(!step)return;
      e.preventDefault();const next=Math.min(191,Math.max(0,i+step));inspect(next+1);map.children[next].focus();
    };
    map.append(el);
  });
  const marks=new Set(story.orders);
  if(lo<0)marks.add(diffs.indexOf(lo)+1);
  if(hi>0)marks.add(diffs.indexOf(hi)+1);
  $("picks").replaceChildren(...[...marks].map(id=>button(`#${id} · ${delta(diffs[id-1])}`,()=>inspect(id))));

  const previous=exits.Main39.map((v,i)=>v-exits.Carry36[i]>240);
  const current=exits.Main40.map((v,i)=>v-exits.Carry36[i]>240);
  const resolved=previous.filter((v,i)=>v&&!current[i]).length;
  const emerged=current.filter((v,i)=>v&&!previous[i]).length;
  const remained=current.filter((v,i)=>v&&previous[i]).length;
  const net=diffs.reduce((sum,v)=>sum+v,0),featured=story.orders.reduce((sum,id)=>sum+diffs[id-1],0);
  $("totals").innerHTML=`<div><small>Highlighted ${story.orders.length===1?"order":"pair"} · Δ latency</small><b>${secs(featured)}</b></div>
    <div><small>Other ${192-story.orders.length} orders · Total Δ</small><b>${secs(net-featured)}</b></div>
    <div><small>All orders · Total Δ against ${base}</small><b>${secs(net)}</b></div>`;
  $("limits").innerHTML=`<b>Last exit</b> · ${base} ${Math.max(...exits[base])} s → Main40 ${Math.max(...exits.Main40)} s.
    ${hi>0?`Order #${diffs.indexOf(hi)+1} took ${hi} s longer in Main40.`:"No order left later here."}
    <br><b>Fixed check against Carry36</b> · Comparing Main39 with Main40, ${resolved} orders stopped exceeding 240 s of extra delay, ${emerged} newly exceeded it and ${remained} remained above it. Changes in the same episode do not prove a direct transfer. <a href="transfer/README.md">All evaluation cases</a>`;
  inspect(selected);
}
function sources(){
  const status=db.nativeOnly?"This preview skips host validation.":"All displayed stage times agree with the reopened Simulink exports.";
  const notes=[
    "Four V40 host runs compare the same release schedule.",
    "The first three records reuse V39 runs. Their candidate logs follow #93 only. Carry36 has no forced-cost audit.",
    "Only Main40 has a full trace here. Other policies use the compiled exit ledger."
  ];
  $("proof").innerHTML=`<p>GNU Octave ran the MATLAB simulation code to produce the V40 traces. ${status} ${notes[index]} The intermediate candidate and cost logs are native diagnostics.</p>`+
    story.runs.map(r=>`<p><b>${r.name} · V${r.version}</b> · ${r.samples} samples · ${r.steps} simulated review steps<br>
      <a href="${r.trace}">Native trace</a>
      ${Object.entries(r.probes).map(([id,p])=>`<a href="${p.source}">#${id} choices</a>${p.gapSource?`<a href="${p.gapSource}">#${id} costs</a>`:""}`).join("")}
      ${r.host?`<a href="${r.host}.json">Host report</a><a href="${r.host}_orders.csv">Order times</a><a href="${r.host}.slx">Simulink model</a>`:""}</p>`).join("");
}
function track(id,preserve){
  tracked=selected=id;intro();drawTimeline();
  const start=[126,14,focus(latest()).dispatch][index];
  jump(Math.max(first,Math.min(last,preserve?clock:start)));
  inspect(id);
}
function choose(i){
  stop();index=i;story=db.stories[i];tracked=selected=story.orders[0];
  for(let a=0;a<3;a++)for(const prefix of ["story","case"])$(prefix+a).setAttribute("aria-pressed",String(i===a));
  $("caseLabel").textContent=label();sources();compare();track(tracked,false);
}
for(let i=0;i<3;i++){
  $("story"+i).onclick=()=>choose(i);
  $("case"+i).onclick=()=>choose(i);
}
$("inspect").innerHTML=options(Array.from({length:192},(_,i)=>i+1));
$("inspect").onchange=e=>inspect(+e.target.value);
for(const key of ["headlineRef","baseline","ref"]){
  $(key).innerHTML=options(references);$(key).value=base;
  $(key).onchange=()=>{
    base=$(key).value;
    for(const k of ["headlineRef","baseline","ref"])$(k).value=base;
    intro();compare();benchmark();
  };
}

function transferSummary(){
  const ref=$("prior").value;
  const values=db.crossing[ref];
  $("crossings").innerHTML=headers(["Extra delay",ref,"Resolved","Still above","New","Main40","Net change","Scenarios with both"])+
    "<tbody>"+values.map(([removed,stayed,added,both],i)=>`<tr>${cells([i?"> 2 min":"> 4 min",comma(removed+stayed),
      comma(removed),comma(stayed),comma(added),comma(added+stayed),sign(added-removed),comma(both)])}</tr>`).join("")+"</tbody>";
  const changes=values.map(([removed,stayed,added])=>added-removed);
  const phrase=d=>d===0?"the same number of crossings":`${comma(Math.abs(d))} ${d<0?"fewer":"more"} crossings`;
  $("movement").innerHTML=`Against the same Carry36 clock, Main40 has <b>${phrase(changes[0])}</b> above four minutes and <b>${phrase(changes[1])}</b> above two minutes than ${ref}. The four-minute group is a subset of the two-minute group. Direct delays between Main40 and ${ref} answer a separate question.`;
}
$("prior").innerHTML=options(Object.keys(db.crossing));$("prior").value="Main39";
$("prior").onchange=transferSummary;transferSummary();
function costSummary(ref){
  const runs=[["Primary run",db.costs,"costTable"],["Shared routines",db.shared,"sharedTable"]];
  $("cpuCompare").innerHTML=runs.map(([title,data,target])=>{
    const a=data[ref],b=data.Main40;
    $(target).innerHTML=headers(["Policy","Median (µs)","P95 (µs)","P99 (µs)","Maximum (µs)","Timed calls"])+
      "<tbody>"+Object.entries(data).map(([name,c])=>`<tr class="${name==="Main40"?"current":""}">${cells([name,...c.slice(0,4).map(v=>v.toFixed(2)),comma(c[4])])}</tr>`).join("")+"</tbody>";
    return `<h3 class="gap">${title} · ${ref} → Main40</h3>
      <div class="metrics">${["Median","P95","P99"].map((name,k)=>`<div><small>${name} · ${sign(100*(b[k]/a[k]-1),2)}%</small><b>${a[k].toFixed(2)} → ${b[k].toFixed(2)} µs</b></div>`).join("")}</div>`;
  }).join("");
  const c=db.direct,d=db.paired,flip=(db.costs.Main40[1]-db.costs[ref][1])*(db.shared.Main40[1]-db.shared[ref][1])<0;
  $("pairedCost").innerHTML=`<b>${flip?"The P95 advantage changes sides.":"Positive changes mean longer computation."}</b>
    Main40 and NoFast40 issued the same batches at the same ticks. Using each tick’s median of four calls, Main40 beat NoFast40 on ${comma(c.faster)} of ${comma(c.ticks)} ticks in the primary run and ${comma(d.faster)} of ${comma(d.ticks)} in the shared run. Median paired differences were ${sign(c.delta,2)} and ${sign(d.delta,2)} µs respectively.`;
}
const patterns=["Natural arrivals","Changed bursts"];
const labels=["Exits / 100 ticks","Wh / order","Urgent mean (s)","Dispatch P95 (s)","Dispatch P99 (s)","Dispatch max (s)","Ordinary P95 (s)","Ordinary P99 (s)","Ordinary max (s)","Review steps"];
const fixed=[3,4,3,3,3,3,3,3,3,2];
function benchmark(){
  const ref=$("ref").value;
  const sum=key=>db.results.reduce((s,r)=>s+r.changes[ref][key],0);
  costSummary(ref);
  const n=db.results.reduce((s,r)=>s+r.runs,0);
  $("runCount").textContent=`${comma(n)} evaluation scenarios · 128 robots`;
  $("tables").innerHTML=db.results.map((r,i)=>{
    const a=r.means[ref],b=r.means.Main40,c=r.changes[ref];
    const lost=c.lost.length?`Throughput fell on ${c.lost.length===1?"layout":"layouts"} ${c.lost.join(", ")}.`:"No layout lost throughput on average.";
    return `<div><div class="row"><h3>${patterns[i]}</h3><small>${comma(r.runs)} cases · ${r.days} dates</small></div>
      <div class="scroll"><table aria-label="${patterns[i]}">${headers(["Measure",ref,"Main40","Change"])}
      <tbody>${labels.map((label,k)=>`<tr>${cells([label,a[k].toFixed(fixed[k]),b[k].toFixed(fixed[k]),sign(b[k]-a[k],fixed[k],k===0)])}</tr>`).join("")}</tbody>
      </table></div>
      <small>Throughput ${sign(100*(b[0]/a[0]-1),3,true)}% · Energy ${sign(100*(b[1]/a[1]-1),3)}%</small>
      <small>95% interval for throughput change across resampled months · ${c.lo.toFixed(3)}% to ${c.hi.toFixed(3)}%. ${c.lo<=0&&c.hi>=0?"This includes zero. ":""}${lost}</small>
      <small>Largest delay of one order against ${ref} · <b>${c.worst_s} s</b></small></div>`;
  }).join("");
  const [runs,main,other]=db.timing[ref];
  const over=name=>comma(db.results.reduce((n,r)=>n+r.over[name],0));
  const outcomes=[["better","Main40 wins","sent"],["mixed","Mixed","mixed"],["tied","All tied","neutral"],["worse",ref+" wins","wait"]];
  $("dominance").innerHTML=`<h3>Which policy gained without losing on another measure?</h3>
    <div class="bar">${outcomes.map(([key,name,kind])=>`<span class="${kind}" style="width:${100*sum(key)/n}%" title="${name} · ${comma(sum(key))}"></span>`).join("")}</div>
    <div class="legend">${outcomes.map(([key,name,kind])=>`<span><i class="${kind}"></i>${name} · ${comma(sum(key))} (${(100*sum(key)/n).toFixed(1)}%)</span>`).join("")}</div>`;
  $("penalties").innerHTML=`<p>Against ${ref}, Main40 improved throughput, energy and urgent mean together in <b>${comma(sum("win"))}</b> scenarios. At least one of six end-to-end or efficiency measures worsened in <b>${comma(sum("anyLoss"))}</b>. These groups can overlap.</p>
    <p>Ordinary order instances waiting over 180 s for assignment · <b>${over("Main40")}</b> with Main40 and <b>${over(ref)}</b> with ${ref}.</p>
    <p><b>${comma(sum("late"))}</b> order instances shipped later, including <b>${comma(sum("late_urgent"))}</b> urgent instances. Delays exceeded 240 s for <b>${comma(sum("orders_gt_240s"))}</b> instances. These counts pool repeated orders across scenarios. They do not measure unique customers.</p>
    <p>Across ${runs} timed evaluation episodes, the compiled simulator averaged <b>${main.toFixed(1)} µs</b> with Main40 and <b>${other.toFixed(1)} µs</b> with ${ref}. This includes the plant and controller over an entire episode.</p>`;
}
$("allMetrics").innerHTML=db.results.map((r,i)=>`<h3>${patterns[i]}</h3><div class="scroll"><table>
  ${headers(["Policy",...labels])}<tbody>${Object.entries(r.means).map(([name,values])=>
    `<tr class="${name==="Main40"?"current":""}">${cells([name,...values.map((v,k)=>v.toFixed(fixed[k]))])}</tr>`).join("")}</tbody></table></div>`).join("");

choose(0);benchmark();
</script>
</body>
</html>
"""


def render(native_only=False):
    data = json.dumps(collect(native_only), ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    status = '<div class="tag">PREVIEW · Native traces only · Simulink checks omitted</div>'
    page = TEMPLATE.replace("__STATUS__", status if native_only else "")
    return page.replace("__DATA__", data.replace("<", r"\u003c")).encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate the offline HTML page")
    parser.add_argument("--native-only", action="store_true", help="check a marked preview without Simulink")
    args = parser.parse_args()
    content = render(args.native_only)
    if args.write:
        PAGE.write_bytes(content)
    if not PAGE.is_file() or PAGE.read_bytes() != content:
        raise SystemExit("Replay40.html differs from the evidence. Rebuild with --write.")
    print("PREVIEW ONLY." if args.native_only else "HOST PASS.",
          "Nine histories, candidate probes, exit ledgers, CPU timings and evaluation tables match Replay40.html.")
