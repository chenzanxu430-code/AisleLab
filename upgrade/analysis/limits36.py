"""Score the final accept/reject gate using the observed unrestricted suffix.
The threshold is used exactly once, after both simulated tails are known.
"""
import csv, io, sys
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent

def load(name):
    with (HERE/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def build():
    rows=load("changes36.csv")
    ref=load("review36.csv")
    seen=set()
    groups=[Counter() for _ in range(64)]
    for r in rows:
        k=tuple(r[n] for n in ('seed','fleet','layout','pulse'))
        if k in seen:raise ValueError(k)
        seen.add(k)
        d=int(r['worst_delay_s'])
        if d<0 or d%2 or d>126:raise ValueError(d)
        if int(r['accepted_by_carry'])!=int(d<=10 and not int(r['later_urgent'])):raise ValueError(k)
        if int(r['later_urgent']):continue
        g=groups[d//2]
        g.update(accepted=1,earlier_orders=int(r['earlier']),later_orders=int(r['later']),
                 faster_shifts=int(float(r['free_minus_fixed_rate'])>0),
                 total_delay_s=int(r['total_delay_s']),total_advance_s=int(r['total_advance_s']))
    out=[];tot=Counter();largest=0
    for i,g in enumerate(groups):
        tot.update(g)
        if g['accepted']:largest=2*i
        out.append(dict(limit_s=2*i,accepted=tot['accepted'],earlier_orders=tot['earlier_orders'],
                        later_orders=tot['later_orders'],worst_delay_s=largest,total_delay_s=tot['total_delay_s'],
                        total_advance_s=tot['total_advance_s'],net_advance_s=tot['total_advance_s']-tot['total_delay_s'],
                        faster_shifts=tot['faster_shifts']))
    for idx,model in [(5,'Carry36'),(63,'Free36')]:
        recorded=[r for r in ref if r['scope']=='all' and r['model']==model]
        if len(recorded)!=4 or sum(int(r['runs']) for r in recorded)!=85584:raise ValueError('Coverage')
        for k,v in out[idx].items():
            if k in ('limit_s','faster_shifts'):continue
            rule=max if k=='worst_delay_s' else sum
            if rule(int(r[k]) for r in recorded)!=v:raise ValueError((model,k))
    if out[0]['later_orders'] or out[-1]['accepted']!=len(seen):raise ValueError('End points')
    buf=io.StringIO()
    table=csv.DictWriter(buf,fieldnames=out[0],lineterminator='\n')
    table.writeheader();table.writerows(out)
    file=HERE/'limits36.csv'
    if __name__=='__main__' and sys.argv[1:]==['--build']:file.write_bytes(buf.getvalue().encode('ascii'))
    if file.read_text('ascii')!=buf.getvalue():raise ValueError('Threshold table differs')
    return out

if __name__=='__main__':
    data=build()
    print('PASS. All 64 choices, 10-second decision flags and both recorded endpoints.')
    for i in [0,2,5,10,63]:print(*data[i].values())
