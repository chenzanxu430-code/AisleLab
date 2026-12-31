"""Check the sensitivity of extreme delays to within-class order pairing."""
import argparse
import csv
import io
import lzma
import os
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parent))
import run39

PAIRS = ("hg","vg","vh")
NAMES = {"g":"Carry36","h":"Main38","v":"Main39"}
CUTOFF = 120  # 240 seconds in two-second ticks


def check(ok,detail):
    if not ok:
        raise ValueError(detail)


def groupings():
    with (ROOT/"data/windows35.csv").open(encoding="utf-8-sig",newline="") as f:
        windows = list(csv.DictReader(f))
    out = {}
    with (ROOT/"data/holdout35.csv").open(encoding="utf-8-sig",newline="") as f:
        tasks = csv.reader(f)
        next(tasks)
        for w in windows:
            s = int(w["seed"])
            groups = [defaultdict(list),defaultdict(list)]
            for j in range(1,193):
                seed,_,line,_,t,sku,_,kg,rush = map(int,next(tasks))
                check((seed,line)==(s,j),"Source order")
                for pulse in (0,1):
                    release = 52 if pulse and 8<=t<52 else t
                    groups[pulse][release,sku%73,kg,rush].append((j,sku))
            if s in (974517,974189,973785,974507,972725):
                continue
            for layout in range(1 if int(w["day"])>120 else 6,9):
                for p in range(1+int(int(w["changed"])>0)):
                    out[s,layout,p] = tuple(tuple(v) for v in groups[p].values() if len(v)>1)
        check(next(tasks,None) is None and len(out)==36483,"Evaluation coverage")
    return out


def scan():
    run39.check_files()
    groups = groupings()
    totals = defaultdict(Counter)
    selected = {}
    with lzma.open(HERE.parent/"episodes39.csv.xz","rt",encoding="ascii",newline="") as f:
        rows = csv.reader(f)
        head = next(rows)
        cols = {pair:[head.index(f"{pair[0]}_{pair[1]}_{k}") for k in ("over240","worstID","worst")]
                for pair in PAIRS}
        for row in rows:
            key = int(row[0]),int(row[2]),int(row[3])
            if key not in groups:
                continue
            local = groups.pop(key)
            candidates = set(j for group in local for j,_ in group)
            evaluation = {}
            for pair in PAIRS:
                count,peak,worst = (int(row[c]) for c in cols[pair])
                check((count>0)==(worst>CUTOFF),"Threshold invariant")
                total = totals[pair,key[2]]
                total["scenarios"] += 1
                total["raw"] += count
                total["groups"] += len(local)
                total["group_orders"] += len(candidates)
                total["hit"] += count>0
                # If exactly one order exceeded the limit, its known ID
                # is enough to rule out all changes to singleton classes.
                if count and candidates and (count>1 or peak in candidates):
                    evaluation[pair] = count
            if evaluation:
                selected[key] = (local,evaluation,row,dict(zip(head,row)))
    check(not groups,"Incomplete evaluation grid")
    return totals,selected


def rerun(selected,cxx,workers):
    # No controller or plant edits. Only keys that could affect the count
    # are passed to the archived engine.
    result = {}
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        exe = run39.compile39(d,SimpleNamespace(cxx=cxx,serial=workers==1))
        with (d/"keys").open("w",encoding="ascii") as f:
            print(run39.parameters()[128,"Fixed35"],file=f)
            for s,l,p in selected:
                print(s,128,l,p,file=f)
        subprocess.run([str(exe),str(ROOT),str(d/"keys"),str(d/"summary"),"0",str(d/"orders")],
                       env={**os.environ,"OMP_NUM_THREADS":str(workers)},check=True)
        with (d/"summary").open(encoding="ascii",newline="") as f:
            data = csv.reader(f)
            next(data)
            for key,row in zip(selected,data,strict=True):
                check(row==selected[key][2],f"Replay mismatch {key}")
        with (d/"orders").open(encoding="ascii",newline="") as f:
            data = csv.reader(f)
            head = next(data)
            cols = [head.index(k) for k in "ghv"]
            for key in selected:
                times = {k:[] for k in "ghv"}
                for line in range(1,193):
                    row = next(data)
                    check(tuple(map(int,row[:4]))==(*key,line),"Order sequence")
                    for k,col in zip("ghv",cols):
                        times[k].append(int(row[col]))
                result[key] = times
            check(next(data,None) is None,"Order coverage")
    return result


def restore(path):
    result = {}
    with path.open(encoding="ascii",newline="") as f:
        for row in csv.DictReader(f):
            if row["kind"]!="case":
                continue
            key = tuple(int(row[k]) for k in ("seed","layout","pulse"))
            check(key not in result,"Duplicate case")
            result[key] = {k:list(map(int,row[k].split())) for k in "ghv"}
    return result


def recount(x,y,group):
    model = sorted(x[j-1] for j,_ in group)
    ref = sorted(y[j-1] for j,_ in group)
    return sum(a-b>CUTOFF for a,b in zip(model,ref))


def analyze(selected,times,totals):
    check(list(selected)==list(times),"Candidate keys")
    detail = []
    for key, (groups,relevant,_,summary) in selected.items():
        s,l,p = key
        item = dict(kind="case",seed=s,layout=l,pulse=p)
        for k,v in times[key].items():
            check(len(v)==192 and min(v)>0 and max(v)==int(summary[k+"_finish"]),"Exit times")
            item[k]=" ".join(map(str,v))
        for pair in PAIRS:
            i,j = pair
            x,y = times[key][i],times[key][j]
            delta = [a-b for a,b in zip(x,y)]
            raw = sum(d>CUTOFF for d in delta)
            peak = max(0,max(delta))
            verify = dict(over240=raw,worst=peak,worstID=delta.index(peak)+1 if peak else 0,
                          early=sum(d<0 for d in delta),late=sum(d>0 for d in delta),
                          sumEarly=sum(-d for d in delta if d<0),sumLate=sum(d for d in delta if d>0))
            for field,value in verify.items():
                check(value==int(summary[i+"_"+j+"_"+field]),(key,pair,field))
            if pair not in relevant:
                continue
            c = totals[pair,p]
            c["screened"] += 1
            for group in groups:
                original = [delta[q-1] for q,_ in group]
                before = sum(d>CUTOFF for d in original)
                if not before:
                    continue
                c["in_class"] += before
                c["opposite"] += before*(min(original)<0)
                matched = recount(x,y,group)
                by_sku = defaultdict(list)
                for line,sku in group:
                    by_sku[sku].append((line,sku))
                strict = sum(recount(x,y,g) for g in by_sku.values())
                c["strict_delta"] += strict-before
                c["fewer"] += max(0,before-matched)
                c["more"] += max(0,matched-before)
                c["mixed"] += before*(len(by_sku)>1)
        detail.append(item)
    rows = []
    for pair in PAIRS:
        for p in (0,1):
            c = totals[pair,p]
            ranked = c["raw"]-c["fewer"]+c["more"]
            row = dict(kind="summary",pulse=p,model=NAMES[pair[0]],reference=NAMES[pair[1]],
                       scenarios=c["scenarios"],raw_hits=c["raw"],shifts_hit=c["hit"],
                       screened=c["screened"],class_instances=c["groups"],
                       grouped_orders=c["group_orders"],hits_in_group=c["in_class"],
                       hits_with_opposite=c["opposite"],hits_in_mixed_sku_group=c["mixed"],
                       same_sku_rank_hits=c["raw"]+c["strict_delta"],
                       rank_hits=ranked,fewer=c["fewer"],more=c["more"],
                       reduction_pct=f'{100*(c["raw"]-ranked)/c["raw"]:.4f}')
            rows.append(row)
    with (HERE/"orders39.csv").open(encoding="ascii",newline="") as f:
        original = {(v["model"],v["reference"],int(v["pulse"])):v
                    for v in csv.DictReader(f) if v["scope"]=="test"}
    for r in rows:
        base = original[r["model"],r["reference"],r["pulse"]]
        check((r["raw_hits"],r["shifts_hit"],r["scenarios"])==
              tuple(int(base[k]) for k in ("orders_gt_240s","shifts_gt_240s","runs")),
              "Original-ID totals changed")
    return rows,detail


def table(rows,detail):
    fields = [*rows[0],"seed","layout","g","h","v"]
    text = io.StringIO()
    writer = csv.DictWriter(text,fieldnames=fields,lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows+detail)
    return text.getvalue()


def report(rows,n):
    body = []
    for r in rows:
        body.append("| "+" | ".join(map(str,(
            ("Natural","Burst")[r["pulse"]],r["model"],r["reference"],r["raw_hits"],
            r["hits_in_group"],r["hits_with_opposite"],r["same_sku_rank_hits"],
            r["rank_hits"],r["fewer"],r["more"])))+" |")
    def both(i,k):
        return sum(r[k] for r in rows[i:i+2])
    raw = both(4,"raw_hits")
    strict = both(4,"same_sku_rank_hits")
    ranked = both(4,"rank_hits")
    return f"""# Does order identity explain four-minute delays?

**The excess relative to Carry36 remains.** Main38 had {both(0,"raw_hits")} orders exit more than 240 seconds later than Carry36. Main39 had {both(2,"raw_hits")}. The gap was {both(2,"raw_hits")-both(0,"raw_hits"):+d} by original ID, {both(2,"same_sku_rank_hits")-both(0,"same_sku_rank_hits"):+d} after matching ranks within the same input SKU and {both(2,"rank_hits")-both(0,"rank_hits"):+d} under the broader physical grouping.

Comparing **Main39 directly to Main38**, the original {raw} exceedances become {strict} when rank matching requires the same SKU. The broader diagnostic gives {ranked}, a net reduction of {raw-ranked} ({100*(raw-ranked)/raw:.2f}%). Of {both(4,"hits_in_group")} original exceedances inside repeated physical groups, {both(4,"hits_in_mixed_sku_group")} belonged to groups with multiple SKU identifiers. Different SKUs may share a pickup slot. These comparisons leave all orders, dispatches and exit times intact. **Original-ID counts remain the service measure.**

| Release | Policy | Reference | By ID | In group | Opposite | SKU rank | Physical rank | Fewer | More |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(body)}

Each row counts simulated order instances with a strict delay above 120 two-second ticks. “In group” counts original exceedances with at least one other physically matched order. “Opposite” counts the subset where a group member exited earlier than under the reference. “Fewer” and “More” sum decreases and increases in the group counts under physical rank pairing. They can coexist because sorting can move two moderately late exits past the cutoff in place of a single larger delay.

## Pairing and coverage

- We used all 36,483 evaluation scenarios in [the V39 replay](../episodes39.csv.xz), with the same development exclusions and unchanged burst removal as the [main report](README.md). The six rows use overlapping orders and different references. Do not sum across references.
- Pair within a single window, layout and release pattern. Use the [plant loader](../../benchmark/fast35.cpp) and [task data](../../data/holdout35.csv) to match all four modeled order fields. They are release tick after the burst transform, pickup slot (input SKU modulo 73), modeled mass and urgent flag. Ticks 8 through 51 become tick 52 under a burst. The slot indexes layout-specific travel times to the pickup and onward to inspection. The loader skips quantity. The stricter grouping additionally requires the same input SKU. Neither grouping assumes that orders are interchangeable to a customer.
- Sort the policy and control exit ticks independently inside a group and pair equal ranks. The release tick is constant in the group, so the result is unchanged if latency replaces exit time. This diagnostic tests sensitivity to which order receives each exit. It cannot identify a causal swap or recover a different controller trajectory.
- If every original exit in a group is at most its reference exit plus 120 ticks, sorting both vectors preserves that inequality at each rank. Thus a scenario with zero original exceedances cannot gain one. If there is only one exceedance and its reported ID is a singleton, the count cannot change either. We kept cases with multiple exceedances and at least one repeated group, plus cases with a unique exceedance inside such a group.
- This screen selected **{n} distinct scenarios** across all three contrasts. We replayed only these with the unchanged [native engine](../run39.py) and checked all 589 fields per row against the full replay. The [CSV](swaps39.csv) starts with six summary rows. Its case rows store space-separated exit ticks in original line order for Carry36 (g), Main38 (h) and Main39 (v).

## Reproduction

From the project root, run `python -B v39/analysis/swaps39.py` with Python 3.10+ and its standard library. This checks the selection, archived exit counters, [original-ID totals](orders39.csv), tables and report without a compiler. Add `--replay` to reconstruct just the selected cases using the original C++17 engine. Add `--write` to regenerate this file and the CSV.
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--replay",action="store_true")
    cli.add_argument("--cxx",default="g++")
    cli.add_argument("--workers",type=int,default=6)
    args = cli.parse_args()
    check(args.workers>=1,"Worker count")
    test = ((1,0),(2,0))
    check(recount([140,1],[1,140],test)==0 and recount([130,140],[18,5],test)==2,"Rank check")
    totals,selected = scan()
    path = HERE/"swaps39.csv"
    times = (rerun(selected,args.cxx,args.workers) if args.replay or (args.write and not path.exists())
             else restore(path))
    rows,detail = analyze(selected,times,totals)
    for target,text in ((path,table(rows,detail)),(HERE/"swaps39.md",report(rows,len(detail)))):
        if args.write:
            target.write_text(text,encoding="utf-8",newline="\n")
        else:
            check(target.read_text(encoding="utf-8")==text,target.name)
    print("PASS 36483 scenarios,",len(detail),"selected for rank sensitivity")
    for r in rows:
        print(*(r[k] for k in ("model","reference","pulse","raw_hits","same_sku_rank_hits","rank_hits")))


if __name__=="__main__":
    main()
