"""Build or check the offline V39 demonstration. Python 3.10+ standard library."""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "Replay39.html"
EXAMPLES = ((974189, 0, 93, ("Carry36", "Main38", "Fixed38", "Main39")),
            (974517, 1, 13, ("Carry36", "Main37", "Main38", "Main39")))
REFERENCES = ("Carry36", "Main37", "Main38", "Fixed38")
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
    check(report["seed"] == seed and report["layout"] == 5 and report["pulse"] == trace["pulse"]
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
        # Eight initially low-charge robots remain docked throughout these probes.
        check(history[t]["tick"] == t and history[t]["active"] + r["free"] == 120, label)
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
        if ready and not r["seeded"]:
            check(0 < r["fillRank"] <= pending - issued, label)
            check(r["poolPosition"] == (issued + r["fillRank"]
                  if issued + r["fillRank"] <= r["poolSize"] else 0), label)
    return probes


def scenario(seed, pulse, order, methods, native_only):
    outputs = []
    for model in methods:
        version = 38 if pulse and model != "Main39" else 39
        folder = "../v38/" if version == 38 else ""
        stem = f"{folder}host/Aisle{version}_{model}_L5_N128_S{seed}_P{pulse}"
        path = f"{folder}matlab/traces/{seed}_{model}_P{pulse}"
        trace = read(path + ".json")
        check([trace[k] for k in ("seed", "layout", "pulse", "fleet", "method", "tickSeconds")]
              == [seed, 5, pulse, 128, model, 2] and trace["outages"], path)
        jobs = ledger(trace, path, stem, native_only)
        diagnostic = path + f"_order{order}.csv" if version == 39 else None
        logs = diagnostics(diagnostic, trace["ticks"], jobs, order) if diagnostic else []
        gaps = path + f"_gap{order}.csv" if diagnostic and model != "Carry36" else None
        if gaps:
            for r, raw in zip((r for r in logs if r["inPool"]), rows(gaps), strict=True):
                item = {k: int(v) for k, v in raw.items()}
                check(item["tick"] == r["tick"] and item["order"] == order and
                      item["forcedCost"] - item["decidedCost"] == item["gap"] >= 0 and
                      (not r["selected"] or item["gap"] == 0), gaps)
                r.update(item)
        stats = trace["stats"]
        outputs.append(dict(model=model, jobs=jobs, data=logs, version=version, trace=path + ".json",
                            source=diagnostic, gapSource=gaps, host=None if native_only else stem, steps=stats["steps"],
                            finish=stats["finish"], samples=len(trace["ticks"])))
    for each in zip(*(run["jobs"] for run in outputs), strict=True):
        check(len({(j["release"], j["urgent"]) for j in each}) == 1, str(seed))
    return outputs


def study():
    def table(name):
        return [r for r in rows("analysis/" + name + "39.csv") if r["scope"] == "test"]

    metrics, pairs, orders, stability = map(table, ("metrics", "paired", "orders", "stability"))
    layout = [r for r in rows("analysis/paired39.csv") if r["scope"].startswith("test_L")]
    results = []
    for p, count in enumerate((20179, 16304)):
        def get(data, model, ref=None):
            r, = [r for r in data if int(r["pulse"]) == p and r["model"] == model
                  and r.get("reference") == ref]
            check(int(r["runs"]) == count, model)
            return r

        names = [r["model"] for r in metrics if int(r["pulse"]) == p]
        means = {name: [float(get(metrics, name)[k]) for k in MEASURES] for name in names}
        checks = {}
        for ref in REFERENCES:
            pair, delays = get(pairs, "Main39", ref), get(orders, "Main39", ref)
            check(all(math.isclose(x-y, float(pair["delta_"+name]), abs_tol=1e-7)
                      for name, x, y in zip(MEASURES, means["Main39"], means[ref])), ref)
            check(int(delays["orders"]) == count*192, ref)
            checks[ref] = {k: int(delays[k]) for k in ("late", "late_urgent", "worst_s", "orders_gt_240s")}
            interval, = [r for r in stability if r["measure"] == "throughput_gain_pct"
                         and int(r["pulse"]) == p and r["model"] == "Main39" and r["reference"] == ref]
            scores = {int(r["scope"][6:]): float(r["delta_rate"]) for r in layout
                      if r["reference"] == ref and r["model"] == "Main39" and int(r["pulse"]) == p}
            check(sorted(scores) == list(range(1, 9)), ref)
            checks[ref].update(lo=float(interval["low_025"]), hi=float(interval["high_975"]),
                               lost=sorted(i for i, d in scores.items() if d < 0),
                               anyLoss=int(pair["any_loss"]), win=int(pair["win_three"]))
        over = {name: int(get(metrics, name)["total_pre180"]) for name in names}
        results.append(dict(runs=count, days=int(get(metrics, "Main39")["days"]),
                            means=means, changes=checks, over=over))
    return results


def collect(native_only=False):
    stories = [scenario(*case, native_only) for case in EXAMPLES]
    start, queue = stories
    earlier = [model["jobs"][92] for model in start]
    check([(r["release"], r["dispatch"], r["delivered"]) for r in earlier]
          == [(3, 14, 62), (3, 130, 222), (3, 126, 196), (3, 16, 71)], "Order #93 changed")
    check([run["jobs"][170]["delivered"] for run in start] == [131, 62, 62, 216],
          "Order #171 changed")
    with (ROOT.parent/"data"/"holdout35.csv").open(encoding="utf-8-sig") as f:
        columns = next(f).strip().split(",")
        lines = [dict(zip(columns, r, strict=True)) for r in
                 csv.reader(line for line in f if line.startswith("974189,"))]
    check(len(lines) == 192 and lines[92]["line"] == "93" and lines[170]["line"] == "171"
          and lines[92]["sku"] != lines[170]["sku"], "Order identities")
    for run, assigned in zip(start, (93, 171, 171, 131), strict=True):
        trace = read(run["trace"])
        for idx in (92, 170):
            j = trace["jobs"][idx]
            check(j["release"] == 3 and not j["urgent"] and j["kg"] == 12
                  and trace["pick"][idx] == [3, 7], "Shared pickup changed")
        check([j["order"] for j in run["jobs"] if j["dispatch"] == 14 and j["robot"] == 118]
              == [assigned], run["model"] + " R118 assignment")
    check(start[3]["data"][-1]["robot"] == 12 and start[3]["data"][-1]["deadline"] == 15,
          "Main39 order #93 dispatch changed")
    for record in start[3]["data"]:
        if record["opportunity"]:
            target = 50 - (4 * min(record["pending"], 80) + 5 * record["span"]) // 10
            check(record["deadline"] == target, "Main39 wait trigger changed")
    check([run["jobs"][12]["startPack"] for run in queue[:3]] == [41, 224, 41], "Order #13 changed")
    # A skipped equal-cost solution and a changed immediate pick are distinct events.
    log = {r["tick"]: r for r in start[1]["data"]}
    check(log[14]["gap"] == 0 and log[14]["decidedCost"] == 192034 and
          log[114]["gap"] == 0 and not log[14]["selected"] and not log[114]["selected"] and
          log[124]["immediate"] and log[124]["gap"] == 1136 and not log[124]["selected"] and
          log[130]["selected"] and earlier[1]["waitPack"] == 39, "Main38 probe changes")
    check(not start[0]["data"][-1]["immediate"] and start[0]["data"][-1]["robot"] == 118,
          "Carry36 slot changed")
    check(queue[1]["jobs"][12]["waitPack"] == 186 and queue[2]["jobs"][12]["waitPack"] == 3,
          "Main37 or Main38 packing wait changed")
    selected = {(seed, p, r["model"]): r["jobs"] for (seed, p, _, _), group in zip(EXAMPLES, stories)
                for r in group}
    names = {"Carry36":"g", "Main37":"m", "Main38":"h", "Fixed38":"p", "Main39":"v"}
    variants = {"NoPool39":"a", "NoMatch39":"b", "Fixed39":"c", "NoRoute39":"d"}
    exits = [{name: [] for name in {**names, **variants}} for _ in EXAMPLES]
    matched = set()
    for row in rows("case_orders39.csv"):
        if int(row["layout"]) != 5:
            continue
        seed, p, i = int(row["seed"]), int(row["pulse"]), int(row["id"])
        if (seed, p, "Main39") not in selected:
            continue
        for name, code in {**names, **variants}.items():
            values = exits[p][name]
            check(i == len(values)+1 and int(row[code]) > int(row["release"]), code)
            values.append(2 * int(row[code]))
        for name, code in names.items():
            jobs = selected.get((seed, p, name))
            if jobs:
                j = jobs[i-1]
                check([int(row[k]) for k in ("id", "release", "rush", code)]
                      == [j[k] for k in ("order", "release", "urgent", "delivered")], name)
                matched.add((seed, p, name, i))
    check(len(matched) == 8*192, "Compiled ledger coverage")
    check(all(exits[0][model][92] == 142 for model in variants), "Ablations changed for #93")
    check(all(exits[1][model][12] == 120 for model in variants), "Ablations changed for #13")
    times = [r for r in rows("analysis/time39.csv") if r["scope"] == "test"
             and r["sample"] == "active" and r["model"] == "Main39"]
    timing = {r["reference"]: [int(r["runs"]), float(r["mean_us"]), float(r["reference_us"])]
              for r in times if r["reference"] in REFERENCES}
    check(set(timing) == set(REFERENCES), "Timing coverage")
    costs = {}
    for r in rows("latency/latency39.csv"):
        if r["group"] == "combined":
            check(int(r["scenarios"]) == 297 and int(r["calls"]) == 4*int(r["ticks"]), r["policy"])
            costs[r["policy"]] = [float(r[k]) for k in ("p50_us", "p95_us", "p99_us")]
    check(set(costs) == set(REFERENCES) | {"Main39"}, "Dispatch timing coverage")
    return dict(stories=stories, exits=exits, results=study(), timing=timing, costs=costs,
                nativeOnly=native_only)


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AisleLab 39 · From candidate to dispatch</title>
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
</style>
</head>
<body>
<main>
__STATUS__
<header><b><span class="accent">▥</span> AisleLab <span class="accent">39</span></b>
<nav><a href="#choices">Dispatch replay</a><a href="#cases">Order costs</a><a href="#study">Test results</a></nav></header>
<noscript>Enable JavaScript for offline playback or read the <a href="analysis/README.md">study</a>.</noscript>
<div class="hero">
<div class="tag">Window 974189 · Layout 5 · Natural arrivals · 128 robots</div>
<h1>Why did order #93 leave 320 seconds later?</h1>
<p>Carry36 shipped it at 124 s. Main38 shipped it at 444 s. Of that gap, <b>232 seconds</b> came before dispatch. The rest came after a robot was assigned.</p>
<div class="keys">
<button id="gain">#93 · <span class="positive">302 s earlier</span></button>
<button id="cost">#171 · <span class="negative">308 s later</span></button>
<small>Main39 versus Main38 in the same shift. All four V39 ablations also shipped #93 at 142 s, so this example alone cannot show that adaptation helped.</small>
</div>
</div>
<div class="pair" id="choices">
<article>
<h2>Getting into the pool is only one step</h2>
<div class="legend">
<span><i class="blocked"></i>No free robot</span><span><i class="out"></i>Outside pool</span><span><i class="pool"></i>In pool</span><span><i class="instant"></i>Immediate pick only</span><span><i class="sent"></i>Dispatched</span>
</div>
<div id="lanes"></div>
<div id="axis"></div>
<input id="clock" type="range" min="4" step="2" value="14" aria-label="Dispatch tick">
<div class="row"><div class="keys compact"><button id="play">▶ Play</button><button id="prev">‹ Back</button><button id="next">Next ›</button></div><b id="moment"></b></div>
<div id="jump" class="keys compact"></div>
<small id="axisNote">After release at 6 s, each column covers one dispatch tick, four seconds apart. Blank cells follow dispatch. Select a column or move the slider.</small>
</article>
<article>
<div class="tag" id="stamp"></div><h2 id="event"></h2>
<div id="live"></div>
<p class="explain" id="context"></p>
</article>
</div>
<section id="detail">
<div class="row"><h2>How did the four policies decide?</h2><b class="accent" id="instantTime"></b></div>
<div class="scroll"><table id="snapshot" aria-label="Candidate data for the current tick"></table></div>
<p class="tagline">The dispatcher seeds the pool with greedy robot and order pairs, then fills remaining slots by rank. The immediate match uses only current robot slots. The final command can change when the policy considers later slots.</p>
<p class="tagline gap"><b>Cost gap</b> measures the cheapest assignment that sends #93 now minus the actual cost. A zero can mean a tie. These are model units, independent of seconds. Carry36 has no forced-cost measurement.</p>
<p class="tagline gap" id="trigger"></p>
<p class="note"><b>Two different items shared the same pickup.</b> Orders #93 and #171 both arrived at 6 s as ordinary 12 kg loads at grid point (3, 7). At 28 s, robot 118 took #93 in Carry36, #171 in Main38 and Fixed38, and #131 in Main39. Across #93 and #171 together, Main39 added 6 s of total latency versus Main38.</p>
<details><summary>Read the decision log and definitions</summary>
<p>Every opportunity requires a pending order, an even tick and a free robot. Each policy can fill up to four robot slots from a pool of up to 16 candidates. A seed occupies one of the first slots in this pool. A fill rank applies to a nonseed. Pool position identifies where the order appears, without predicting the final choice.</p>
<p>Main39 adjusts a 50-tick wait trigger using the pending count and shortest travel time from pickup through inspection to packing. The resulting priority increase applies only after that trigger. Other changes affect candidate prices and the choice of route before then.</p>
<p>The immediate match answers a hypothetical question. Would #93 be selected using only the current slots? A final assignment can differ in either direction. The actual command supplies the robot ID. Blank values after dispatch mean the order no longer competes.</p>
<p>For an in-pool order, the offline audit places it in each available current slot, solves the remaining assignment again and keeps the lowest total cost. This calculation holds the policy’s candidate set and cost matrix fixed. It cannot determine the downstream result of forcing a dispatch.</p>
<p>Each replay uses the same releases and plant. Past actions can change which robots are available. Equal clock times need not mean equal states. These logs reconstruct each controller’s own decisions from native simulation states.</p>
<label>Full log for<select id="logPolicy"></select></label>
<div class="scroll"><table id="events" aria-label="Candidate decisions by tick"></table></div>
<div class="keys sources"><a href="matlab/probe39.m">Diagnostic code</a><a href="matlab/proposal39.m">Assignment code</a></div>
</details>
</section>
<section id="cases">
<div class="tag">Two inspected examples · 192 orders each</div>
<h2>Which orders gained time, and which paid for it?</h2>
<div class="keys" id="examples"><button id="case0">01 &nbsp; #93 · Dispatch</button><button id="case1">02 &nbsp; #13 · Packing</button></div>
<div class="row gap"><b id="caseLabel"></b><label>Compare Main39 with<select id="baseline"></select></label></div>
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
<p id="limits" class="note gap"></p>
<details><summary>Check exit times across all nine policies</summary>
<div class="scroll"><table id="ablations" aria-label="Exit times across nine policies"></table></div>
<p>These exits come from the <a href="case_orders39.csv">compiled order ledger</a>. NoPool39 removes the extra candidate promotion. NoMatch39 drops the extra matching credit. Fixed39 uses a fixed wait trigger. NoRoute39 removes the V39 routing adjustments. None of these ablations resets every other policy change.</p></details>
<details><summary>Check the four traces and their source records</summary><div id="proof" class="sources"></div></details>
</section>
<section id="study">
<div class="row"><div><span class="tag" id="runCount"></span><h2>How well did the change travel?</h2></div>
<label>Compare Main39 with<select id="ref"><option>Main38</option><option>Fixed38</option><option>Carry36</option><option>Main37</option></select></label></div>
<p class="gap">Each trading date carries equal weight. Change means Main39 minus the reference. Dispatch times measure how long ordinary orders waited before assignment. Higher throughput and lower energy, latency and review work are favorable.</p>
<div class="tables" id="tables"></div>
<div class="note" id="penalties"></div>
<details><summary>Every policy, the evaluation split and limitations</summary>
<div id="allMetrics"></div>
<p>Each episode serves 192 orders. Pre-dispatch and end-to-end percentiles refer to ordinary orders and are calculated within each episode. End-to-end latency runs from release to conveyor exit. Energy includes the robot’s return.</p>
<p>We exclude all five inspected windows plus date IDs 1–120 on layouts 1–5. The burst variant moves releases from ticks 8–51 to tick 52. Unchanged copies do not count twice.</p>
<p>Sales lines from a single retailer were transformed into simulated orders. Layouts, travel, priority, equipment faults and energy are modeled. The examples above were inspected during development. The evaluation reuses historical inputs from earlier versions. It cannot establish a guaranteed delay bound, physical safety or transfer to another retailer.</p>
</details>
<div class="keys sources"><a href="analysis/README.md">Methods and limits</a><a href="analysis/overview39.svg">Overview</a><a href="analysis/metrics39.csv">Policy means</a><a href="analysis/paired39.csv">Paired effects</a><a href="analysis/orders39.csv">Order delays</a><a href="analysis/stability39.csv">Monthly sensitivity</a><a href="analysis/time39.csv">Runtime</a><a href="case_orders39.csv">Inspected windows</a></div>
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
const runs=db.stories[0], focus=r=>r.jobs[92], probe=(r,t)=>r.data[t-focus(r).release];
const last=Math.max(...runs.map(r=>focus(r).dispatch)), nTicks=(last-4)/2+1;
const state=r=>!r?"blank":r.selected?"sent":r.immediate?"instant":r.inPool?"pool":r.opportunity?"out":"blocked";
const describe=r=>!r?"Already dispatched":r.selected?"Sent with R"+r.robot:!r.opportunity?r.tick%2?"Between decisions":"No free robot":r.immediate?"Immediate pick only":r.inPool?"In pool":"Outside pool";
let clock=14,playback=null;
function stop(){
  clearInterval(playback);playback=null;$("play").textContent="▶ Play";
}
function jump(t){
  stop();setClock(t);
}
function decision(t){
  if(t===14)return ["A final match can add an order","Carry36 sends #93 despite omitting it from the immediate match. Main38 skips it even though another solution can send it at the same modeled cost."];
  if(t===124)return ["A first choice can still wait","Main38 would send #93 using only the current slots. Forcing it into the final match raises the cost by 1,136 model units. It waits 12 more seconds."];
  if(t===114)return ["Another equally priced solution","Main38 again leaves #93 waiting. Requiring dispatch now still yields the same modeled cost. This does not predict equal delivery times."];
  if(t===130)return ["Main38 finally sends #93","At 260 s, robot 24 gets the assignment. Packing later adds another 78 s of queueing before this order leaves at 444 s."];
  const r=runs[3],d=probe(r,t);
  if(d&&d.selected)return ["Main39 sends #93",`Robot ${d.robot} takes the job at age 26 s, before the 30 s wait trigger. The order leaves at ${2*focus(r).delivered} s, ${delta(2*(focus(r).delivered-222))} than in Main38.`];
  if(t===8)return ["A candidate can stay behind","Main38 includes #93 in its pool for the first time. Its immediate match chooses other orders."];
  if(!d)return ["After Main39 dispatches","The later cells for Main39 are blank. The robot now owns this order and it cannot be assigned again."];
  if(!d.opportunity)return ["No free robot in Main39","The dispatcher cannot issue a new assignment here. This column does not count as an opportunity for this policy."];
  if(!d.inPool)return ["The pool is the first filter","At this tick, Main39 leaves #93 outside the pool. It cannot win the current assignment."];
  return ["A candidate is still waiting",`Main39 includes #93 ${d.seeded?"among the greedy seed pairs":"as a fill candidate"}. ${d.immediate?"Its immediate choice changes in the final command.":"The available robots go to other orders."}`];
}
function setClock(t){
  clock=t;$("clock").value=t;$("prev").disabled=t===4;$("next").disabled=t===last;
  const label=`Tick ${t} · ${2*t} s`;
  $("moment").textContent=`${2*t} s`;$("instantTime").textContent=label;
  $("stamp").textContent=`${label} · #93 released at 6 s`;
  const current=probe(runs[3],t),final=runs[3].data.at(-1);
  const seen=current?.opportunity?current:final;
  $("trigger").innerHTML=`<b>Main39 at ${2*seen.tick} s</b> · Age ${2*seen.age} s · Wait trigger ${2*seen.deadline} s. ${seen.age<=seen.deadline?"The order is still below the point where extra wait credit begins.":"The order qualifies for additional wait credit."} The trigger influences priority without guaranteeing dispatch.`;
  const [title,note]=decision(t);$("event").textContent=title;$("context").textContent=note;
  document.querySelectorAll(".pointer").forEach(el=>el.style.left=`calc(${100*((t-4)/2+.5)/nTicks}% - 1px)`);
  $("live").innerHTML=runs.map(run=>{
    const r=probe(run,t),job=focus(run);
    const info=!r?`Sent at ${job.dispatch*2} s · Exit ${job.delivered*2} s`:
      r.opportunity?`${r.pending} pending · ${r.free} free · ${r.inPool?`Pool ${r.poolPosition} of ${r.poolSize}`:"No pool slot"}`:
        `${r.pending} pending · ${r.free} free`;
    return `<div class="outcome"><div class="row"><b>${run.model}</b><b class="tagline ${r?.selected?"positive":r?.immediate?"gold":""}">${describe(r)}</b></div><small>${info}</small></div>`;
  }).join("");
  $("snapshot").innerHTML=headers(["Policy","Pending","Free robots","Seed","Fill rank","Pool slot","Immediate pick","Cost gap","Actual dispatch"])+
    "<tbody>"+runs.map(run=>{
      const r=probe(run,t);
      const data=!r?["–","–","–","–","–","–","–",`At ${focus(run).dispatch*2} s`]:
        !r.opportunity?[r.pending,r.free,"–","–","–","–","–","No free robot"]:
        [r.pending,r.free,yes(r.seeded),number(r.fillRank),r.inPool?`${r.poolPosition} / ${r.poolSize}`:"Out",yes(r.immediate),r.gap===undefined?"–":comma(r.gap),r.selected?"R"+r.robot:"No"];
      return `<tr class="${r?.selected?"current":""}">${cells([run.model,...data])}</tr>`;
    }).join("")+"</tbody>";
}
$("lanes").innerHTML=runs.map(run=>{
  const log=run.data,count=k=>log.reduce((s,t)=>s+t[k],0);
  const text=`${count("opportunity")} chances · ${count("inPool")} in pool · ${count("immediate")} immediate · Sent ${2*focus(run).dispatch} s`;
  const blocks=Array.from({length:nTicks},(_,i)=>{
    const t=4+i*2,r=probe(run,t),label=`${run.model} · ${t*2} s · ${describe(r)}`;
    return `<button tabindex="-1" data-tick="${t}" title="${label}" aria-label="${label}" class="${state(r)}"></button>`;
  }).join("");
  return `<div class="lane"><div class="row"><b>${run.model}</b><small>${text}</small></div>
    <div class="track" style="grid-template-columns:repeat(${nTicks},minmax(0,1fr))">${blocks}<i class="pointer"></i></div></div>`;
}).join("");
$("lanes").querySelectorAll("button").forEach(el=>el.onclick=()=>jump(+el.dataset.tick));
$("axis").innerHTML=[4,36,68,100,last].map(t=>`<span>${t*2} s</span>`).join("");
$("clock").max=last;$("clock").oninput=e=>jump(+e.target.value);
$("prev").onclick=()=>jump(Math.max(4,clock-2));$("next").onclick=()=>jump(Math.min(last,clock+2));
$("play").onclick=()=>{
  if(playback!==null){stop();return}
  if(clock===last)setClock(4);
  $("play").textContent="Ⅱ Pause";
  playback=setInterval(()=>{setClock(Math.min(last,clock+2));if(clock===last)stop()},230);
};
const landmarks=[[14,"Carry36 sends"],[124,"Main38 changes pick"],[130,"Main38 sends"],[focus(runs[3]).dispatch,"Main39 sends"]];
$("jump").replaceChildren(...landmarks.sort((a,b)=>a[0]-b[0]).map(([t,name])=>button(`${name} · ${2*t} s`,()=>jump(t))));
function log(){
  const run=runs.find(r=>r.model===$("logPolicy").value);
  const table=headers(["Tick","Time (s)","Age (s)","Pending","Free","Seed","Fill rank","Pool slot","Immediate","Chosen cost","Forced cost","Gap","Outcome"]);
  $("events").innerHTML=table+"<tbody>"+run.data.map(r=>{
    const tick=r.tick%2?r.tick:`<button class="shortcut" data-tick="${r.tick}">${r.tick}</button>`;
    return `<tr class="${r.selected?"current":""}">${cells([tick,r.tick*2,r.age*2,r.pending,r.free,
      r.opportunity?yes(r.seeded):"–",number(r.fillRank),number(r.poolPosition),r.opportunity?yes(r.immediate):"–",...[r.decidedCost,r.forcedCost,r.gap].map(v=>v===undefined?"–":comma(v)),describe(r)])}</tr>`;
  }).join("")+"</tbody>";
  $("events").querySelectorAll("button").forEach(el=>el.onclick=()=>{jump(+el.dataset.tick);$("choices").scrollIntoView()});
}
$("logPolicy").innerHTML=options(runs.map(r=>r.model));$("logPolicy").value="Main38";$("logPolicy").onchange=log;

let scenario=0,story=db.stories[0],selected=93,control=1,diffs=[];
const caption=i=>`#${i+1} · ${story[0].jobs[i].urgent?"Urgent":"Ordinary"} · ${delta(diffs[i])}`;
function hint(){
  $("hint").textContent="Order IDs increase left to right. Circles mark urgent orders. Choose a cell or use the arrow keys.";
}
function inspect(id){
  selected=id;$("inspect").value=id;
  const idx=id-1,js=story.map(r=>r.jobs[idx]),ref=js[control],now=js[3],name=story[control].model;
  const scale=Math.max(...js.map(j=>j.delivered-j.release));
  $("delta").innerHTML=`${now.urgent?"Urgent":"Ordinary"} · Exit ${sign(diffs[idx])} s`;
  $("bars").innerHTML=js.map((j,i)=>{
    const span=(kind,duration)=>`<span class="${kind}" style="width:${100*duration/scale}%" title="${2*duration} seconds"></span>`;
    const parts=span("pre",j.dispatch-j.release)+span("move",j.arrivePack-j.dispatch)+
      span("wait",j.waitPack)+span("after",j.delivered-j.startPack);
    return `<div class="row"><b>${story[i].model}</b><small>Sent ${2*j.dispatch} s · Exit ${2*j.delivered} s</small></div>
      <div class="bar">${parts}</div>`;
  }).join("");
  const sent=2*(now.dispatch-ref.dispatch),later=diffs[idx]-sent;
  $("effect").innerHTML=`<b>Order #${id} against ${name}</b><br>Time before dispatch ${sign(sent)} s · Time after dispatch ${sign(later)} s.<br>
    Main39 assigned robot ${now.robot} and shipped the order ${delta(diffs[idx])}.`;
  $("ledger").innerHTML=headers(["Policy","Robot","Release","Dispatch","Pickup","QC wait","Pack","At pack","Pack wait","Start","Belt","Exit"])+
    "<tbody>"+js.map((j,i)=>`<tr class="${i===3?"current":""}">${cells([story[i].model,"R"+j.robot,2*j.release,2*j.dispatch,2*j.arrivePick,
      2*j.waitQC,"P"+j.pack,2*j.arrivePack,2*j.waitPack,2*j.startPack,2*j.startBelt,2*j.delivered])}</tr>`).join("")+"</tbody>";
  const all=db.exits[scenario];
  $("ablations").innerHTML=headers(["Order #"+id,...Object.keys(all)])+"<tbody><tr>"+
    cells(["Exit (s)",...Object.values(all).map(values=>values[idx])])+"</tr><tr>"+
    cells(["vs "+name+" (s)",...Object.values(all).map(values=>sign(values[idx]-2*ref.delivered))])+"</tr></tbody>";
  Array.from($("cells").children).forEach((el,i)=>{el.setAttribute("aria-current",String(i===idx));el.tabIndex=i===idx?0:-1});
  hint();
}
function compare(){
  control=story.findIndex(r=>r.model===$("baseline").value);
  const goal=story[3],reference=story[control];
  diffs=goal.jobs.map((j,i)=>2*(j.delivered-reference.jobs[i].delivered));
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
  const marks=new Set(scenario?[13,43]:[93,171]);
  if(lo<0)marks.add(diffs.indexOf(lo)+1);
  if(hi>0)marks.add(diffs.indexOf(hi)+1);
  $("picks").replaceChildren(...[...marks].map(id=>button(`#${id} · ${delta(diffs[id-1])}`,()=>inspect(id))));
  const old=reference.model,t=goal.jobs[12],c=goal.jobs[42];
  const explanation=scenario?
    `In this burst, #13 waited 372 s at packing with Main37 and 6 s with Main38. Packing stations 1–6 paused from 144 s until 224 s. With Main39, #13 waited ${2*t.waitPack} s at P${t.pack} and left at ${2*t.delivered} s. All four ablations matched its exit. Order #43 left ${delta(2*(c.delivered-story[2].jobs[42].delivered))} versus Main38. <a href="../v38/Replay38.html">Previous station replay</a>`:
    `Order #93 was the last to leave in Main38. Its delay relative to Carry36 was the largest observed in the previous natural-arrival evaluation. This window is now a development example.`;
  $("limits").innerHTML=`${explanation} <b>Last exit</b> · ${old} ${2*reference.finish} s → Main39 ${2*goal.finish} s. ${hi>0?`Order #${diffs.indexOf(hi)+1} took ${hi} s longer with Main39.`:"No order left later here."}`;
  inspect(selected);
}
function choose(i){
  scenario=i;story=db.stories[i];selected=i?13:93;
  $("caseLabel").textContent=i?"974517 · Layout 5 · Burst":"974189 · Layout 5 · Natural";
  $("case0").setAttribute("aria-pressed",String(!i));$("case1").setAttribute("aria-pressed",String(!!i));
  $("baseline").innerHTML=options(story.slice(0,3).map(r=>r.model));
  $("baseline").value=i?"Main37":"Main38";
  const status=db.nativeOnly?"The preview skips host validation.":"Order stages match the output tables from the reopened Simulink models.";
  $("proof").innerHTML=`<p>V39 histories come from the MATLAB simulation code run in GNU Octave. ${status} ${i?
      "The first three runs reuse V38 records. Only Main39 was rerun in V39 for this example.":
      "Intermediate candidate states come from a native replay of the recorded choices."}</p>`+
    story.map(r=>`<p><b>${r.model} · V${r.version}</b> · ${r.samples} samples · ${r.steps} simulated review steps<br>
      <a href="${r.trace}">Native trace</a>${r.source?`<a href="${r.source}">Candidate log</a>`:""}
      ${r.gapSource?`<a href="${r.gapSource}">Cost comparison</a>`:""}
      ${r.host?`<a href="${r.host}.json">Host report</a><a href="${r.host}_orders.csv">Order times</a><a href="${r.host}.slx">Simulink model</a>`:""}</p>`).join("");
  compare();
}
$("case0").onclick=()=>choose(0);$("case1").onclick=()=>choose(1);
for(const [id,order] of [["gain",93],["cost",171]])$(id).onclick=()=>{
  stop();choose(0);inspect(order);$("cases").scrollIntoView();
};
$("inspect").innerHTML=options(Array.from({length:192},(_,i)=>i+1));
$("inspect").onchange=e=>inspect(+e.target.value);
$("baseline").onchange=compare;

const patterns=["Natural arrivals","Changed bursts"];
const labels=["Exits / 100 ticks","Wh / order","Urgent mean (s)","Dispatch P95 (s)","Dispatch P99 (s)","Dispatch max (s)","Ordinary P95 (s)","Ordinary P99 (s)","Ordinary max (s)","Review steps"];
const fixed=[3,4,3,3,3,3,3,3,3,2];
function benchmark(){
  const ref=$("ref").value;
  const sum=key=>db.results.reduce((s,r)=>s+r.changes[ref][key],0);
  const n=db.results.reduce((s,r)=>s+r.runs,0);
  $("runCount").textContent=`${comma(n)} evaluation scenarios · 128 robots`;
  $("tables").innerHTML=db.results.map((r,i)=>{
    const a=r.means[ref],b=r.means.Main39,c=r.changes[ref];
    const lost=c.lost.length?`Throughput fell on ${c.lost.length===1?"layout":"layouts"} ${c.lost.join(", ")}.`:"No layout lost throughput on average.";
    return `<div><div class="row"><h3>${patterns[i]}</h3><small>${comma(r.runs)} cases · ${r.days} dates</small></div>
      <div class="scroll"><table aria-label="${patterns[i]}">${headers(["Measure",ref,"Main39","Change"])}
      <tbody>${labels.map((label,k)=>`<tr>${cells([label,a[k].toFixed(fixed[k]),b[k].toFixed(fixed[k]),sign(b[k]-a[k],fixed[k],k===0)])}</tr>`).join("")}</tbody>
      </table></div>
      <small>Throughput ${sign(100*(b[0]/a[0]-1),3,true)}% · Energy ${sign(100*(b[1]/a[1]-1),3)}%</small>
      <small>95% interval for throughput change across resampled months · ${c.lo.toFixed(3)}% to ${c.hi.toFixed(3)}%. ${c.lo<=0&&c.hi>=0?"This includes zero. ":""}${lost}</small>
      <small>Largest delay of one order against ${ref} · <b>${c.worst_s} s</b></small></div>`;
  }).join("");
  const [runs,main,other]=db.timing[ref];
  const over=name=>comma(db.results.reduce((n,r)=>n+r.over[name],0));
  const policyCost=db.costs.Main39,baseCost=db.costs[ref];
  $("penalties").innerHTML=`<p>Against ${ref}, Main39 improved throughput, energy and urgent mean together in <b>${comma(sum("win"))}</b> scenarios. At least one of six end-to-end or efficiency measures worsened in <b>${comma(sum("anyLoss"))}</b>. These groups can overlap.</p>
    <p>Ordinary order instances waiting over 180 s for assignment · <b>${over("Main39")}</b> with Main39 and <b>${over(ref)}</b> with ${ref}.</p>
    <p><b>${comma(sum("late"))}</b> order instances shipped later, including <b>${comma(sum("late_urgent"))}</b> urgent instances. Delays exceeded 240 s for <b>${comma(sum("orders_gt_240s"))}</b> instances. These counts pool repeated orders across scenarios. They do not measure unique customers.</p>
    <p>Across ${runs} timed evaluation episodes, the compiled simulator averaged <b>${main.toFixed(1)} µs</b> with Main39 and <b>${other.toFixed(1)} µs</b> with ${ref}. This includes the plant and controller over an entire episode.</p>
    <p>For ticks issuing assignments, <a href="latency/README.md">P95 computation time</a> was <b>${policyCost[1].toFixed(2)} µs</b> with Main39 and <b>${baseCost[1].toFixed(2)} µs</b> with ${ref} (${sign(100*(policyCost[1]/baseCost[1]-1),2)}%). These observations include the plant update. They depend on the host.</p>`;
}
$("allMetrics").innerHTML=db.results.map((r,i)=>`<h3>${patterns[i]}</h3><div class="scroll"><table>
  ${headers(["Policy",...labels])}<tbody>${Object.entries(r.means).map(([name,values])=>
    `<tr class="${name==="Main39"?"current":""}">${cells([name,...values.map((v,k)=>v.toFixed(fixed[k]))])}</tr>`).join("")}</tbody></table></div>`).join("");
$("ref").onchange=benchmark;
log();setClock(14);choose(0);benchmark();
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
        raise SystemExit("Replay39.html differs from the evidence. Rebuild with --write.")
    print("PREVIEW ONLY." if args.native_only else "HOST PASS.",
          "Eight histories, five candidate logs, four cost audits and evaluation tables match Replay39.html.")
