"""Rebuild the standalone comparison directly from the saved jobs and model outputs."""
import json, csv, sys
from analysis.limits36 import build as thresholds
from pathlib import Path
HERE=Path(__file__).resolve().parent
PAGE="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AisleLab • The third review</title>
<style>
:root{color-scheme:dark;--ink:#f3f6ed;--m:#b1c5cf;--g:#60e6ba;--b:#81cbff;--a:#ffbf6a;--r:#ff957d;--d:#0e2536;--l:#284958}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#061725;font:16px/1.46 'Segoe UI',system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{margin:auto;width:min(1180px,94%);padding:1.6em 0 3em}
header,.row,.key{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.6rem}
header{border-bottom:1px solid var(--l);padding-bottom:1em}
header b{font-size:22px}i,a,.up{color:var(--g)}i{font-weight:900}
h1,h2,p{margin:0}h1{font-size:clamp(30px,4vw,54px);letter-spacing:-.03em;line-height:1.13;margin:.45em 0 .25em}h2{font-size:22px;letter-spacing:-.015em}
p{color:var(--m)}b{color:var(--ink)}.tag,small{font:600 13px/1.5 Consolas,monospace;letter-spacing:.055em;text-transform:uppercase;color:var(--m)}.tag{color:var(--b)}
.grid{display:grid;grid-template-columns:1.04fr 1fr;gap:16px;margin:20px 0}
article{background:var(--d);border:1px solid var(--l);border-radius:18px;padding:22px;min-width:0}
button,select{background:#0a1d2c;color:var(--ink);padding:9px 14px;border:1px solid #426377;font-weight:600;font-family:inherit;font-size:15px;cursor:pointer;border-radius:8px}
button:hover,select:hover{border-color:var(--g)}button[aria-pressed=true]{background:var(--g);color:#071827;font-weight:700;border-color:var(--g)}
button:focus-visible,select:focus-visible{outline:3px solid var(--a);outline-offset:2px}
.bar{display:grid;grid-template-columns:79px 1fr 43px;align-items:center;gap:10px;margin:15px 0}
.track,.strip{display:flex;background:#061725;border-radius:6px;overflow:hidden;min-height:29px}
.track span,.strip span{display:block;text-align:center;color:#061725;font:700 15px/29px Consolas,monospace}
.bar b:last-child{text-align:right}.key{justify-content:flex-start;gap:13px}.key b{font-size:14px}.key b:before{content:"";display:inline-block;background:var(--c);width:11px;height:11px;border-radius:3px;margin-right:6px}
nav{display:flex;gap:7px;flex-wrap:wrap;margin:16px 0}
#explain{min-height:72px}
#detail{padding:17px 0 0}
#note{margin:8px 0 18px}
.gauge{display:grid;grid-template-columns:114px 1fr 58px;gap:10px;align-items:center;margin:12px 0}
.gauge>b:last-child{text-align:right}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:15px}
td,th{padding:8px 0;border-bottom:1px solid var(--l);text-align:right}
th:first-child,td:first-child{text-align:left;color:var(--m);font-weight:500}
.down{color:var(--r)}.dim{font-size:14px;color:var(--m);margin-top:12px}
footer{padding:1.25em 0;font-size:14px;color:var(--m)}
@media(max-width:900px){.grid{grid-template-columns:1fr}article{padding:16px}.gauge{grid-template-columns:76px 1fr 47px;font-size:14px}.bar{grid-template-columns:72px 1fr 34px;gap:7px}.track span{font-size:13px}table{font-size:12px}#detail{overflow-x:auto}#detail table{min-width:360px}}
.wide{margin-top:16px}
#limit{width:100%;display:block;margin:1.1em 0;accent-color:var(--g);cursor:pointer}
.choice{display:grid;grid-template-columns:1.2fr 1fr;gap:24px;margin-top:18px}
.big{color:var(--a);font:700 32px Consolas,monospace}
#plot{display:block;width:100%;margin:12px 0}
#kvs td:last-child{font-weight:700}.wide h2{margin:4px 0 8px}
#decision{padding:11px 14px;border-left:3px solid var(--a);background:#091f30;color:var(--ink)}
@media(max-width:900px){.choice{grid-template-columns:1fr;gap:6px}}
</style></head><body><main>
<header><b><i>///</i> AisleLab <small> / 36</small></b><span class="tag">972222 · LAYOUT 03 · 128 ROBOTS · BURST + OUTAGE</span></header>
<h1>One more review, eight steps to spare</h1>
<p>The last order ships <b>14 seconds earlier</b>. Four orders gain time. One takes longer. Inspect the decision and follow any of the 192 simulated orders.</p>
<div class="grid">
<article><div class="row"><h2>Branch simulation work</h2><small>Limit · 449 steps</small></div>
<div id="bars"></div>
<div class="key"><b style="--c:var(--b)">Review 1</b><b style="--c:var(--g)">Review 2</b><b style="--c:var(--a)">Review 3</b></div>
<nav aria-label="Choose a review" id="review"></nav>
<p id="explain" aria-live="polite"></p>
</article>
<article><div class="row"><h2>How the shift ended</h2><small>2 s per tick</small></div>
<table><thead><tr><th>Metric</th><th>Fixed35</th><th>Cache36</th><th>Carry36</th></tr></thead><tbody id="metrics"></tbody></table>
<p class="dim">The final exit moves from #107 to #191. Energy includes the trip back to base. The budget counts simulated branch steps. Actual elapsed time varies with hardware.</p>
</article></div>
<article><div class="row"><h2>Who gained time?</h2><label>Inspect <select aria-label="Inspect order" id="picker"></select></label></div>
<nav id="jobs" aria-label="Changed orders"></nav>
<div id="detail" aria-live="polite"></div>
<div class="key" id="key"></div>
<div class="dim">Each bar starts at release and uses the same 416-second scale. Wait includes time to dispatch. Return to base is excluded. The two-review policies have identical deliveries here.</div>
</article>
<article class="wide">
<span class="tag">ALL 85,584 MATCHED SCENARIOS · 32 &amp; 128 ROBOTS</span>
<h2>How much delay would you allow?</h2>
<p>The replay above stays fixed at 10 seconds. Here you can change the per-order limit on the third decision across the entire study. The urgent limit stays at zero.</p>
<div class="choice"><div>
<div class="row"><label for="limit">Maximum extra ordinary delay</label><output id="secs" class="big" for="limit">10 s</output></div>
<input type="range" id="limit" min="0" max="126" step="2" value="10" aria-describedby="how">
<nav id="limits" aria-label="Delay limit presets"></nav>
<div id="decision" aria-live="polite"></div>
<table><tbody id="kvs"></tbody></table>
</div><div>
<div class="key"><b style="--c:var(--g)">Earlier orders</b><b style="--c:var(--r)">Later orders</b></div>
<svg id="plot" viewBox="0 0 520 260" role="img" aria-label="Number of simulated orders arriving earlier and later than Fixed35 at each delay limit"></svg>
<p class="dim" id="how">Each point applies one limit to the same final proposals. No later reviews follow this decision, so changing the limit only selects between two recorded outcomes. Intermediate values are calculated offline. The 10 s and 126 s results match Carry36 and Free36 in the observed sample.</p>
</div></div>
<p class="dim">All differences are relative to Fixed35. Counts pool repeated order instances across simulations. Net seconds saved subtract total delays from total advances. These figures describe this dataset. They do not establish an optimal service target.</p>
</article>
<footer>Recorded outputs from three reopened Simulink models. The example was selected after evaluation. The order limit of +10 s applies only to extra changes for ordinary orders. Urgent orders cannot lose time at this review. Travel, priorities and outages are simulated. <a href="../demo/Replay.html">See the original dispatch replay ↗</a> · <a href="analysis/overview36.svg">View the study ↗</a></footer>
</main><script type="application/json" id="data">__DATA__</script>
<script>
const $=s=>document.getElementById(s),D=JSON.parse($('data').textContent),P=Object.values(D),names=Object.keys(D),colors=['#81cbff','#60e6ba','#ffbf6a'];
const box=(id,caption,n,fn)=>{const b=document.createElement('button');b.textContent=caption;b.setAttribute('aria-pressed','false');b.value=n;b.onclick=()=>fn(n);$(id).append(b)};
function focusOn(id,n){for(const b of $(id).children)b.setAttribute('aria-pressed',Number(b.value)===n)}
function review(n){focusOn('review',n);$('explain').innerHTML=[
'At tick <b>122</b>, immediate assignment costs 120 simulated steps. The default takes 111. All three policies keep the default. Cache36 and Carry36 store the continuation.',
'At tick <b>124</b>, the state matches. Both reuse policies save 109 steps by simulating only the alternative. All three switch. The new winning forecast replaces the old one.',
'At tick <b>126</b>, Carry36 spends 101 of the 109 saved steps. Robot 4 takes <b>#134</b> in place of <b>#191</b>. Eight steps remain. An unfinished trial would be rejected.'][n]}
function signed(x){return (x>0?'+':'')+x+' s'}
function draw(j){
 const a=P[0].jobs[j-1],b=P[2].jobs[j-1],dt=(b.delivered-a.delivered)*2;
 focusOn('jobs',j);$('picker').value=j;
 const words={107:'At tick 130, #184 moves to packer 10. Robot 95 has been waiting at packer 1 since tick 98. It starts packing at 178 instead of 189.',124:'Robot 104 replaces robot 100. It leaves eight seconds earlier and spends eighteen more seconds reaching pickup. The ten-second delay reaches the limit.',134:'Robot 4 takes this job at tick 126. It leaves eight seconds earlier and delivers ten seconds earlier.',137:'The new plan uses packer 18 in place of packer 10. The exit moves one tick earlier.',184:'Moving from packer 1 to 10 frees an earlier slot for #107. Both plans finish #184 at the same time.',191:'The new plan dispatches this order later and uses packer 2. It becomes the last order to exit, at tick 201.'};
 const cols=['#70869b','#81cbff','#b7a4fc','#ffbf6a','#60e6ba'],labs=['Wait','To pickup','Through inspection','Pack incl. queue','Belt'];
 let html='<div class="row"><b>Order #'+j+' · '+(a.urgent?'Urgent':'Ordinary')+' · Release '+a.release*2+' s</b><b class="'+(dt>0?'down':dt<0?'up':'')+'">'+(dt?signed(dt):'Same exit')+'</b></div><p id="note">'+(words[j]||'This order keeps the same assignment and exit time in both schedules.')+'</p>';
 [a,b].forEach((z,k)=>{
  let ts=[z.release,z.tick,z.arrivePick,z.arrivePack,z.startBelt,z.delivered];
  html+='<div class="gauge"><b>'+names[k*2]+'</b><div class="strip">'+labs.map((l,h)=>{let t=(ts[h+1]-ts[h])*2;return '<span title="'+l+' · '+t+' s" style="background:'+cols[h]+';width:'+100*t/416+'%">'+(t>=54?t+' s':'')+'</span>'}).join('')+'</div><b>'+(ts[5]-ts[0])*2+' s</b></div>'
 });
 html+='<table><thead><tr><th>Plan</th><th>Robot</th><th>Dispatch</th><th>Pickup</th><th>Pack at</th><th>Exit</th></tr></thead><tbody>'+[a,b].map((z,k)=>'<tr><td>'+names[k*2]+'</td><td>'+z.robot+'</td><td>'+z.tick*2+' s</td><td>'+z.arrivePick*2+' s</td><td>'+z.startPack*2+' s</td><td>'+z.delivered*2+' s</td></tr>').join('')+'</tbody></table>';
 $('detail').innerHTML=html;$('key').innerHTML=labs.map((l,h)=>'<b style="--c:'+cols[h]+'">'+l+'</b>').join('')
}
$('bars').innerHTML=P.map((p,i)=>'<div class="bar"><b>'+names[i]+'</b><div class="track">'+p.steps.map((n,j)=>'<span style="width:'+100*n/449+'%;background:'+colors[j]+'">'+n+'</span>').join('')+'</div><b>'+p.stats.steps+'</b></div>').join('');
$('metrics').innerHTML=[['Final exit','finish',2,0,' s'],['Fleet home','clear',2,0,' s'],['Wh / order','wh',1,4,''],['Urgent mean','rush',2,2,' s'],['Ordinary P95','ordinary',2,0,' s'],['Ordinary P99','p99',2,0,' s'],['Ordinary max','maximum',2,0,' s']].map(([l,k,m,d,u])=>'<tr><td>'+l+'</td>'+P.map(p=>'<td>'+(p.stats[k]*m).toFixed(d)+u+'</td>').join('')+'</tr>').join('');
[122,124,126].forEach((n,i)=>box('review','Tick '+n,i,review));
P[0].jobs.forEach((z,k)=>{const dt=(P[2].jobs[k].delivered-z.delivered)*2;$('picker').add(new Option('Order #'+z.job,z.job));if(dt||z.job===184)box('jobs','#'+z.job+'  '+signed(dt),z.job,draw)});
$('picker').onchange=e=>draw(+e.target.value);review(2);draw(107);
const T=__LIMITS__, fmt=x=>x.toLocaleString('en-US'),X=t=>55+444*t/126,Y=v=>216-193*v/27000;
function choose(t){
 $('limit').value=t;$('secs').value=t+' s';focusOn('limits',t);
 const z=T[t/2];
 $('decision').textContent=fmt(z.accepted)+' plans pass the extra review. In '+fmt(z.faster_shifts)+' of those scenarios the last delivery moves earlier.';
 $('kvs').innerHTML=[['Orders earlier','earlier_orders','up'],['Orders later','later_orders','down'],['Total extra wait (s)','total_delay_s',''],['Net seconds saved','net_advance_s','up']].map(([l,k,c])=>'<tr><td>'+l+'</td><td class="'+c+'">'+fmt(z[k])+'</td></tr>').join('');
 let s='';
 for(let y of [0,8000,16000,24000]){
  s+='<path d="M55 '+Y(y)+'H499" stroke="#395668"/><text x="44" y="'+(Y(y)+5)+'" fill="#aec5d2" font-size="14" text-anchor="end">'+(y?y/1000+'k':'0')+'</text>'
 }
 for(let x of [0,20,40,60,80,100,126])s+='<text x="'+X(x)+'" y="245" text-anchor="middle" font-size="14" fill="#aec5d2">'+x+'s</text>';
 s+='<path d="M'+X(t)+' 12 V216" stroke="#ffbf6a" stroke-dasharray="5 4" stroke-width="2"/>';
 for(let [k,c] of [['earlier_orders','#60e6ba'],['later_orders','#ff957d']]){
  s+='<polyline fill="none" stroke="'+c+'" stroke-width="3.5" points="'+T.map(v=>X(v.limit_s)+','+Y(v[k])).join(' ')+'"/><circle r="6" fill="'+c+'" stroke="#061725" stroke-width="1.5" cx="'+X(t)+'" cy="'+Y(z[k])+'"/>'
 }
 $('plot').innerHTML=s
}
[0,4,10,20,126].forEach(n=>box('limits',n+' s',n,choose));$('limit').oninput=e=>choose(+e.target.value);choose(10)
</script></body></html>"""

def render():
    record={}
    for k in ('Fixed35','Cache36','Carry36'):
        stem=HERE/'host'/('Aisle36_'+k+'_L3_N128_S972222_P1')
        summary=json.loads(stem.with_suffix('.json').read_text('utf-8-sig'))
        trace=json.loads((HERE/'matlab'/'traces'/('972222_'+k+'.json')).read_text('utf-8-sig'))
        with open(str(stem)+'_orders.csv',encoding='utf-8-sig') as f:
            for j,r in zip(trace['jobs'],csv.DictReader(f),strict=True):
                if any(int(v)!=j[{'order':'job','dispatch':'tick'}.get(key,key)] for key,v in r.items()):
                    raise ValueError('Trace vs exported order mismatch')
        costs=[e['aSteps']+e['bSteps'] for e in summary['events'] if e['review']]
        if sum(costs)!=summary['stats']['steps']: raise ValueError('Branch cost mismatch')
        record[k]=dict(steps=costs,jobs=trace['jobs'],stats=summary['stats'])
    if record['Fixed35']['jobs']!=record['Cache36']['jobs']: raise ValueError('Expected a pure cache hit')
    delta={j['job']:2*(l['delivered']-j['delivered']) for j,l in zip(record['Fixed35']['jobs'],record['Carry36']['jobs'],strict=True) if j!=l}
    if delta!={107:-22,124:10,134:-10,137:-2,184:0,191:-4}: raise ValueError(delta)
    return PAGE.replace('__DATA__',json.dumps(record,separators=(',',':'))).replace('__LIMITS__',json.dumps(thresholds(),separators=(',',':'))).encode('utf-8')
if __name__=='__main__':
    dst=HERE/'Replay36.html'
    if sys.argv[1:]==['--build']:
        dst.write_bytes(render())
    elif sys.argv[1:]:
        raise SystemExit('Use --build to replace the page or omit to verify.')
    if render()!=dst.read_bytes():raise SystemExit('Replay does not match exports.')
    print('PASS. Three budgets and 576 orders match the offline page.')
