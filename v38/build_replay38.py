"""Generate or verify the standalone order and station replay. Python 3.10+."""
import argparse
import csv
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "Replay38.html"
MODELS = ("Carry36", "Main37", "Main38")
POLICIES = MODELS + ("NoReview38", "NoGuard38", "NoRoute38", "Fixed38", "FullReview38")
CODES = "gmhadrpf"
CASES = ((974517, 5), (972037, 3))
KEYS = "order release urgent dispatch robot qc pack delivered".split()
STAGES = "arrivePick arriveQC startQC arrivePack startPack startBelt returned".split()
MEASURES = "rate wh rush_s p95_s p99_s maximum_s steps".split()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def order_cases():
    """Index all 32 compiled scenarios by order ID, in seconds."""
    out = {}
    for raw in rows("case_orders38.csv"):
        row = {k: int(v) for k, v in raw.items()}
        key = f"{row['seed']}-{row['layout']}-{row['pulse']}"
        group = out.setdefault(key, [])
        check(row["id"] == len(group) + 1 and row["rush"] in (0, 1), key)
        check(all(row[k] > row["release"] >= 0 for k in CODES), key)
        group.append([2 * row["release"], row["rush"], *(2 * row[k] for k in CODES)])
    check(set(out) == {f"{s}-{l}-{p}" for s, _ in CASES
                       for l in range(1, 9) for p in (0, 1)}, "Scenario coverage")
    check(all(len(g) == 192 for g in out.values()), "Order coverage")
    return out


def verify_grants(jobs, model, outage, stage):
    """Reconstruct each service start from arrivals and station timers."""
    station_id, arrival, start = stage.lower(), "arrive" + stage, "start" + stage
    packing = stage == "Pack"
    for station in {j[station_id] for j in jobs}:
        line = [j for j in jobs if j[station_id] == station]
        free = 0
        while line:
            t = max(free, min(j[arrival] for j in line))
            restricted = packing and outage and station <= 6
            if restricted and 72 <= t < 112:
                t = 112
            ready = [j for j in line if j[arrival] <= t]

            def rank(j):
                if model != "Main38":
                    return 0, -j["robot"]
                age, wait = t - j["release"], t - j[arrival]
                limit = max(1, 11 - min(age // 16, 8))
                boost = 10000 + 10 * wait if wait >= limit else 0
                return boost + 300 * j["urgent"] + age, -j["robot"]

            winner = max(ready, key=rank)
            free = t + (11 if packing else 8)
            if restricted and t < 72 < free:
                free += 40
            check(winner[start] == t and (winner["startBelt"] == free if packing
                                         else winner["arrivePack"] >= free),
                  f"{model} {stage} {station} at tick {t}")
            line.remove(winner)


def trace(seed, layout, model, cases, native_only):
    # Two control ledgers for the second example were archived with V37.
    legacy = seed == 972037 and model != "Main38"
    version, prefix, suffix = (37, "../v37/", "") if legacy else (38, "", "_P1")
    stem = f"{prefix}host/Aisle{version}_{model}_L{layout}_N128_S{seed}_P1"
    path = f"{prefix}matlab/traces/{seed}_{model}{suffix}.json"
    native = read(path)
    stats = native["stats"]
    check([native[k] for k in ("seed", "layout", "pulse", "method", "fleet", "tickSeconds")]
          == [seed, layout, 1, model, 128, 2], path)
    check(native["outages"] == (seed == 974517) and stats["steps"] <= 800 and
          (model != "Main38" or stats["steps"] == stats["branches"] == 0), path)
    if native_only:
        census = [None] * 192
    else:
        report = read(stem + ".json")
        host = report["host"]
        check(report["seed"] == seed and report["policy"] == model and
              report["layout"] == layout and report["pulse"] and report["robots"] == 128 and
              report["orders"] == 192 and report["tickSeconds"] == 2 and
              native["outages"] == report["outages"], stem)
        check(host["engine"] == "Simulink" and host["mode"] == "normal" and host["reopened"] and
              host["matchedStates"] and host["matchedCache"] and host["matchedDiagnostics"] and
              host["maxActionError"] == host["maxKpiError"] == 0 and
              host["samples"] == len(native["ticks"]), stem)
        check(stats["steps"] == report["stats"]["steps"] and
              stats["finish"] == report["stats"]["finish"], stem)
        census = rows(stem + "_orders.csv")
    jobs = []
    expected = cases[f"{seed}-{layout}-1"]
    for index, (j, r, compiled) in enumerate(zip(native["jobs"], census, expected, strict=True), 1):
        item = {k: int(j[{"order": "job", "dispatch": "tick"}.get(k, k)]) for k in KEYS + STAGES}
        item["waitQC"] = item["startQC"] - item["arriveQC"]
        item["waitPack"] = item["startPack"] - item["arrivePack"]
        if not native_only:
            row = {k: int(v) for k, v in r.items()}
            check(row == ({k: item[k] for k in KEYS} if legacy else item), f"{stem} order {index}")
        check(item["order"] == index and compiled[:2] == [2*item["release"], item["urgent"]]
              and compiled[2 + POLICIES.index(model)] == 2*item["delivered"], path)
        check(item["delivered"] == item["startBelt"] + 8 and
              item["release"] <= item["dispatch"] <= item["arrivePick"] <= item["arriveQC"]
              <= item["startQC"] <= item["arrivePack"] <= item["startPack"], path)
        jobs.append(item)
    for stage in ("QC", "Pack"):
        verify_grants(jobs, model, native["outages"], stage)
    check(stats["finish"] == max(j["delivered"] for j in jobs), path)
    # Preserve ticks for queue scoring. Only the renderer converts these to seconds.
    return dict(name=model, jobs=jobs, stem=stem, path=path, samples=len(native["ticks"]),
                steps=stats["steps"], end=2*stats["finish"], version=version)


def benchmark():
    def test(file):
        return [r for r in rows("analysis/" + file + "38.csv") if r["scope"] == "test"]

    metrics, pairs, orders, timing, stability = map(
        test, ("metrics", "paired", "orders", "time", "stability"))
    layouts = [r for r in rows("analysis/paired38.csv") if r["scope"].startswith("test_L")]
    result = []
    for p, runs in enumerate((20211, 16320)):
        def get(table, model, ref=None):
            item, = [r for r in table if r["pulse"] == str(p)
                     and r["model"] == model and r.get("reference") == ref]
            check(int(item["runs"]) == runs, model)
            return item
        data = {m: [float(get(metrics, m)[k]) for k in MEASURES] for m in POLICIES}
        counts, variation = {}, {}
        for model, ref in (("Main38", "Main37"), ("Main38", "Carry36"), ("Main37", "Carry36")):
            pair, order = get(pairs, model, ref), get(orders, model, ref)
            check(all(isclose(x - y, float(pair["delta_"+k]), abs_tol=1e-7)
                      for x, y, k in zip(data[model], data[ref], MEASURES)), ref)
            check(int(order["orders"]) == 192*runs, ref)
            counts[model+ref] = {k: int(order[k]) for k in
                                 ("late", "late_urgent", "worst_s", "orders_gt_240s")}
            counts[model+ref].update({k: int(pair[k]) for k in ("any_loss", "win_three")})
            if model == "Main38":
                interval, = [r for r in stability if r["model"] == model and r["reference"] == ref
                             and int(r["pulse"]) == p and r["measure"] == "throughput_gain_pct"]
                check(isclose(float(interval["estimate"]), float(pair["throughput_gain_pct"]),
                              abs_tol=1e-7), ref)
                gains = {int(r["scope"][6:]): float(r["delta_rate"]) for r in layouts
                         if r["model"] == model and r["reference"] == ref and int(r["pulse"]) == p}
                check(set(gains) == set(range(1, 9)), ref)
                variation[ref] = dict(lo=float(interval["low_025"]), hi=float(interval["high_975"]),
                                      lost=sorted(k for k, delta in gains.items() if delta < 0))
        check(data["Main38"][-1] == 0, "Unexpected Main38 review")
        result.append(dict(runs=runs, days=int(get(metrics, "Main38")["days"]),
                           means=data, counts=counts, variation=variation))
    times = {}
    for ref in ("Carry36", "Main37"):
        row, = [r for r in timing if r["sample"] == "active" and r["model"] == "Main38"
                and r["reference"] == ref]
        times[ref] = [int(row["runs"]), float(row["mean_us"]), float(row["reference_us"])]
    return dict(results=result, times=times)


def collect(native_only=False):
    cases = order_cases()
    stories = [[trace(s, l, m, cases, native_only) for m in MODELS] for s, l in CASES]
    a, b, c = [t["jobs"] for t in stories[0]]
    check([js[12]["startPack"] for js in (a, b, c)] == [41, 224, 41] and
          all(js[12]["pack"] == 4 and js[12]["robot"] == 124 and
              js[12]["arrivePack"] == 38 and js[12]["release"] == 1 for js in (a,b,c)),
          "Order 13 changed")
    check(all(js[42]["arrivePack"] == 38 and js[42]["robot"] == 62 and js[42]["pack"] == 4
              and js[42]["release"] == 7 and not js[42]["urgent"] and not js[12]["urgent"]
              for js in (b, c)), "Order 43 changed")
    check([js[42]["startPack"] for js in (b, c)] == [41, 52] and
          sum(j["pack"] == 4 and 41 <= j["startPack"] < 224 for j in b) == 13,
          "Station 4 sequence changed")
    return dict(models=POLICIES, cases=cases, stories=stories, nativeOnly=native_only, **benchmark())


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AisleLab 38 · Who gets the next packing slot?</title>
<style>
:root{color-scheme:dark;--bg:#061622;--panel:#0d2535;--line:#2b495b;--white:#f2f8fa;--muted:#b1c8d4;--blue:#88caff;--mint:#64edc5;--amber:#ffce74;--salmon:#ff9e85;--stripe:repeating-linear-gradient(120deg,#934f39 0 3px,#623a36 3px 7px)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--white);font:16px/1.45 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1230px,94%);margin:auto;padding:18px 0 42px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(31px,4.1vw,52px);line-height:1.08;letter-spacing:-.04em;margin:21px 0 8px}
h2{font-size:23px;line-height:1.25;letter-spacing:-.025em}h3{font-size:17px}
p,small,label{color:var(--muted)}b,strong{color:var(--white)}a{color:var(--blue);text-underline-offset:4px}
.row,.keys,header,nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.row,header{justify-content:space-between}
header,footer{padding:0 0 14px;font-size:14px}header{border-bottom:1px solid var(--line)}header b{font-size:22px;letter-spacing:-.035em}
nav a{margin-left:10px}a:hover,.brand,.good{color:var(--mint)}.late{color:var(--salmon)}
.tag,.badge{font:600 12px/1.45 Consolas,monospace;letter-spacing:.075em;text-transform:uppercase;color:var(--blue)}
.tag{display:block;margin-bottom:6px}
button,select,input{font:inherit;cursor:pointer;accent-color:var(--mint);max-width:100%}
button,select{background:#091c29;color:var(--white);font-size:14px;font-weight:600;border:1px solid #476779;padding:8px 13px;border-radius:8px}
button:hover,select:hover{border-color:var(--mint)}
button[aria-pressed=true]{background:var(--mint);color:#062122;border-color:var(--mint)}
button:disabled{opacity:.48;cursor:default}
:focus-visible{outline:3px solid var(--amber);outline-offset:3px}
label{font-size:14px;display:flex;align-items:center;gap:7px}
.choices{margin:18px 0 12px}
.top{display:grid;grid-template-columns:1.72fr 1fr;gap:14px}
article,section{border:1px solid var(--line);border-radius:15px;padding:20px;min-width:0;background:var(--panel)}
section{margin-top:16px;scroll-margin-top:12px}
.side{background:#102c3c}
.side p{font-size:15px;margin-top:9px}
#key{margin:10px 0 14px;font-size:13px;color:var(--muted);gap:14px}
#key i{display:inline-block;width:12px;height:10px;margin-right:5px;border-radius:2px}
.occupied{background:#426982}.held{background:var(--amber)}.target{background:var(--mint)}.halt{background:var(--stripe)}
.lane{margin:12px 0 10px}
.lane small{font-size:14px}.lane strong{font-size:16px}
.rail{position:relative;height:41px;border-radius:5px;background:#071925;margin-top:5px}
.rail button,.rail span,.rail i{position:absolute;display:block}
.rail button{height:26px;bottom:2px;padding:0;overflow:hidden;color:#d9eff8;border:none;border-right:2px solid #091924;border-radius:3px;background:#426982;font:600 11px/1 Consolas,monospace}
.rail button.target{color:#041d22;background:var(--mint)}
.rail button:hover,.rail button:focus-visible{background:#c1e9ff;color:#001520;z-index:3}
.rail .halt{bottom:2px;height:26px;pointer-events:none}
.rail .held{height:6px;top:3px;border-radius:2px}
.rail .pin{top:-3px;height:47px;width:2px;background:white;pointer-events:none;box-shadow:0 0 4px #001222;z-index:4}
.rail .arrival{height:10px;top:1px;border-left:2px solid var(--amber)}
#scale{display:flex;justify-content:space-between;font:12px Consolas,monospace;color:var(--muted)}
#clock{width:100%;height:19px;margin:5px 0 12px}
#play{min-width:84px}
#time{font:700 22px/1.1 Consolas,monospace;color:var(--mint)}
#jumps{margin:10px 0;gap:6px}#jumps button{padding:5px 8px;font-size:13px}
#live{border-top:1px solid var(--line);margin-top:14px}
.liveRow{padding:10px 0;border-bottom:1px solid var(--line)}.liveRow small{display:block;margin-top:4px}
.liveRow .row{font-size:15px}.liveRow span{color:var(--blue)}
#decision{border-left:3px solid var(--amber);padding:0 0 0 12px;margin:14px 0 0}
#decision b{color:var(--amber)}
#decision p{margin:5px 0 0}
details{font-size:15px;color:var(--muted);margin:12px 0 0}summary{cursor:pointer;color:var(--blue);font-weight:600}
details p{margin:8px 0}
#evidence a{display:inline-block;margin-right:13px}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:right}
th,td{border-bottom:1px solid var(--line);padding:6px 3px}
th{color:var(--muted);font-weight:600}th:first-child,td:first-child{text-align:left}
.scroll{overflow-x:auto}
#events{max-height:300px;margin-top:10px}
.current{background:#133d49;color:var(--mint);font-weight:600}
#all .row{margin-bottom:9px}
.tools{gap:8px;margin:14px 0}
.tools label{display:grid;gap:4px;flex:1;min-width:120px}
.ordergrid{display:grid;grid-template-columns:1.25fr 1fr;gap:24px;margin-top:12px}
.ordergrid>div{min-width:0}#cells{display:grid;grid-template-columns:repeat(24,1fr);gap:4px}
#cells button{aspect-ratio:1;border:none;min-width:0;padding:0;border-radius:3px}
#cells button.urgent{border-radius:50%;box-shadow:inset 0 0 0 2px var(--bg)}
#cells button:hover,#cells button[aria-current=true]{outline:2px solid white;outline-offset:1px}
#cells button:focus-visible{outline:3px solid var(--amber)}
#stats{font-size:14px}#hint{display:block;min-height:2.9em;margin-top:9px}
#pick{margin-bottom:6px}
#pick select{width:auto}
#shifts{padding-top:12px;border-top:1px solid var(--line)}
#headline{margin:6px 0 10px}
#charts{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:15px 0}
#charts h3{margin-bottom:5px}#charts small{display:block;margin-top:10px}
#charts table{font-size:14px}
#alerts{background:#071c2b;border-radius:10px;padding:16px;margin-top:12px}
#alerts p{margin:6px 0}
#methods{margin:16px 0}
footer{margin-top:18px;color:var(--muted)}
noscript{display:block;background:#5f3b32;padding:12px}
@media(max-width:980px){.top,#charts,.ordergrid{grid-template-columns:1fr}.ordergrid{gap:15px}#cells{grid-template-columns:repeat(24,1fr)}#cells button{max-height:32px}.choices label{flex-grow:1}.choices select{flex-grow:1}}
@media(max-width:620px){main{width:95%;padding-top:10px}header{gap:6px}nav{gap:12px}nav a{margin-left:0}article,section{padding:13px}.choices .keys{gap:6px}h2{font-size:20px}h1{margin-top:14px}button,select{font-size:14px;padding:8px}#cells{grid-template-columns:repeat(16,1fr)}.rail button{font-size:0}.lane .row{gap:5px}.lane small{font-size:12px}#key{gap:7px;font-size:12px}.lane strong,.lane b{font-size:14px}label{flex-wrap:wrap}.tools label{min-width:125px}#time{font-size:17px}#prev,#next{font-size:12px}#play{min-width:68px}th,td,#charts table{font-size:12px}#pick{flex-wrap:wrap}.timebar{gap:5px}.timebar .keys{gap:5px}#scale{font-size:11px}.tools{display:grid;grid-template-columns:1fr 1fr}#alerts{padding:12px}}
</style>
</head>
<body><main>__STATUS__
<header><b><span class="brand">▥</span> AisleLab <span class="brand">38</span></b>
<nav><a href="#station">Packing replay</a><a href="#all">All orders</a><a href="#results">Test results</a></nav></header>
<noscript>Enable JavaScript to play the embedded traces or read the <a href="analysis/README.md">analysis</a>.</noscript>
<h1>Who gets the next packing slot?</h1>
<p>Order #13 reached packing at 76 seconds in all three runs. Main37 made it wait 366 seconds longer than Carry36, the largest delay in the V37 study.</p>
<div class="row choices" id="station">
<div class="keys" role="group" aria-label="Replay example"><button id="example1">01 &nbsp; Packing outage</button><button id="example2">02 &nbsp; Changing stations</button></div>
<div class="keys" id="focus"></div>
<label>Order<select id="job"></select></label>
</div>
<div class="top">
<article>
<div class="row"><span class="tag" id="case"></span><span class="tag">128 robots · 2 s per tick</span></div>
<h2 id="orderTitle"></h2>
<div class="keys" id="key">
<span><i class="held"></i>Selected wait</span><span><i class="target"></i>Selected service</span><span><i class="occupied"></i>Other orders</span><span><i class="halt"></i>Outage</span>
</div>
<div id="lanes"></div><div id="scale"></div>
<input id="clock" type="range" min="0" step="2" value="82" aria-label="Seconds since shift start">
<div class="row timebar"><div class="keys"><button id="play">▶ Play</button>
<button id="prev" title="Previous service start">‹ Previous</button><button id="next" title="Next service start">Next ›</button></div><b id="time"></b></div>
<div class="keys" id="jumps"></div>
<small>Drag the clock or select a block to visit a service start. Each row follows this order’s packing station.</small>
</article>
<article class="side">
<span class="tag" id="when"></span><h2 id="what"></h2>
<div id="live"></div>
<div id="decision"></div>
<details><summary>How do the rules differ?</summary>
<p>Carry36 and Main37 grant service to the lowest robot ID waiting at an available station. Main38 scores each waiting order by age in ticks, with a 300-point urgent bonus. Its threshold starts at 11 ticks and drops by one tick every 16 ticks of order age, up to eight reductions.</p>
<p>At the threshold, a waiting job gains 10,000 points plus ten times its wait in ticks. Ties go to the lower robot ID. This rule applies at inspection and packing. The controller can change the order of service, but it cannot interrupt active work or bypass an outage.</p>
<a href="matlab/grant38.m">Read the grant rule</a></details>
</article>
</div>
<section>
<div class="row"><h2 id="journey"></h2><small>Seconds from shift start unless labeled as a wait</small></div>
<div class="scroll"><table id="ledger" aria-label="Selected order and station times"></table></div>
<details><summary>See every service start on these packing stations</summary>
<div id="events" class="scroll"><table aria-label="Station service starts" id="eventTable"></table></div></details>
<details><summary>Check the model evidence</summary><div id="evidence"></div></details>
</section>
<section id="all">
<span class="tag">Compiled replay · 32 scenarios · 8 policies</span>
<h2>Which customers waited longer?</h2>
<p>The colored cells compare exit times for the same order. Both station replays are development examples. Of the 32 scenarios in this explorer, only layouts 6–8 of window 972037 enter the evaluation below.</p>
<div class="keys tools">
<label>Window<select id="window"><option>974517</option><option>972037</option></select></label>
<label>Layout<select id="layout"></select></label>
<label>Arrivals<select id="arrival"><option value="0">Natural</option><option value="1" selected>Burst</option></select></label>
<label>Policy<select id="policy"></select></label>
<label>Reference<select id="control"></select></label>
</div>
<div class="ordergrid">
<div><div class="row" id="stats"></div>
<div id="cells" role="group" aria-label="Order exit changes in ID order. Use arrow keys to move."></div>
<small id="hint"></small><div class="keys" id="picks"></div></div>
<div>
<div class="row" id="pick"><label>Order<select id="inspect"></select></label><b id="delta" aria-live="polite"></b></div>
<div class="scroll"><table id="every" aria-label="All policy exit times"></table></div></div>
</div>
<div id="shifts"></div>
</section>
<section id="results">
<div class="row"><div><span class="tag">36,531 evaluation scenarios · 128 robots</span><h2>How often did the change help?</h2></div>
<label>Compare Main38 with<select id="ref"><option>Main37</option><option>Carry36</option></select></label></div>
<p id="headline">Each trading date has equal weight. Changes show Main38 minus the reference. Higher throughput and lower energy, latency and review work are favorable.</p>
<div id="charts"></div><div id="alerts"></div>
<details id="methods"><summary>Compare all eight policies and inspect the limits</summary>
<div id="allMeans"></div>
<p>Each run covers 192 orders. Energy includes the return trip. Urgent mean and ordinary percentiles are calculated within each scenario and averaged first by date, then across dates. Counts of later orders pool repeated scenario instances. An individual order’s delay relative to another policy differs from the change in the maximum latency.</p>
<p>Natural arrivals use simulated release times based on transformed sales lines. Bursts move releases from ticks 8–51 to tick 52. Unchanged burst copies are excluded. Development covers all of window 974517 plus date IDs 1–120 on layouts 1–5. These results concern the remaining combinations from one retailer. Prior versions used some of the same historical inputs.</p>
<p>The simulations model shared stations, outages, priority and travel. They do not establish collision safety, a guaranteed wait bound or transfer to a physical warehouse. Monthly comparisons and removal of individual policy features are in the linked report.</p>
</details>
<div class="keys"><a href="analysis/README.md">Methods and limits</a><a href="analysis/overview38.svg">Overview</a><a href="analysis/metrics38.csv">All means</a><a href="analysis/stability38.csv">Monthly sensitivity</a><a href="analysis/orders38.csv">Order delays</a><a href="analysis/time38.csv">Timing</a><a href="case_orders38.csv">32 order ledgers</a></div>
</section>
<footer class="row"><span>AisleLab · Warehouse Robotics Simulation</span><a href="../NOTICES.md">Data and attribution</a></footer>
</main>
<script>
"use strict";
const db = __PAYLOAD__;

const $=id=>document.getElementById(id);
const comma=n=>n.toLocaleString("en-US");
const raw=(v,p=0)=>v.toFixed(p);
const signed=(n,p=0,more=false)=>`<span class="${n===0?'':(n>0)===more?'good':'late'}">${n>0?'+':n<0?'−':''}${raw(Math.abs(n),p)}</span>`;
const when=n=>n===0?"same time":`${Math.abs(n)} s ${n<0?'earlier':'later'}`;
const choice=(label,callback,current)=>{
  const el=document.createElement("button"); el.textContent=label; el.onclick=callback;
  if(current!==undefined)el.setAttribute("aria-pressed",String(current));
  return el;
};
const options=items=>items.map(x=>`<option>${x}</option>`).join("");
const orders=Array.from({length:192},(_,i)=>i+1);
let example=0,selected=13,lanes=[],last=0,clock=0,timer=null,starts=[];
function stopReplay(){
  clearInterval(timer);timer=null;$("play").textContent="▶ Play";
}
function jump(time){
  stopReplay(); setClock(time);
}
function setClock(t){
  clock=t;$("clock").value=2*t;$("time").textContent=`${t*2} s`;
  $("prev").disabled=!starts.some(x=>x<t);$("next").disabled=!starts.some(x=>x>t);
  document.querySelectorAll(".pin").forEach(el=>el.style.left=`calc(${t/last*100}% - 1px)`);
  const onHold=example===0&&72<=t&&t<112;
  $("when").textContent=`Tick ${t} · ${2*t} seconds from start`;
  $("what").textContent=onHold?"Packing stations 1–6 are offline":t===41&&!example&&[13,43].includes(selected)?"The first contested slot":"At the selected stations";
  $("live").innerHTML=lanes.map(({name,job,jobs})=>{
    const current=jobs.find(j=>j.startPack<=t&&j.startBelt>t);
    const ready=jobs.filter(j=>j.arrivePack<=t&&j.startPack>t).sort((a,b)=>a.arrivePack-b.arrivePack||a.order-b.order);
    const waiting=ready.length?`${ready.length} waiting · ${ready.slice(0,4).map(j=>"#"+j.order).join(", ")}${ready.length>4?" …":""}`:"Queue empty";
    const holding=onHold&&job.pack<=6;
    const serving=current?`${holding?"Paused":current.startPack===t?"Starts":"Serving"} #${current.order} · R${current.robot}`:holding?"Offline":"Free";
    const state=t<job.arrivePack?"en route or upstream":t<job.startPack?`waiting ${2*(t-job.arrivePack)} s`:
      t<job.startBelt?(holding?"paused":"packing"):t<job.delivered?"on belt":"shipped";
    return `<div class="liveRow"><div class="row"><b>${name} · P${job.pack}</b><span>${serving}</span></div>
      <small>#${selected} ${state} · ${waiting}</small></div>`;
  }).join("");
}
$("clock").oninput=e=>jump(+e.target.value/2);
$("prev").onclick=()=>jump(starts.filter(n=>n<clock).pop()??clock);
$("next").onclick=()=>jump(starts.find(n=>n>clock)??clock);
$("play").onclick=()=>{
  if(timer!==null){stopReplay();return}
  const start=performance.now(),from=clock===last?0:clock;
  setClock(from);$("play").textContent="Ⅱ Pause";
  timer=setInterval(()=>{
    const tick=Math.min(last,from+Math.floor((performance.now()-start)/75));
    if(clock!==tick)setClock(tick);
    if(clock===last)stopReplay();
  },35);
};
function decision(){
  if(!example&&selected===13){
    return `<b>Same arrival, different queue</b>
    <p>At 82 s, Carry36 has only #13 ready. Main37 also has #43. Robot 62 beats robot 124 on ID. Thirteen jobs pass #13 before it starts at 448 s, with an 80 s outage along the way.</p>
    <p>In Main38, both have waited 6 s. Order #13 is older, 80 s against 68 s. Age breaks the tie before either wait reaches the threshold.</p>`;
  }
  if(!example&&selected===43){
    return `<b>Who pays for the earlier slot?</b><p>Order #43 starts packing at 82 s in Main37 and 104 s in Main38. It leaves 22 s later. Carry36 routes it to another station.</p>`;
  }
  if(example&&selected===164){
    return `<b>Same urgent load, different station</b><p>Carry36 and Main37 send #164 to packing station 9. It waits 70 s and 8 s respectively. Main38 sends it to station 17 with no packing wait.</p>`;
  }
  if(example&&selected===187){
    return `<b>An ordinary order still loses time</b><p>Main38 ships #187 at 370 s, 148 s later than Carry36. Check the dispatch times below. The packing queue cannot undo an earlier choice.</p>`;
  }
  const [a,b,c]=lanes.map(l=>l.job);
  return `<b>Follow order #${selected}</b><p>Main38 ships it at ${2*c.delivered} s, ${when(2*(c.delivered-b.delivered))} versus Main37 and ${when(2*(c.delivered-a.delivered))} versus Carry36.</p>
    <p>Its packing wait changes from ${2*b.waitPack} s to ${2*c.waitPack} s versus Main37. Other stages may also change.</p>`;
}
const bounds=(a,b)=>`left:${100*a/last}%;width:${100*(b-a)/last}%`;
function drawStation(){
  const story=db.stories[example];
  $("case").textContent=example?"972037 · Layout 3 · Burst · No outage":"974517 · Layout 5 · Burst · Outage";
  $("example1").setAttribute("aria-pressed",String(!example));
  $("example2").setAttribute("aria-pressed",String(!!example));
  $("focus").replaceChildren(...(example?[164,187]:[13,43]).map(i=>choice("#"+i,()=>selectStory(example,i),selected===i)));
  $("job").value=selected;
  lanes=story.map(s=>{
    const job=s.jobs[selected-1];
    const jobs=s.jobs.filter(j=>j.pack===job.pack).sort((a,b)=>a.startPack-b.startPack);
    return {name:s.name,job,jobs};
  });
  starts=[...new Set(lanes.flatMap(l=>l.jobs.map(j=>j.startPack)))].sort((a,b)=>a-b);
  last=25*Math.ceil(Math.max(...story.map(s=>s.end))/50);
  $("clock").max=last*2;
  $("scale").innerHTML=Array.from({length:6},(_,k)=>`<span>${k*last*2/5} s</span>`).join("");
  $("orderTitle").textContent=`#${selected} · ${lanes[0].job.urgent?'Urgent':'Ordinary'} · Packing wait`;
  $("lanes").innerHTML=lanes.map(({name,job,jobs})=>{
    const spans=jobs.map(j=>{
      const label=`${name} · #${j.order}, robot ${j.robot}, starts at ${2*j.startPack} s`;
      return `<button data-at="${j.startPack}" aria-label="${label}" title="${label}" class="${j.order===selected?'target':''}" style="${bounds(j.startPack,j.startBelt)}">${j.order}</button>`;
    }).join("");
    const halt=!example&&job.pack<=6?`<span class="halt" style="${bounds(72,112)}"></span>`:"";
    return `<div class="lane"><div class="row"><b>${name} · P${job.pack}</b><small>Arrive ${job.arrivePack*2} s · Start ${job.startPack*2} s</small><strong>${job.waitPack*2} s wait</strong></div>
    <div class="rail">${spans}${halt}<span class="held" style="${bounds(job.arrivePack,job.startPack)}"></span>
    <i class="arrival" style="left:${100*job.arrivePack/last}%"></i><i class="pin"></i></div></div>`;
  }).join("");
  $("lanes").querySelectorAll("button").forEach(el=>el.onclick=()=>jump(+el.dataset.at));
  const marks=example||![13,43].includes(selected)?[
    ["First arrival",Math.min(...lanes.map(l=>l.job.arrivePack))],
    ["First service",Math.min(...lanes.map(l=>l.job.startPack))],
    ["Last exit",Math.max(...lanes.map(l=>l.job.delivered))]]:
    [["Opening",41],["Outage",72],["Restart",112],["Main37 serves #13",224]];
  $("jumps").replaceChildren(...marks.map(([text,t])=>choice(`${text} · ${2*t} s`,()=>jump(t))));
  $("decision").innerHTML=decision();
  $("journey").textContent=`Order #${selected} · From release to exit`;
  $("ledger").innerHTML=`<thead><tr><th>Policy</th><th>Robot</th><th>Release</th><th>Dispatch</th><th>QC wait</th><th>Pack</th><th>Arrival</th><th>Wait</th><th>Start</th><th>Belt</th><th>Exit</th></tr></thead><tbody>`+
    lanes.map(({name,job:j})=>`<tr><td>${name}</td><td>R${j.robot}</td><td>${j.release*2}</td><td>${j.dispatch*2}</td><td>${j.waitQC*2}</td><td>P${j.pack}</td><td>${j.arrivePack*2}</td><td>${j.waitPack*2}</td><td>${j.startPack*2}</td><td>${j.startBelt*2}</td><td>${j.delivered*2}</td></tr>`).join("")+"</tbody>";
  const log=lanes.flatMap(({name,jobs})=>jobs.map(j=>({name,j}))).sort((a,b)=>a.j.startPack-b.j.startPack);
  $("eventTable").innerHTML=`<thead><tr><th>Start (s)</th><th>Policy</th><th>Pack</th><th>Order</th><th>Robot</th><th>Wait (s)</th><th>Outage (s)</th></tr></thead><tbody>`+
    log.map(({name,j})=>`<tr class="${j.order===selected?'current':''}"><td><button data-at="${j.startPack}">${2*j.startPack}</button></td><td>${name}</td><td>P${j.pack}</td><td>#${j.order}</td><td>R${j.robot}</td><td>${2*j.waitPack}</td><td>${2*(j.startBelt-j.startPack-11)}</td></tr>`).join("")+"</tbody>";
  $("eventTable").querySelectorAll("button").forEach(el=>el.onclick=()=>{jump(+el.dataset.at);$("station").scrollIntoView()});
  $("evidence").innerHTML=db.nativeOnly?
    `<p>GNU Octave ran the MATLAB simulation code for the V38 traces. The native traces agree with the compiled exit ledger. This preview excludes the Simulink checks.</p>`+
    story.map(s=>`<p><a href="${s.path}">${s.name} · V${s.version} trace</a></p>`).join(""):
    `<p>GNU Octave ran the MATLAB simulation code for the V38 traces. The order records agree with the reopened Simulink exports and the compiled exit ledger. ${
    example?"Carry36 and Main37 reuse V37 host records covering assignments and exits. Their intermediate timings come from the archived native traces.":"The V38 host order exports include all stage times."}
    Each active packing operation needs 22 s. An outage freezes service on stations 1–6 from 144 s until 224 s in the first example. Loaded travel to inspection also pauses from 84 s to 100 s.</p>`+
    story.map(s=>`<p><b>${s.name} · V${s.version}</b> · ${s.samples} samples · ${s.steps} review steps<br><a href="${s.path}">Trace</a><a href="${s.stem}.json">Host report</a><a href="${s.stem}_orders.csv">Orders</a></p>`).join("");
  jump(!example&&[13,43].includes(selected)?41:Math.min(...lanes.map(l=>l.job.startPack)));
}
function selectStory(story,id){
  example=story;selected=id;drawStation();
  $("window").value=example?"972037":"974517";
  $("layout").value=example?"3":"5";$("arrival").value="1";
  inspected=selected;buildCells();
}
$("example1").onclick=()=>selectStory(0,13);
$("example2").onclick=()=>selectStory(1,164);
$("job").innerHTML=options(orders);
$("job").onchange=e=>selectStory(example,+e.target.value);

let inspected=13,rows=[],diffs=[],model=2,control=1;
$("layout").innerHTML=options([1,2,3,4,5,6,7,8]);
$("inspect").innerHTML=options(orders);
$("policy").innerHTML=$("control").innerHTML=options(db.models);
$("policy").value="Main38";$("control").value="Main37";
const key=()=>[$("window").value,$("layout").value,$("arrival").value].join("-");
const desc=i=>`#${i+1} · ${rows[i][1]?"Urgent":"Ordinary"} · ${when(diffs[i])}`;
function inspect(id){
  inspected=id;
  const i=id-1,r=rows[i];
  $("inspect").value=id;
  $("delta").innerHTML=`${r[1]?"Urgent":"Ordinary"} · ${signed(diffs[i])} s`;
  $("every").innerHTML="<thead><tr><th>Policy</th><th>Exit (s)</th><th>Latency (s)</th><th>Δ exit (s)</th></tr></thead><tbody>"+
    db.models.map((m,k)=>`<tr class="${model===k?'current':''}"><td>${m}</td><td>${r[k+2]}</td><td>${r[k+2]-r[0]}</td><td>${k===control?'Reference':signed(r[k+2]-r[control+2])}</td></tr>`).join("")+"</tbody>";
  Array.from($("cells").children).forEach((el,k)=>{
    el.setAttribute("aria-current",String(k===i));el.tabIndex=k===i?0:-1;
  });
  hint();
  const story=["974517-5-1","972037-3-1"].indexOf(key());
  const final=k=>Math.max(...rows.map(r=>r[2+k]));
  $("shifts").innerHTML=`<div class="row"><span>Last exit · <b>${db.models[control]} ${final(control)} s</b> → <b>${db.models[model]} ${final(model)} s</b></span></div>`;
  if(story>=0){
    $("shifts").firstElementChild.append(choice(`Open #${id} in the three-policy replay ↑`,()=>{
      selectStory(story,id);$("station").scrollIntoView();
    }));
  }else $("shifts").firstElementChild.insertAdjacentHTML("beforeend","<small>Exit times only. Station replay is available for two featured scenarios.</small>");
}
function hint(){
  $("hint").textContent="Order IDs increase from left to right. Circles mark urgent orders. Select a cell or use the arrow keys.";
}
function buildCells(){
  model=db.models.indexOf($("policy").value);control=db.models.indexOf($("control").value);
  rows=db.cases[key()];
  diffs=rows.map(r=>r[model+2]-r[control+2]);
  const first=Math.min(...diffs),last=Math.max(...diffs),peak=Math.max(1,-first,last);
  const early=diffs.filter(x=>x<0).length,late=diffs.filter(x=>x>0).length;
  $("stats").innerHTML=`<b class="good">${early} earlier</b><span>${192-early-late} tied</span><b class="late">${late} later</b>`;
  const map=$("cells");map.replaceChildren();
  diffs.forEach((n,i)=>{
    const cell=choice("",()=>inspect(i+1));
    cell.title=desc(i);cell.setAttribute("aria-label",desc(i));
    cell.className=rows[i][1]?"urgent":"";
    cell.style.backgroundColor=n===0?"#456071":`rgba(${n<0?"100,237,197":"255,158,133"},${.41+.59*Math.sqrt(Math.abs(n)/peak)})`;
    cell.onmouseenter=cell.onfocus=()=>$("hint").textContent=desc(i);
    cell.onmouseleave=cell.onblur=hint;
    cell.onkeydown=e=>{
      const size=getComputedStyle(map).gridTemplateColumns.split(" ").length;
      const step={ArrowLeft:-1,ArrowRight:1,ArrowUp:-size,ArrowDown:size}[e.key];
      if(!step)return;
      e.preventDefault();const next=Math.min(191,Math.max(0,i+step));
      inspect(next+1);map.children[next].focus();
    };
    map.append(cell);
  });
  const extremes=[];
  for(const v of [first,last]){
    const id=diffs.indexOf(v)+1;
    if(v)extremes.push(choice(`#${id} · ${when(v)}`,()=>inspect(id)));
  }
  $("picks").replaceChildren(...extremes);
  inspect(inspected);
}
for(const id of ["window","layout","arrival","policy","control"])$(id).onchange=()=>{
  if($("policy").value===$("control").value){
    if(id==="policy")$("control").value=db.models[model];
    else $("policy").value=db.models[control];
  }
  buildCells();
};
$("inspect").onchange=e=>inspect(+e.target.value);

const patterns=["Natural arrivals","Changed bursts"];
const measures=["Exits / 100 ticks","Wh / order","Urgent mean (s)","Ordinary P95 (s)","Ordinary P99 (s)","Ordinary max (s)","Review steps"];
const precision=[3,4,3,3,3,3,2];
function benchmark(){
  const ref=$("ref").value;
  const total=(pair,metric)=>db.results.reduce((n,r)=>n+r.counts[pair][metric],0);
  const direct="Main38"+ref;
  $("charts").innerHTML=db.results.map((r,i)=>{
    const a=r.means[ref],b=r.means.Main38,c=r.counts[direct],v=r.variation[ref];
    return `<div><div class="row"><h3>${patterns[i]}</h3><small>${comma(r.runs)} cases · ${r.days} dates</small></div>
    <div class="scroll"><table aria-label="${patterns[i]}"><thead><tr><th>Measure</th><th>${ref}</th><th>Main38</th><th>Change</th></tr></thead><tbody>
    ${measures.map((m,k)=>`<tr><td>${m}</td><td>${raw(a[k],precision[k])}</td><td>${raw(b[k],precision[k])}</td><td>${signed(b[k]-a[k],precision[k],k===0)}</td></tr>`).join("")}
    </tbody></table></div>
    <small>Throughput ${signed(100*(b[0]/a[0]-1),3,true)}% · Energy ${signed(100*(b[1]/a[1]-1),3)}%</small>
    <small>95% interval for throughput change across resampled months · ${v.lo.toFixed(3)}% to ${v.hi.toFixed(3)}%.${v.lo<=0&&v.hi>=0?" This includes zero.":""}
    ${v.lost.length?"Throughput fell on "+(v.lost.length===1?"layout ":"layouts ")+v.lost.join(", ")+".":"No layout lost throughput on average."}</small>
    <small>Largest extra wait for one order versus ${ref} · <b>${c.worst_s} s</b></small></div>`;
  }).join("");
  const [n,now,then]=db.times[ref];
  $("alerts").innerHTML=`<h3>Fixing one long wait does not set a universal limit</h3>
    <p>Against ${ref}, Main38 improved throughput, energy and urgent mean together in <b>${comma(total(direct,"win_three"))}</b> scenarios.
    At least one of six outcomes worsened in <b>${comma(total(direct,"any_loss"))}</b>. These counts can overlap. Main38 shipped <b>${comma(total(direct,"late"))}</b> order instances later, including <b>${comma(total(direct,"late_urgent"))}</b> urgent instances.</p>
    <p>Using Carry36 as a common reference, delays over 240 s occurred <b>${comma(total("Main37Carry36","orders_gt_240s"))}</b> times with Main37 and <b>${comma(total("Main38Carry36","orders_gt_240s"))}</b> times with Main38. These pooled counts can involve different customers.</p>
    <p>Across ${n} timed test cases, each compiled episode averaged <b>${now.toFixed(1)} µs</b> with Main38 and <b>${then.toFixed(1)} µs</b> with ${ref}. This single-thread sample includes both plant and controller. Main38 skips simulated reviews, but still computes assignments and station priorities.</p>`;
}
$("allMeans").innerHTML=db.results.map((r,i)=>`<h3>${patterns[i]}</h3><div class="scroll"><table><thead><tr><th>Policy</th>${measures.map(m=>`<th>${m}</th>`).join("")}</tr></thead>
<tbody>${db.models.map(m=>`<tr class="${m==='Main38'?'current':''}"><td>${m}</td>${r.means[m].map((v,k)=>`<td>${raw(v,precision[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`).join("");
$("ref").onchange=benchmark;
selectStory(0,13);benchmark();
</script>
</body>
</html>
"""


def render(native_only=False):
    payload = json.dumps(collect(native_only), ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    status = '<div class="tag">PREVIEW · Native traces only · Simulink checks omitted</div>'
    page = TEMPLATE.replace("__STATUS__", status if native_only else "")
    return page.replace("__PAYLOAD__", payload.replace("<", r"\u003c")).encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the standalone HTML file")
    parser.add_argument("--native-only", action="store_true",
                        help="build or check a marked preview without the Simulink exports")
    args = parser.parse_args()
    content = render(args.native_only)
    if args.write:
        PAGE.write_bytes(content)
    if not PAGE.is_file() or PAGE.read_bytes() != content:
        raise SystemExit("Replay38.html differs from the exports. Rebuild with --write.")
    print("PREVIEW ONLY." if args.native_only else "HOST PASS.",
          "Six QC and packing histories, 32 order ledgers and test summaries match Replay38.html.")
