"""Build or verify the offline AisleLab replay with Python 3.10+."""
import argparse
import csv
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "Replay37.html"
REFS = ("Carry36", "Fixed35")
MEASURES = ("rate", "wh", "rush_s", "p95_s", "p99_s", "maximum_s", "steps")
CLOCK = "release tick arriveQC startQC arrivePack startPack delivered".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def trace(seed, layout, pulse, name):
    native = name == "FixedCap37"
    path = f"matlab/{'contrast' if native else 'traces'}/{seed}_{name}.json"
    d = read(path)
    require([d[k] for k in ("seed", "layout", "pulse", "method", "fleet", "tickSeconds")]
            == [seed, layout, pulse, name, 128, 2], path)
    require(d["outages"] == (seed == 972073), path)
    jobs, stats = d["jobs"], d["stats"]
    require([j["job"] for j in jobs] == list(range(1, 193)), path)
    require(max(j["delivered"] for j in jobs) == stats["finish"], path)
    require(stats["steps"] <= stats["stepLimit"] == 800, path)
    require(stats["branches"] <= stats["branchLimit"] == 4, path)
    packed = []
    for j in jobs:
        times = [2 * j[k] for k in CLOCK]
        require(times == sorted(times), f"{path} order {j['job']}")
        packed.append(dict(robot=j["robot"], urgent=j["urgent"], pack=j["pack"],
                           qc=j["qc"], times=times))
    out = dict(jobs=packed, trace=path, steps=stats["steps"], end=stats["finish"] * 2,
               reviews=stats["reviews"], limit=2 * stats["limitTicks"])
    if not native:
        stem = f"host/Aisle37_{name}_L{layout}_N128_S{seed}_P{pulse}"
        summary = read(stem + ".json")
        host = summary["host"]
        require(host["engine"] == "Simulink" and host["reopened"] and
                host["matchedStates"] and host["matchedCache"] and host["matchedDiagnostics"]
                and host["maxActionError"] == host["maxKpiError"] == 0, stem)
        expected = "order release urgent dispatch robot qc pack delivered".split()
        for j, row in zip(jobs, rows(stem + "_orders.csv"), strict=True):
            require([int(row[k]) for k in expected] ==
                    [j[k] for k in "job release urgent tick robot qc pack delivered".split()],
                    f"{stem} order {j['job']}")
        # MATLAB encodes a scalar struct as an object rather than a length-one array.
        records = summary["events"]
        if isinstance(records, dict):
            records = [records]
        events = [e for e in records if e["review"]]
        require(len(events) == stats["reviews"] and
                sum(e["aSteps"] + e["bSteps"] for e in events) == stats["steps"], stem)
        out.update(report=stem + ".json", samples=host["samples"])
        if name == "Main37":
            require(stats["overrides"] == int(seed == 972073), stem)
            if seed == 972073:
                out["gate"] = events[2]
    return out


def collect():
    first = {k: trace(972037, 3, 1, k) for k in (*REFS, "Main37")}
    second = {k: trace(972073, 5, 0, k) for k in ("FixedCap37", "Main37")}
    for history in (first, second):
        for ref, v in history.items():
            deltas = []
            for m, b in zip(history["Main37"]["jobs"], v["jobs"], strict=True):
                require((m["urgent"], m["times"][0]) == (b["urgent"], b["times"][0]), ref)
                deltas.append(m["times"][-1] - b["times"][-1])
            if ref in REFS:
                require((deltas[163], deltas[186], deltas.count(0)) == (-60, 122, 26), ref)
                m164, m187 = (first["Main37"]["jobs"][k-1] for k in (164, 187))
                b164, b187 = (v["jobs"][k-1] for k in (164, 187))
                require(m164["urgent"] and not m187["urgent"] and
                        first["Main37"]["reviews"] == 1 and
                        m164["times"][:2] == b164["times"][:2] == [104, 104] and
                        m164["times"][4:6] == [198, 206] and
                        b164["times"][4:6] == [196, 266] and
                        m187["times"][1:3] == [212, 284] and
                        b187["times"][1:3] == [132, 162] and
                        all(j["times"][4] == j["times"][5] for j in (m187, b187)), ref)
            if ref == "FixedCap37":
                g = second["Main37"]["gate"]
                gained = -sum(min(0, n) for n in deltas)
                lost = sum(max(0, n) for n in deltas)
                require((gained, lost, max(deltas), deltas[144], g["tick"]) ==
                        (86, 56, 22, 22, 128), ref)
                require(sum(n < 0 for n in deltas) == sum(n > 0 for n in deltas) == 4
                        and 2 * g["earlierTicks"] == gained and 2 * g["laterTicks"] == lost
                        and g["finishGain"] == 4, ref)
                require(second["Main37"]["steps"] == v["steps"] == 497 and
                        v["end"] - second["Main37"]["end"] == 8 and
                        v["limit"] == 10 and second["Main37"]["limit"] == 24 and
                        g["limitTicks"] == min(12, 2 * g["finishGain"] + g["earlierTicks"] // 8)
                        and g["takeA"] and g["maxUrgentDelay"] == 0 and
                        all(not n for n, j in zip(deltas, v["jobs"]) if j["urgent"]), ref)

    def test(file):
        return [r for r in rows("analysis/" + file + "37.csv")
                if r["scope"] == "test" and r["fleet"] == "128"]

    metrics, pairs = test("metrics"), test("paired")
    total = []
    for pulse, runs in enumerate([20219, 16328]):
        def get(table, model, ref=None):
            found, = [r for r in table if r["pulse"] == str(pulse)
                      and r["model"] == model and r.get("reference") == ref]
            require(int(found["runs"]) == runs, model)
            return found
        data = {}
        for name in ("Main37", *REFS):
            m = get(metrics, name)
            data[name] = [float(m[k]) for k in MEASURES]
        for ref in REFS:
            p = get(pairs, "Main37", ref)
            require(all(isclose(a-b, float(p["delta_"+k]), abs_tol=1e-8)
                        for a, b, k in zip(data["Main37"], data[ref], MEASURES)), ref)
            data[ref + "Counts"] = [int(p[k]) for k in
                                    ("all_three_won", "any_regression", "more_steps")]
        total.append(dict(data, days=int(get(metrics, "Main37")["days"]), runs=runs))
    return dict(cases=[first, second], results=total)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AisleLab 37 · Which orders waited longer?</title>
<style>
:root{color-scheme:dark;--bg:#061622;--card:#0d2535;--line:#294555;--text:#f4f7f6;--muted:#b1c6d0;--green:#6ce7bd;--blue:#8fd3ff;--amber:#ffd47e;--red:#ff9a84}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.45 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1180px,94%);margin:auto;padding:20px 0 48px}
h1,h2,p{margin:0}h1{font-size:clamp(29px,4.2vw,50px);line-height:1.11;letter-spacing:-.04em;margin:22px 0 8px}
h2{font-size:21px;line-height:1.23;letter-spacing:-.02em}p,small{color:var(--muted)}b,strong{color:var(--text)}
a{color:var(--blue);text-underline-offset:4px}a:hover{color:var(--green)}
.row,header,.controls{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.row,header{justify-content:space-between}
header{padding-bottom:15px;border-bottom:1px solid var(--line);font-size:14px}header b{font-size:21px;letter-spacing:-.03em}
.logo,.good{color:var(--green)}.bad{color:var(--red)}
.tag,.number{font:600 12px/1.5 Consolas,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--blue)}
button,select,input{font:inherit;cursor:pointer;accent-color:var(--green)}
button,select{background:#091b28;color:var(--text);font-size:15px;font-weight:600;border:1px solid #476073;padding:9px 13px;border-radius:9px}
button:hover,select:hover{border-color:var(--green)}
button[aria-pressed=true]{background:var(--green);color:#052123;border-color:var(--green)}
:focus-visible{outline:3px solid var(--amber);outline-offset:3px}
#tabs{margin:19px 0 12px}#tabs button{padding:11px 17px}
.grid{display:grid;grid-template-columns:1.55fr 1fr;gap:15px}
article,.section{min-width:0;padding:22px;background:var(--card);border:1px solid var(--line);border-radius:16px}
article+article{background:#102c3b}
label{font-size:14px;color:var(--muted)}label select{display:block;margin-top:4px}
label:first-child{flex:1}select{max-width:100%;width:100%}
#focus{margin:12px 0 15px}#focus button{font-size:14px;padding:6px 11px}
#result{font-size:clamp(26px,3vw,37px);letter-spacing:-.04em;line-height:1.15}
#source{color:var(--muted);font-size:14px;margin-top:6px}
#lanes{margin:20px 0 0}
.lane{margin-top:10px}.lane b{font-size:16px}.lane small{font-size:14px}
.strip{height:24px;background:#051722;border-radius:6px;position:relative;margin-top:6px}
.track{height:100%;border-radius:6px;display:flex;overflow:hidden}
.marker{position:absolute;top:-3px;height:30px;width:2px;pointer-events:none;background:white;box-shadow:0 0 3px #061725}
.track span{height:100%;box-shadow:inset -1px 0 #06172560}
#clock{margin:8px 0 12px}input{width:100%;margin:0;height:20px}
#play{padding:5px 12px;min-width:76px}
#stage{font-size:14px;text-align:right;flex:1}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:right}
th,td{border-bottom:1px solid var(--line);padding:6px 2px}
th{color:var(--muted);font-weight:600}
th:first-child,td:first-child{text-align:left}
td:first-child{color:#d4e1e7}
.dot{display:inline-block;height:10px;width:10px;border-radius:2px;margin-right:8px}
#explain p{font-size:15px;margin-top:8px}
#explain h2{font-size:23px;margin:9px 0}
#explain{padding-bottom:16px;border-bottom:1px solid var(--line)}
#allhead{margin:16px 0 10px}
#map{display:grid;grid-template-columns:repeat(24,1fr);gap:3px}
#map button{padding:0;border-radius:3px;aspect-ratio:1;width:100%;border:0;min-width:0}
#map button[aria-current=true],#map button:hover{outline:2px solid white;outline-offset:1px;z-index:1}
#map .rush{box-shadow:inset 0 0 0 2px #04131e;border-radius:50%}
#hint{font-size:14px;margin-top:10px;min-height:2.9em}
#counts{font-size:14px;gap:4px;margin:0 0 10px}
#run{margin-top:11px}
details{margin:15px 0;font-size:15px;color:var(--muted)}
summary{cursor:pointer;color:var(--blue);font-weight:600}
details p{margin:9px 0}details a{margin-right:12px;display:inline-block}
.section{margin-top:14px}.section h2{font-size:27px;margin:4px 0 8px}
#results{scroll-margin-top:12px}
#metrics{margin:16px 0;grid-template-columns:1fr 1fr;gap:25px}
#metrics h2{font-size:19px}#metrics table{margin:10px 0}
#metrics small{display:block;font-size:14px}
footer{padding-top:10px;border-top:1px solid var(--line);font-size:14px;color:var(--muted)}
@media(max-width:940px){.grid,#metrics{grid-template-columns:1fr}article,.section{padding:18px}#map{gap:5px}#map button{max-height:30px}}
@media(max-width:600px){header .tag{display:none}main{width:95%;padding-top:12px}article,.section{padding:13px}#tabs{gap:6px}#tabs button{padding:8px;font-size:14px;flex:1}#map{grid-template-columns:repeat(16,1fr);gap:4px}#stage{text-align:left;flex-basis:100%}#focus{gap:6px}#focus button{font-size:13px;padding:7px}th,td{font-size:12px}.lane small{font-size:12px}label:first-child{min-width:135px}select{font-size:14px;padding:8px}.dot{margin-right:5px}.section h2{font-size:23px}}
</style>
</head>
<body><main>
<header><b><span class="logo">▥</span> AisleLab <span class="logo">37</span></b><span class="tag">128 robots · 192 orders · 2 seconds per tick</span><a href="#results">Results across 36,547 test cases ↓</a></header>
<h1>Who waits when the fleet gets faster?</h1>
<p>Compare the same order under two dispatchers. Each example comes from the development set.</p>
<div id="tabs" class="controls" role="group" aria-label="Example">
<button id="early">01 &nbsp; Earlier dispatch</button><button id="late">02 &nbsp; Third review</button>
</div>
<div class="grid">
<article>
<div class="row">
<label>Follow an order<select id="job"></select></label>
<label>Compare Main37 with<select id="ref"></select></label>
</div>
<div id="focus" class="controls"></div>
<h2 id="result" aria-live="polite"></h2><div id="source"></div>
<div id="lanes"></div>
<div id="clock">
<input type="range" id="seek" min="0" step="2" value="0" aria-label="Seconds since order release">
<div class="row"><button id="play">▶ Play</button><b id="elapsed"></b><span id="stage"></span></div>
</div>
<table id="parts" aria-label="Stage duration in seconds"></table>
</article>
<article>
<div id="explain"></div>
<div class="row" id="allhead"><h2>All 192 orders</h2><small>In ID order</small></div>
<div class="row" id="counts"></div>
<div id="map" role="group" aria-label="Order changes. Arrow keys move between orders."></div>
<p id="hint"></p>
<table id="run" aria-label="Episode comparison"></table>
</article>
</div>
<details><summary>Evidence for this example</summary><div id="proof"></div></details>
<section class="section" id="results">
<div class="row">
<div><span class="tag">Evaluation · 8 layouts · 128 robots</span><h2>Outside the development set</h2></div>
<div class="controls"><label>Compare Main37 with<select id="bench"><option>Carry36</option><option>Fixed35</option></select></label></div>
</div>
<p>Each date has equal weight. Changes show Main37 minus the reference. Higher throughput and lower energy, latency and work are favorable.</p>
<div class="grid" id="metrics"></div>
<p id="summary"></p>
<details id="limits"><summary>How to read the results and their limits</summary>
<p>These are paired runs of the compiled simulator. A natural release preserves the simulated order schedule. A burst holds releases from ticks 8 through 51 until tick 52. Identical burst copies are excluded. The development set covers date IDs 1–120 on layouts 1–5. The table uses all other combinations.</p>
<p>Throughput counts exits per 100 ticks. Energy includes the fleet return. Each scenario has its own ordinary latency percentiles. These are averaged within dates and then across dates. A favorable mean can conceal individual losses. The six service measures exclude branch steps.</p>
<p>Each episode permits four branches and 800 simulated steps. Realized work may differ. Fewer steps do not establish lower wall time. The tighter retrospective test uses the smaller realized budget of the two baselines and requires their results in advance.</p>
<p>The inputs are transformed sales lines from one retailer. Priority, travel, service and equipment interruptions are simulated. These results cannot establish physical safety or performance at another site.</p>
</details>
<div class="controls"><a href="analysis/README.md">Methods &amp; limits</a><a href="analysis/metrics37.csv">Day means</a><a href="analysis/paired37.csv">Paired counts</a><a href="analysis/runtime.md">Runtime study</a></div>
</section>
<details><summary>Reproduce the replay</summary><p>Run <code>python -B v37/build_replay37.py</code> from the repository root to compare this page with the saved jobs, host exports and analysis tables. Pass <code>--write</code> to rebuild. All interactive views use embedded data. Source links open local files in the extracted repository.</p></details>
<footer class="row"><span>Warehouse Robotics Simulation · Offline replay</span><a href="../NOTICES.md">Data and attribution</a></footer>
<noscript>Enable JavaScript for the order comparison or open the linked tables.</noscript>
</main>
<script>
"use strict";
const db = __DATA__;
const byId=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString("en-US");
const stages=["Await dispatch","Pickup to QC","QC queue","Inspect & move","Packing queue","Pack & ship"];
const colors=["#a4afc8","#63b9f2","#ffa88b","#71dce1","#ffd47e","#6ce7bd"];
const labels=["Awaiting dispatch","Collecting","In QC queue","Inspecting / moving","In packing queue","Packing / shipping","Shipped"];
const duration=j=>j.times.slice(1).map((x,i)=>x-j.times[i]);
const exit=j=>j.times[6];
const change=(x,d=0,high=false)=>`<span class="${x===0?'':(high?x>0:x<0)?'good':'bad'}">${x>0?'+':x<0?'−':''}${Math.abs(x).toFixed(d)}</span>`;
const countLabel=n=>n===0?"same exit":`${Math.abs(n)} s ${n<0?'earlier':'later'}`;
const head=(title,ref,last="Change")=>`<thead><tr><th>${title}</th><th>${ref}</th><th>Main37</th><th>${last}</th></tr></thead>`;
const line=(label,a,b,precision=0,high=false)=>`<tr><td>${label}</td><td>${a.toFixed(precision)}</td><td>${b.toFixed(precision)}</td><td>${change(b-a,precision,high)}</td></tr>`;
let example=0, selected=164, reference="Carry36", elapsed=0, timer=null;
let scenario, main, base, deltas, now;
const orderCaption=i=>`#${i+1} · ${main.jobs[i].urgent?"Urgent":"Ordinary"} · ${countLabel(deltas[i])}`;
function stopReplay(){
  clearInterval(timer); timer=null;
  byId("play").textContent="▶ Play";
}
function track(name,j,max){
  const total=exit(j)-j.times[0];
  const spans=duration(j).map((n,i)=>n?`<span style="width:${100*n/total}%;background:${colors[i]}" title="${stages[i]} · ${n} s"></span>`:"").join("");
  return `<div class="lane"><div class="row"><b>${name}</b><small>Robot ${j.robot} · QC ${j.qc} · Pack ${j.pack}</small><b>${total} s</b></div><div class="strip"><div class="track" style="width:${100*total/max}%">${spans}</div><i class="marker"></i></div></div>`;
}
function seek(s){
  elapsed=s;
  const slider=byId("seek"), frac=100*s/Number(slider.max);
  slider.value=s;
  document.querySelectorAll(".marker").forEach(el=>el.style.left=`calc(${frac}% - 1px)`);
  byId("elapsed").textContent=`+${s} s`;
  const state=j=>labels[j.times.slice(1).filter(t=>t<=j.times[0]+s).length];
  byId("stage").textContent=`${reference} · ${state(now[0])}  /  Main37 · ${state(now[1])}`;
}
byId("seek").oninput=e=>{stopReplay();seek(+e.target.value)};
byId("play").onclick=()=>{
  if(timer!==null){stopReplay();return}
  const max=Number(byId("seek").max);
  if(elapsed===max)seek(0);
  const start=performance.now(), t0=elapsed;
  byId("play").textContent="Ⅱ Pause";
  timer=setInterval(()=>{
    seek(Math.min(max,t0+2*Math.floor((performance.now()-start)*max/14000)));
    if(elapsed>=max)stopReplay();
  },32);
};
function explain(i){
  const heading=example?"972073 · Layout 5 · Natural · Outage":"972037 · Layout 3 · Burst · No outage";
  let title,text;
  if(example){
    title="A 22-second delay falls within the new limit";
    text=`At 256 s, the same proposal saves 86 s across four orders and costs 56 s across four others. The final exit advances 8 s. All urgent exits stay unchanged.`;
  }else if(selected===187){
    title="An ordinary order waits 122 seconds longer";
    text=`Dispatch comes 80 s later. Getting from dispatch to inspection takes another 42 s. Neither policy queues this order at packing.`;
  }else if(selected===164){
    title="The packing queue shrinks from 70 to 8 seconds";
    text=`Both robots take the job at release. Main37 reaches packing 2 s later but saves 62 s in the queue. The urgent order ships 60 s earlier.`;
  }else{
    const dif=duration(now[1]).map((x,k)=>x-duration(now[0])[k]);
    const peak=dif.reduce((best,x,k)=>Math.abs(x)>Math.abs(dif[best])?k:best,0);
    title=dif[peak]?`The largest change is at stage ${peak+1}`:"Stage durations match";
    text=dif[peak]?`${stages[peak]} takes ${Math.abs(dif[peak])} s ${dif[peak]<0?"less":"longer"} under Main37. The table adds up the six changes from release to exit.`:"Both dispatchers spend the same time on every stage of this order.";
  }
  const why=example?
    `<p><b>FixedCap37 rejects</b> the 22 s loss on #145 under its 10 s cap. <b>Main37 accepts</b> it under a 24 s cap. Both spend 497 branch steps.</p>
    <details><summary>Why 24 seconds?</summary><p>One tick lasts 2 s. The final exit advances 4 ticks and the total advance is 43 ticks. Twice 4 plus the integer part of 43 ÷ 8 gives 13. The rule caps this at 12 ticks, or 24 s. This protection applies only to the completed third proposal relative to its own default.</p></details>`:
    `<p><b>Earlier decisions matter.</b> Main37 makes one review and keeps its default. The third-review limit never applies in this shift.</p>`;
  byId("explain").innerHTML=`<span class="tag">${heading}</span><h2>${title}</h2><p>${text}</p>${why}`;
}
function showOrder(id){
  stopReplay();selected=id;
  const i=id-1,a=base.jobs[i],b=main.jobs[i],d=deltas[i];
  now=[a,b];
  byId("job").value=id;
  byId("result").innerHTML=`#${id} · <span class="${d===0?'':d<0?'good':'bad'}">${d===0?'Unchanged':countLabel(d)}</span>`;
  byId("source").textContent=`${b.urgent?"Urgent":"Ordinary"} · Released at ${b.times[0]} s · Bars start at release`;
  const max=Math.max(exit(a),exit(b))-a.times[0];
  byId("lanes").innerHTML=track(reference,a,max)+track("Main37",b,max);
  byId("seek").max=max;
  const x=duration(a),y=duration(b);
  byId("parts").innerHTML=head("Stage (s)",reference)+
    "<tbody>"+stages.map((s,k)=>line(`<i class="dot" style="background:${colors[k]}"></i>${s}`,x[k],y[k])).join("")+
    line("<b>Release to exit</b>",exit(a)-a.times[0],exit(b)-b.times[0])+"</tbody>";
  const stage=example?5:id===164?5:1;
  seek(Math.min(a.times[stage],b.times[stage])-a.times[0]);
  explain(i);
  byId("focus").querySelectorAll("button").forEach(el=>el.setAttribute("aria-pressed",String(+el.dataset.id===selected)));
  Array.from(byId("map").children).forEach((el,k)=>{
    el.setAttribute("aria-current",String(k===i)); el.tabIndex=k===i?0:-1;
  });
  resetHint();
}
function resetHint(){
  byId("hint").textContent="Choose a cell or use the arrows. Circles mark urgent orders. Brighter colors show larger changes.";
}
function buildMap(){
  const map=byId("map"), maximum=Math.max(1,...deltas.map(Math.abs));
  map.replaceChildren();
  deltas.forEach((value,i)=>{
    const cell=document.createElement("button"), text=orderCaption(i);
    cell.title=text;cell.setAttribute("aria-label",text);
    cell.className=main.jobs[i].urgent?"rush":"";
    const alpha=.42+.58*Math.sqrt(Math.abs(value)/maximum);
    cell.style.backgroundColor=value===0?"#456071":`rgba(${value<0?'108,231,189':'255,154,132'},${alpha})`;
    cell.onclick=()=>showOrder(i+1);
    cell.onmouseenter=cell.onfocus=()=>byId("hint").textContent=text;
    cell.onmouseleave=cell.onblur=resetHint;
    cell.onkeydown=e=>{
      const columns=getComputedStyle(map).gridTemplateColumns.split(" ").length;
      const stride={ArrowRight:1,ArrowLeft:-1,ArrowUp:-columns,ArrowDown:columns}[e.key];
      if(!stride)return;
      e.preventDefault();
      const next=Math.min(191,Math.max(0,i+stride));
      showOrder(next+1);map.children[next].focus();
    };
    map.append(cell);
  });
  const early=deltas.filter(v=>v<0).length, late=deltas.filter(v=>v>0).length;
  byId("counts").innerHTML=`<b class="good">${early} earlier</b><span>${192-early-late} tied</span><b class="bad">${late} later</b>`;
}
function buildScenario(){
  scenario=db.cases[example];base=scenario[reference];main=scenario.Main37;
  deltas=main.jobs.map((j,i)=>exit(j)-exit(base.jobs[i]));
  byId("early").setAttribute("aria-pressed",String(!example));
  byId("late").setAttribute("aria-pressed",String(!!example));
  const ref=byId("ref");
  ref.innerHTML=Object.keys(scenario).filter(k=>k!=="Main37").map(k=>`<option>${k}</option>`).join("");
  ref.value=reference;
  ref.disabled=!!example;
  byId("job").innerHTML=deltas.map((_,i)=>`<option value="${i+1}">${orderCaption(i)}</option>`).join("");
  byId("focus").replaceChildren();
  const evidence=document.createElement("small");
  evidence.textContent=example?"FixedCap37 · MATLAB only":"Both verified in Simulink";
  const ids=example?[145,81]:[164,187];
  for(const id of ids){
    const btn=document.createElement("button");
    btn.dataset.id=id;
    btn.textContent=`#${id} · ${countLabel(deltas[id-1])}`;
    btn.onclick=()=>showOrder(id);
    byId("focus").append(btn);
  }
  byId("focus").append(evidence);
  buildMap();
  byId("run").innerHTML=head("Shift",reference)+"<tbody>"+
    line("Last exit (s)",base.end,main.end)+
    line("Branch steps",base.steps,main.steps)+
    `<tr><td>Reviews</td><td>${base.reviews}</td><td>${main.reviews}</td><td>—</td></tr></tbody>`;
  byId("proof").innerHTML=`<p>Order stages come from MATLAB traces. For the reopened Simulink models the generator matches each dispatch, robot, station and exit to the exported order ledger. FixedCap37 is a MATLAB-only comparison.</p>`+
    Object.entries(scenario).map(([name,p])=>`<p><a href="${p.trace}">${name} · MATLAB trace</a>${p.report?`<a href="${p.report}">Reopened Simulink model · ${p.samples} samples</a>`:"No Simulink run"}</p>`).join("")+
    `<a href="matlab/README.md">Reproduction instructions</a>`;
  showOrder(selected);
}
byId("job").onchange=e=>showOrder(+e.target.value);
byId("ref").onchange=e=>{reference=e.target.value;buildScenario()};
byId("early").onclick=()=>{example=0;reference="Carry36";selected=164;buildScenario()};
byId("late").onclick=()=>{example=1;reference="FixedCap37";selected=145;buildScenario()};

function benchmark(){
  const ref=byId("bench").value, labels=["Exits / 100 ticks","Wh / order","Urgent mean (s)","Ordinary P95 (s)","Ordinary P99 (s)","Ordinary max (s)","Branch steps"];
  const totals=[0,0,0];
  byId("metrics").innerHTML=db.results.map((r,i)=>{
    const a=r[ref],b=r.Main37,c=r[ref+"Counts"];
    c.forEach((n,j)=>totals[j]+=n);
    return `<div><div class="row"><h2>${i?"Changed bursts":"Natural arrivals"}</h2><small>${fmt(r.runs)} cases · ${r.days} dates</small></div>
    <table aria-label="${i?"Burst":"Natural"} date-weighted metrics">${head("Measure",ref)}<tbody>${labels.map((l,k)=>line(l,a[k],b[k],[3,4,3,3,3,3,2][k],k===0)).join("")}</tbody></table>
    <small>Throughput ${change(100*(b[0]/a[0]-1),3,true)}% · Energy ${change(100*(b[1]/a[1]-1),3)}%</small></div>`;
  }).join("");
  byId("summary").innerHTML=`Against ${ref}, Main37 improved throughput, energy and urgent mean together in <b>${fmt(totals[0])}</b> cases. At least one of six measures worsened in <b>${fmt(totals[1])}</b>. These groups can overlap. Main37 spent more branch steps in <b>${fmt(totals[2])}</b> cases.`;
}
byId("bench").onchange=benchmark;
buildScenario();benchmark();
</script></body></html>
"""


def render():
    payload = json.dumps(collect(), ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return PAGE.replace("__DATA__", payload.replace("<", r"\u003c")).encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace the standalone HTML file")
    args = parser.parse_args()
    content = render()
    if args.write:
        TARGET.write_bytes(content)
    if not TARGET.is_file() or TARGET.read_bytes() != content:
        raise SystemExit("Replay37.html differs from the exports. Rebuild with --write.")
    print("PASS. 960 order records, four reopened host ledgers and paired test tables verified.")
