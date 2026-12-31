"""Build the self-contained replay from trace35 JSON, checking four Simulink runs."""
import argparse
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOGS = {974230: ('Neural35_974230.csv', 'Fixed35_974230.csv'),
        974958: ('simulink-kpis.csv', 'fixed35-kpis.csv')}
FIELDS = 'tick pending shipped capacity active qc packing minSocPct totalWh waitTicks lastExit'.split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def listify(item):
    return item if isinstance(item, list) else [item]


def check_case(trace, row, log):
    seed, method, stats = trace['seed'], trace['method'], trace['stats']
    jobs, ticks = trace['jobs'], trace['ticks']
    require(trace['pulse'] and not trace['outages'] and trace['tickSeconds'] == 2 and
            (trace['W'], trace['H'], trace['fleet'], trace['layout']) == (58, 34, 128, 8),
            f'{seed} {method} unexpected layout or operating mode')
    require(row['model'].endswith(f'_{method}_L8_N128_S{seed}_D0') and row['matchedStates']
            and row['maxKpiError'] == row['maxActionError'] == 0 and row['mode'] == 'normal'
            and row['reviews'] == stats['reviews'] and row['branchSteps'] == stats['steps']
            and len(jobs) == row['orders'] == 192 and len(ticks) == row['samples']
            and row['lastDelivery'] == stats['finish'] and stats['clear'] == row['finalTick']
            and math.isclose(stats['wh'], row['WhPerOrder'], abs_tol=1e-10),
            f'{log.name} host report mismatch')
    for i, j in enumerate(jobs, 1):
        require(j['job'] == i and 1 <= j['robot'] <= 128 and
                1 <= j['qc'] <= 24 and 1 <= j['pack'] <= 24 and
                j['release'] <= j['tick'] < j['arrivePick'] < j['arriveQC'] <= j['startQC']
                < j['arrivePack'] <= j['startPack'] < j['startBelt'] == j['delivered']-8 and
                j['distance'] == [j['arrivePick']-j['tick'], j['arriveQC']-j['arrivePick']-4,
                                  j['arrivePack']-j['startQC']-8, j['returned']-j['startBelt']],
                f'{log.name} invalid order {i}')
    with log.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.reader(stream))
    if rows[0] == FIELDS:
        rows = rows[1:]
    require(len(rows) == len(ticks), f'{log.name} row count mismatch')
    for t, (sample, values) in enumerate(zip(ticks, rows)):
        require(sample['tick'] == t and len(values) == len(FIELDS)
                and all(abs(float(v) - sample[k]) < 1e-9 for k, v in zip(FIELDS, values)),
                f'{log.name} KPI mismatch at {t}')
        census = [sum(j['release'] <= t <= j['tick'] for j in jobs),
                  sum(j['delivered'] <= t for j in jobs),
                  sum(j['tick'] < t < j['returned'] for j in jobs),
                  sum(0 < t-j['startQC'] < 8 for j in jobs),
                  sum(0 < t-j['startPack'] < 11 for j in jobs)]
        require(census == [sample[k] for k in ('pending', 'shipped', 'active', 'qc', 'packing')],
                f'{log.name} event count mismatch at {t}')
    ordinary = sorted(j['delivered']-j['release'] for j in jobs if not j['urgent'])
    require(all(ordinary[math.ceil(p*len(ordinary))-1] == stats[key]
                for key, p in [('ordinary', .95), ('p99', .99), ('maximum', 1)]),
            f'{log.name} percentile mismatch')
    print(f'{seed} {method} passed {len(ticks)} x 11 reference checks and order census')


def load_cases(folder, evidence):
    report = json.loads((evidence / 'validation35.json').read_text(encoding='utf-8-sig'))
    cases = {}
    for seed, names in LOGS.items():
        pair = {}
        for method, name in zip(('Neural35', 'Fixed35'), names):
            file = folder / f'{seed}_{method}.json'
            data = json.loads(file.read_text(encoding='utf-8-sig'))
            require((data['method'], data['seed']) == (method, seed), f'Mismatched input {file}')
            rows = [r for r in report if r['policy'] == method and f'_S{seed}_' in r['model']]
            require(len(rows) == 1, f'Expected one report for {seed} {method}')
            check_case(data, rows[0], evidence / name)
            data['overrideTicks'] = listify(data['overrideTicks'])
            pair[method] = data
        a, b = pair.values()
        require(all(a[k] == b[k] for k in ('home', 'pick', 'q', 'b', 'walls')),
                'Map mismatch')
        changes = {j['job']: (k['delivered']-j['delivered'])*2
                   for j, k in zip(a['jobs'], b['jobs']) if k['delivered'] != j['delivered']}
        expected = {128: 18, 156: -10, 178: -2, 185: -10, 190: 10, 192: -60}
        require(changes == (expected if seed == 974230 else {}), 'Delivery times changed')
        if seed == 974230:
            require(b['overrideTicks'] == [116] and b['jobs'][184]['robot'] == 94
                    and a['jobs'][191]['robot'] == 94 and b['jobs'][191]['robot'] == 112
                    and a['jobs'][191]['distance'][0] == 47 and b['jobs'][191]['distance'][0] == 8,
                    'Order 192 no longer matches the case study')
        else:
            require(a['jobs'] == b['jobs'] and b['stats']['steps'] == 626, 'Expected a tie')
        cases[seed] = pair
    return cases


PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>AisleLab · Dispatch replay</title>
<style>
:root{color-scheme:dark;--bg:#071827;--panel:#0b2234;--mint:#58e2b7;--amber:#ffbd59;--ice:#90c5ff;--muted:#aec4d5;--line:#264255;--ink:#f3f8fa}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 76% 11%,#0b2b3b,transparent 57%),var(--bg);color:var(--ink);font:15px/1.45 "Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1220px;padding:0 28px;margin:auto}
header,.row,.choice,.logo,.transport,.tags,.legend,.numbers,.jobs,.picker{display:flex;align-items:center;gap:12px}
header,.row{justify-content:space-between}
header{padding:18px 0;border-bottom:1px solid var(--line)}
.logo{font-size:21px;font-weight:700;letter-spacing:-.8px;gap:9px}
.logo span{font-size:13px;letter-spacing:0;color:var(--muted);font-weight:500;border-left:1px solid var(--line);padding-left:12px;margin-left:5px}
h1,h2,p{margin:0}
h1{font-size:clamp(26px,3vw,39px);line-height:1.12;letter-spacing:-1.2px}
h2{font-size:18px;letter-spacing:-.45px}
p{color:var(--muted)}
small,.small{font-size:13px;color:var(--muted)}
button,select,input{font:inherit;color:inherit;cursor:pointer}
button,select,input[type=number]{background:#102c40;border:1px solid #355369;border-radius:8px;font-size:13px;font-weight:600;line-height:1.4;padding:7px 11px}
button:hover,select:hover{background:#193b4e;border-color:#78adc3}
button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--amber);outline-offset:3px}
.choice{border:1px solid var(--line);padding:3px;gap:2px;background:#071a28;border-radius:11px}
.choice button{background:transparent;border:0;color:#bed1df}
.choice button:hover{color:white}
.choice button[aria-pressed=true]{background:#17463f;color:#8af1cd}
.choice button[data-policy=Neural35][aria-pressed=true]{background:#403523;color:#ffcf87}
.intro{margin:21px 0 18px;gap:18px}
.intro p{font-size:14px;margin-top:6px}
.tag{color:var(--mint);font:600 11px/1.4 Consolas,monospace;text-transform:uppercase;letter-spacing:1.5px}
.intro .tag{white-space:nowrap;background:#0d302f;border:1px solid #245149;padding:8px 12px;border-radius:20px}
.grid{display:grid;grid-template-columns:minmax(0,1.72fr) minmax(360px,1fr);gap:16px}
.panel{border-radius:16px;background:linear-gradient(130deg,#102a3e,var(--panel) 40%);border:1px solid var(--line);min-width:0;padding:18px 20px}
.floor{padding:12px 16px 14px}
.numbers{justify-content:space-between;margin:9px 0 13px;gap:6px}
.numbers div{display:flex;flex-direction:column;flex:1;border-left:1px solid var(--line);padding-left:15px}
.numbers div:first-child{border:0;padding:0}
.numbers b{font-size:27px;line-height:1.2;letter-spacing:-.8px}
.numbers span{font-size:12px;color:var(--muted)}
.amber{color:var(--amber)}
.mint{color:var(--mint)}
.ice{color:var(--ice)}
#map,#chart{display:block;width:100%;height:auto}
#map{border:1px solid #233e51;background:#061825;border-radius:9px}
.legend{font-size:12px;color:#bdd0e0;flex-wrap:wrap;gap:6px 15px;margin-top:8px}
.legend i{display:inline-block;width:9px;height:9px;background:currentColor;margin-right:5px;border-radius:2px}
.legend .dot{border-radius:100%}
.selected{color:white}
.transport{margin:14px 0 6px;gap:10px}
.transport button{padding:6px 10px}
.transport select{padding:6px 3px}
#play{min-width:81px;color:var(--bg);background:var(--mint);border:0;padding:8px 11px;font-weight:700}
#scrub{flex:1;min-width:34px;accent-color:var(--mint);margin:0}
#counter{font:600 14px Consolas,monospace;min-width:78px;text-align:right}
.tags{gap:8px;flex-wrap:wrap}
.tags button{background:transparent;color:#bed4e3;font-size:12px;padding:4px 8px}
.tags button:hover{color:var(--mint)}
.picker input{cursor:text;width:73px}
#verdict{font-size:28px;font-weight:700;letter-spacing:-.9px;margin:9px 0 0}
#why{font-size:14px;margin:4px 0 10px;min-height:60px}
#phase{font-size:13px;padding:9px 10px;border-radius:7px;background:#071c2c;color:#dcebf4;margin-top:9px}
table{width:100%;border-collapse:collapse;text-align:right}
th,td{font-size:13px;border-bottom:1px solid var(--line);padding:5px 0}
th{text-align:left;font-weight:500;color:var(--muted)}
thead th:not(:first-child){text-align:right;font-weight:600}
td button{border:0;background:none;color:inherit;padding:0;font-weight:400;text-decoration:underline;text-decoration-color:#547284;text-underline-offset:3px}
.jobs{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:10px 0}
.jobs button{display:flex;gap:4px;align-items:center;justify-content:space-around;font-size:12px;padding:6px}
.jobs button[aria-pressed=true]{border-color:var(--mint);background:#143c40}
.divider{border-top:1px solid var(--line);margin:15px 0 12px;padding-top:11px}
#chart{cursor:crosshair;touch-action:none;margin-top:8px}
.lower{margin-top:16px}
.lower p{margin-top:10px;font-size:13px}
footer{padding:18px 0 28px;color:var(--muted);font-size:12px}
footer details{border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:14px}
summary{cursor:pointer;font-size:14px;color:#dae8f0}
details p{margin-top:8px;max-width:970px}
@media(min-width:971px) and (max-height:840px){header{padding:9px 0}.intro{margin:12px 0 14px}.intro p{margin-top:4px}h1{font-size:32px}.numbers{margin:7px 0 9px}.numbers b{font-size:24px}.panel{padding:12px 16px}#map{width:min(100%,max(470px,calc(168vh - 586px)));margin:auto}.transport{margin-top:9px}th,td{padding:4px 0}#why{min-height:0}.divider{margin-top:10px;padding-top:8px}}
@media(max-width:970px){main{padding:0 15px}.grid{grid-template-columns:1fr}.intro .tag{display:none}.logo span{display:none}.panel{padding:16px}.numbers b{font-size:25px}#why{min-height:0}}
@media(max-width:570px){main{padding:0 10px}header{align-items:flex-start;flex-direction:column;gap:12px}.choice button{font-size:12px;padding:7px}.panel{padding:12px}.floor h2{font-size:16px}.numbers div{padding-left:7px}.numbers b{font-size:21px}.numbers span{font-size:11px}.transport{gap:5px;flex-wrap:wrap}.transport button{padding:5px 8px}#counter{min-width:66px;font-size:12px}#play{min-width:61px;padding:7px 6px}#reset{display:none}h1{font-size:28px}.intro{margin:16px 0}.intro p{font-size:13px}}
</style>
</head>
<body><main>
<header>
<div class="logo"><svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><path d="M2 10 17 2 32 10 17 18Z" fill="#58e2b7"/><path d="M2 14 15 21V33L2 26Z" fill="#30af9a"/><path d="M19 21 32 14V26L19 33Z" fill="#ffbd59"/></svg>AisleLab<span>Dispatch replay</span></div>
<div class="choice" role="group" aria-label="Replay window">
<button data-seed="974230" aria-pressed="true">974230 · Reassignment</button>
<button data-seed="974958" aria-pressed="false">974958 · Tie</button></div>
</header>
<div class="row intro"><div><h1 id="title"></h1><p id="subtitle"></p></div><div class="tag">Simulink verified</div></div>
<div class="grid"><section class="panel floor" aria-label="Live floor and playback">
<div class="row"><h2>Warehouse 08</h2><div class="choice" role="group" aria-label="Active policy"><button data-policy="Neural35">Neural35</button><button data-policy="Fixed35">Fixed35</button></div></div>
<div class="numbers">
<div><b id="pending" class="amber"></b><span>Queued</span></div>
<div><b id="active" class="ice"></b><span>Active robots</span></div>
<div><b id="shipped" class="mint"></b><span>Delivered</span></div>
<div><b id="wh"></b><span>Energy · Wh</span></div>
</div>
<canvas id="map" width="1416" height="840" role="img" aria-label="Recorded floor locations, busy service points and selected order endpoints"></canvas>
<div class="legend"><span><i style="color:#7991a4"></i>Home</span><span><i class="dot amber"></i>Pickup</span><span><i class="ice"></i>QC</span><span><i class="mint"></i>Packing</span><span>Bright = occupied</span><span>Rings = selected endpoints</span></div>
<div class="transport"><button id="play">▶ Play</button><button id="reset" title="Restart from tick 0" aria-label="Restart">↺</button><input type="range" id="scrub" min="0" step="1" aria-label="Simulation tick"><output id="counter"></output><select id="speed" aria-label="Playback speed"><option value="1">1×</option><option value="4">4×</option><option value="12" selected>12×</option><option value="32">32×</option></select></div>
<div class="tags"><button data-go="0">Start</button><button data-go="52">Burst</button><button id="review">Review</button><button id="exit">Belt exit</button><button id="end">Last return</button><span id="clock" class="small"></span></div>
</section>
<section class="panel">
<div class="row"><h2>Order inspector</h2><label class="picker small">Order # <input id="job" type="number" min="1" max="192" value="192" step="1" aria-label="Order number from 1 to 192"></label></div>
<div id="verdict"></div><p id="why"></p>
<table aria-label="Order comparison"><thead><tr><th>Event · tick</th><th class="amber">Neural35</th><th class="mint">Fixed35</th></tr></thead><tbody id="detail"></tbody></table>
<div id="phase"></div>
<div class="divider"><div class="row"><h2 id="impactTitle">Delivery changes</h2><small>Fixed35 − Neural35</small></div>
<div class="jobs" id="jobs"></div><p class="small" id="impact"></p></div>
</section></div>
<div class="grid lower">
<section class="panel"><div class="row"><h2>Order flow</h2><small id="curveCaption"></small></div>
<div class="legend"><span class="amber">● Queued</span><span class="ice">● Active robots</span><span class="mint">● Delivered</span><span>Dashed line = release burst</span></div>
<canvas id="chart" width="1320" height="350" role="img" aria-label="Queued orders, active robots and cumulative deliveries over time. Click to seek."></canvas>
<p>Drag on the chart to inspect a tick. Counts use the state before dispatch. Active robots include those returning home.</p>
</section>
<section class="panel"><div class="row"><h2>Full replay</h2><small>192 orders</small></div>
<table aria-label="Full-window metrics"><thead><tr><th>Metric</th><th class="amber">Neural35</th><th class="mint">Fixed35</th></tr></thead><tbody id="metrics"></tbody></table>
<p id="cost"></p></section></div>
<footer><details><summary>How to read the evidence</summary>
<p>Each replay starts from 192 transformed UCI transaction lines. A synthetic burst shifts releases from ticks 8–51 to tick 52. All orders and service times are simulated. Each tick represents two seconds. Click an underlined event time to select the corresponding policy and tick.</p>
<p>Home, pickup, QC and packing locations come from the model. Rings identify the selected order’s assigned endpoints for the complete replay. Bright service markers show recorded occupancy. Travel uses shortest-path lengths. The simulator does not record continuous robot positions or check aisle collisions.</p>
<p>The four native traces were checked against all 11 logged Simulink indicators at every tick. Open the repository’s evidence/validation35.json to inspect model checks. The two cases illustrate outcomes selected after analysis. Neither estimates an average benefit.</p>
<p>Wh/order includes the return legs. Throughput uses the last belt exit. P95 and P99 use nearest ranks among ordinary orders. The urgent statistic is a mean. Branch steps count extra simulation work.</p>
</details> AisleLab 35 · Offline replay &nbsp; / &nbsp; Adapted from Daqing Chen, Online Retail II (2012), UCI · doi.org/10.24432/C5CG6D · CC BY 4.0</footer>
</main>
<script type="application/json" id="records">__INPUT__</script>
<script>
'use strict';
const $=id=>document.getElementById(id), all=q=>document.querySelectorAll(q);
const records=JSON.parse($('records').textContent);
const navy='#071827', mint='#58e2b7',amber='#ffbd59',ice='#90c5ff';
let seed='974230',policy='Fixed35',order=192,tick=128,timer=0;
const pair=()=>records[seed], trace=()=>pair()[policy], selected=()=>trace().jobs[order-1];
const seconds=n=>n*2+' s', diff=(x,y)=>2*(y.delivered-x.delivered);
const signed=n=>(n>0?'+':n<0?'−':'')+Math.abs(n)+' s';
const labels=['Neural35','Fixed35'];
const chart=$('chart'), map=$('map');
const bg=document.createElement('canvas');bg.width=map.width;bg.height=map.height;

function drawFloor(){
  const c=bg.getContext('2d'), data=trace();
  c.save(); c.scale(2,2); c.fillStyle='#061725';c.fillRect(0,0,708,420);c.translate(6,6);
  c.fillStyle='#163245';
  for(let x=0;x<58;x++) for(let y=0;y<34;y++) c.fillRect(12*x+5.5,12*y+5.5,1,1);
  for(const [x,y] of data.walls){
    const a=x*12,b=y*12;
    c.fillStyle='#04121d';c.fillRect(a,b+3,12,11);
    c.fillStyle='#2e5066';c.fillRect(a+.5,b+.5,11,9);
    c.fillStyle='#50758b';c.fillRect(a+.5,b+.5,11,1.5);
    c.fillStyle='#1f3c50';c.fillRect(a+.5,b+7,11,3);
  }
  c.restore();
}
function drawMap(){
  const c=map.getContext('2d'),data=trace(),job=selected(),t=tick;
  c.drawImage(bg,0,0);c.save();c.scale(2,2);c.translate(6,6);
  function point([x,y],color,on,kind){
    c.save();c.translate(12*x+6,12*y+6);
    c.globalAlpha=on?1:.31;c.strokeStyle=color;c.fillStyle=color;c.lineWidth=1.4;
    if(on){c.shadowColor=color;c.shadowBlur=10}
    if(kind==='pick'){
      c.beginPath();c.arc(0,0,on?4:3,0,Math.PI*2);on?c.fill():c.stroke();
    }else if(kind==='home'){
      c.fillRect(-3.5,-3,7,6); c.fillStyle=navy;c.fillRect(-1.5,-1,3,3);
    }else{
      on?c.fillRect(-4,-4,8,8):c.strokeRect(-3.5,-3.5,7,7);
      if(on){c.fillStyle=navy;c.fillRect(-1,-1,2,2)}
    }
    c.restore();
  }
  const away=new Set(),load=new Set(),qc=new Set(),pack=new Set();
  for(const j of data.jobs){
    if(j.tick<t && t<j.returned) away.add(j.robot);
    if(j.arrivePick<=t && t<j.arrivePick+4) load.add(data.pick[j.job-1].join());
    if(j.startQC<t && t<j.startQC+8) qc.add(j.qc);
    if(j.startPack<t && t<j.startPack+11) pack.add(j.pack);
  }
  data.home.forEach((p,i)=>point(p,'#7991a4',!away.has(i+1),'home'));
  for(const [key,p] of new Map(data.pick.map(p=>[p.join(),p]))) point(p,amber,load.has(key),'pick');
  data.q.forEach((p,i)=>point(p,ice,qc.has(i+1),'qc'));
  data.b.forEach((p,i)=>point(p,mint,pack.has(i+1),'pack'));
  const endpoints=[data.home[job.robot-1],data.pick[order-1],data.q[job.qc-1],data.b[job.pack-1]];
  endpoints.forEach(([x,y],i)=>{
    const color=['#f2f5f6',amber,ice,mint][i];
    const a=x*12+6,b=y*12+6;
    c.beginPath();c.arc(a,b,9,0,Math.PI*2);
    c.strokeStyle=navy;c.lineWidth=5;c.stroke();c.lineWidth=2;c.strokeStyle=color;c.stroke();
    c.fillStyle=color;c.beginPath();c.arc(a,b,3,0,Math.PI*2);c.fill();
  });
  c.fillStyle='#b1cddd';c.font='600 12px Segoe UI, Arial';c.textAlign='center';
  c.fillText('R'+job.robot+'   /   QC '+job.qc+'   /   PACK '+job.pack,348,16);
  c.fillText('TICK '+t+'  ·  '+(2*t)+' s',348,402);
  c.restore();
}
function drawChart(){
  const c=chart.getContext('2d'),data=trace(),series=data.ticks;
  const last=series.length-1, X=t=>38+t/last*604,Y=n=>144-n*130/192;
  c.clearRect(0,0,1320,350);c.save();c.scale(2,2);
  c.font='12px Segoe UI, Arial';c.fillStyle='#afc7d7';c.textAlign='right';c.lineWidth=1;
  for(const n of [0,48,96,144,192]){
    c.fillText(n,29,Y(n)+4);c.strokeStyle='#274358';c.beginPath();c.moveTo(38,Y(n));c.lineTo(642,Y(n));c.stroke();
  }
  c.textAlign='center';
  for(const t of [0,50,100,150,200,last]) c.fillText(t,X(t),164);
  c.strokeStyle='#7797aa';c.setLineDash([4,4]);c.beginPath();c.moveTo(X(52),7);c.lineTo(X(52),144);c.stroke();c.setLineDash([]);
  for(const [key,color] of [['pending',amber],['active',ice],['shipped',mint]]){
    c.strokeStyle=color;c.lineWidth=1.8;c.beginPath();c.moveTo(X(0),Y(series[0][key]));
    for(let t=1;t<=last;t++){c.lineTo(X(t),Y(series[t-1][key]));c.lineTo(X(t),Y(series[t][key]))}
    c.stroke();
    c.beginPath();c.arc(X(tick),Y(series[tick][key]),3.5,0,Math.PI*2);c.fillStyle=color;c.fill();
  }
  c.beginPath();c.moveTo(X(tick),6);c.lineTo(X(tick),144);c.lineWidth=1.2;c.strokeStyle='#f7fafc';c.stroke();c.restore();
}
function phase(j,t){
  if(t<j.release) return 'Awaiting release';
  if(t<j.tick) return 'Queued for dispatch';
  if(t===j.tick) return 'Dispatch decision';
  if(t<j.arrivePick) return 'Travel to pickup';
  if(t<j.arrivePick+4) return 'Loading';
  if(t<j.arriveQC) return 'Travel to QC';
  if(t<j.startQC) return 'Waiting for QC';
  if(t<j.startQC+8) return 'Quality check';
  if(t<j.arrivePack) return 'Travel to packing';
  if(t<j.startPack) return 'Waiting for packing';
  if(t<j.startBelt) return 'Packing';
  if(t<j.delivered) return 'On the belt';
  return 'Delivered';
}
function frame(){
  const d=trace(),s=d.ticks[tick],j=selected();
  $('pending').textContent=s.pending;
  $('active').textContent=s.active;
  $('shipped').textContent=s.shipped;
  $('wh').textContent=s.totalWh.toFixed(1);
  $('scrub').value=tick;
  $('counter').textContent=tick+' / '+(d.ticks.length-1);
  $('clock').textContent=seconds(tick);
  $('curveCaption').textContent=policy+' · tick '+tick;
  $('phase').textContent='#'+order+' · '+phase(j,tick)+'   /   Robot '+j.robot+(tick>=j.returned?' returned':tick>=j.startBelt?' returning':'');
  drawMap();drawChart();
}
function eventLink(k,t){
  return '<button data-t="'+t+'" data-mode="'+k+'" title="Go to '+k+' tick '+t+'">'+t+'</button>';
}
function row(key,a,b){
  return '<tr><th scope="row">'+key+'</th><td>'+a+'</td><td>'+b+'</td></tr>';
}
function inspect(){
  const a=pair().Neural35.jobs[order-1],b=pair().Fixed35.jobs[order-1],v=diff(a,b);
  $('job').value=order;
  $('verdict').className=v>0?'amber':v<0?'mint':'';
  $('verdict').textContent=v?Math.abs(v)+' seconds '+(v<0?'earlier':'later'):'Same delivery time';
  let why='Both policies deliver this '+(a.urgent?'urgent':'ordinary')+' order at tick '+a.delivered+'.';
  if(v){
    const wait=j=>j.startQC-j.arriveQC+j.startPack-j.arrivePack;
    why='The pickup leg changes from '+a.distance[0]+' to '+b.distance[0]+' ticks. Station waiting changes from '+wait(a)+' to '+wait(b)+' ticks.';
  }
  if(seed==='974230' && order===192) why='Robot 112 starts 4 ticks later but saves 39 ticks reaching pickup. Even with 5 extra ticks waiting at QC, delivery gains 30 ticks.';
  if(seed==='974230' && order===128) why='Robot 114 waits 5 more ticks at QC and 3 at packing. The final loaded leg takes one extra tick.';
  if(seed==='974230' && order===190) why='Robot 115 departs 2 ticks later. Its loaded and pickup legs take 3 extra ticks in total. Station waiting stays at 3 ticks.';
  $('why').textContent=why;
  let out=row('Robot','R'+a.robot,'R'+b.robot);
  for (const [label,key] of [['Released','release'],['Dispatched','tick'],['At pickup','arrivePick'],['QC starts','startQC'],['Packing starts','startPack'],['Belt exit','delivered']])
    out+=row(label,eventLink(labels[0],a[key]),eventLink(labels[1],b[key]));
  $('detail').innerHTML=out+row('Order latency',seconds(a.delivered-a.release),seconds(b.delivered-b.release));
  all('[data-id]').forEach(btn=>btn.setAttribute('aria-pressed',String(Number(btn.dataset.id)===order)));
  $('exit').textContent='Exit #'+order;
  $('review').textContent='Review · '+pair().Fixed35.reviewTicks[0];
  $('scrub').max=trace().ticks.length-1;
  all('[data-policy]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.policy===policy)));
  frame();
}
function load(){
  const tie=seed==='974958', pairData=pair();
  $('title').textContent=tie?'Two reviews. No change in deliveries.':'Wait eight seconds, ship a minute sooner.';
  $('subtitle').textContent='128 robots   /   192 orders   /   2 seconds per tick   /   '+(tie?'Same dispatches, 626 extra simulation steps.':'At tick 116, robot 94 takes order #185. Order #192 waits for robot 112.');
  all('[data-seed]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.seed===seed)));
  $('impactTitle').textContent=tie?'Sample orders':'Delivery changes';
  const samples=tie?[192,128,1]:[192,185,156,178,128,190];
  $('jobs').innerHTML=samples.map(j=>{
    const delta=diff(pairData.Neural35.jobs[j-1],pairData.Fixed35.jobs[j-1]);
    return '<button data-id="'+j+'">#'+j+' <strong class="'+(delta<0?'mint':delta>0?'amber':'')+'">'+signed(delta)+'</strong></button>';
  }).join('');
  $('impact').textContent=tie?'All 192 orders tie. At ticks 118 and 122 the review keeps the original batch.':'4 earlier · 186 unchanged · 2 later. Select any order above to compare the two schedules.';
  const a=pairData.Neural35.stats,b=pairData.Fixed35.stats;
  const metrics=[['Exits / 100 ticks',s=>s.rate.toFixed(2)],['Wh / order',s=>s.wh.toFixed(5)],['Urgent mean',s=>(2*s.rush).toFixed(2)+' s'],['Ordinary P95',s=>seconds(s.ordinary)],['Ordinary P99',s=>seconds(s.p99)],['Branch steps',s=>s.steps]];
  $('metrics').innerHTML=metrics.map(([name,fmt])=>row(name,fmt(a),fmt(b))).join('');
  $('cost').textContent=tie?'Both policies finish delivery at tick 222. The last robot returns at tick 271.':'The two extra reviews cost 536 simulation steps. Ordinary P99 falls by 4 seconds while throughput stays equal.';
  drawFloor();inspect();
}
function pause(){
  clearInterval(timer);timer=0;$('play').textContent='▶ Play';
}
function seek(t){
  pause();tick=Math.min(trace().ticks.length-1,Math.max(0,Math.round(t)));frame();
}
function play(){
  if(tick>=trace().ticks.length-1) tick=0;
  $('play').textContent='Ⅱ Pause';frame();
  timer=setInterval(()=>{tick++;frame();if(tick===trace().ticks.length-1)pause()},2000/Number($('speed').value));
}
$('play').onclick=()=>timer?pause():play();
$('speed').onchange=()=>{if(timer){pause();play()}};
$('reset').onclick=()=>seek(0);
$('scrub').oninput=e=>seek(Number(e.target.value));
$('review').onclick=()=>seek(pair().Fixed35.reviewTicks[0]);
$('exit').onclick=()=>seek(selected().delivered);
$('end').onclick=()=>seek(trace().ticks.length-1);
function focusOrder(num){
  pause();order=Math.max(1,Math.min(192,Math.round(num)||1));
  tick=selected().arrivePick;inspect();
}
$('job').onchange=e=>focusOrder(Number(e.target.value));
$('job').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
$('jobs').onclick=e=>{const b=e.target.closest('[data-id]');if(b)focusOrder(Number(b.dataset.id))};
$('detail').onclick=e=>{
  const b=e.target.closest('[data-t]');if(!b)return;
  pause();policy=b.dataset.mode;tick=Number(b.dataset.t);inspect();
};
all('[data-go]').forEach(b=>b.onclick=()=>seek(Number(b.dataset.go)));
all('[data-seed]').forEach(b=>b.onclick=()=>{
  pause();seed=b.dataset.seed;order=192;tick=selected().arrivePick;load();
});
all('[data-policy]').forEach(b=>b.onclick=()=>{pause();policy=b.dataset.policy;inspect()});
function seekPoint(e){
  const r=chart.getBoundingClientRect();
  seek(((e.clientX-r.left)*660/r.width-38)/604*(trace().ticks.length-1));
}
chart.onpointerdown=e=>{chart.setPointerCapture(e.pointerId);seekPoint(e)};
chart.onpointermove=e=>{if(chart.hasPointerCapture(e.pointerId))seekPoint(e)};
load();
</script>
</body>
</html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces', type=Path, help='Folder containing the four trace35 JSON files')
    parser.add_argument('--evidence', type=Path, default=HERE.parent / 'evidence')
    parser.add_argument('--out', type=Path, default=HERE / 'Replay.html')
    args = parser.parse_args()
    payload = json.dumps(load_cases(args.traces, args.evidence), separators=(',', ':'), allow_nan=False)
    page = PAGE.replace('__INPUT__', payload.replace('<', r'\u003c'))
    args.out.write_bytes(page.encode('utf-8'))
    print(f'Wrote {args.out.name} ({len(page.encode("utf-8")):,} bytes)')


if __name__ == '__main__':
    main()
