"""Verify the dispatch timing archive and recompute quantiles without compiling."""
import argparse
import csv
import gzip
import lzma
import io
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
from measure39 import HERE,V39,NAMES,selection,check


def retained(keys):
    wanted = set(keys)
    with lzma.open(V39/"episodes39.csv.xz","rt",encoding="ascii",newline="") as f:
        fields = next(csv.reader([next(f)]))
        windows = {str(k[0]) for k in keys}
        reader = csv.reader(line for line in f if line.split(",",1)[0] in windows)
        cols = list(range(4))+[i for i,k in enumerate(fields) if k[:2] in ("g_","m_","h_","p_","v_")]
        result = {}
        for r in reader:
            k = tuple(map(int,r[:4]))
            if k in wanted:
                check(k not in result,"Duplicate scenario")
                result[k] = [r[i] for i in cols]
    check(len(cols)==329 and set(result)==wanted,"Replay coverage")
    return [fields[i] for i in cols],result


def read(path):
    keys = selection()
    fields,ref = retained(keys)
    groups = defaultdict(list)
    with gzip.open(path,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        check(next(reader)==fields+[p+"_cycles" for p in NAMES],"Timing header")
        for k,row in zip(keys,reader,strict=True):
            check(row[:-5]==ref[k],f"Trial outcome drift at {k}")
            data = dict(zip(fields,row))
            for code,times in zip(NAMES,row[-5:]):
                prior = -1
                issued = work = reviewed = 0
                for token in times.split():
                    tick,n,steps,*ns = map(int,token.split(":"))
                    check(prior<tick<=int(data[code+"_finish"])-31 and tick%2==0
                          and 1<=n<=4 and len(ns)==4 and min(ns)>0 and steps>=0,
                          f"Malformed cycle at {k} {code}")
                    issued += n
                    work += steps
                    reviewed += steps>0
                    prior = tick
                    item = k,tick,steps,ns
                    groups[code,"combined"].append(item)
                    groups[code,("natural","burst")[k[3]]].append(item)
                    groups[code,"review" if steps else "ordinary"].append(item)
                check(issued==192 and work==int(data[code+"_steps"])
                      and reviewed==int(data[code+"_reviews"]),f"Cycle ledger at {k} {code}")
    return groups


def quantile(values,p):
    rank = (len(values)-1)*p
    i = int(rank)
    return values[i]+(rank-i)*(values[math.ceil(rank)]-values[i])


def aggregate(groups):
    results = []
    for code,model in NAMES.items():
        for part in ("combined","natural","burst","ordinary","review"):
            batch = groups[code,part]
            if not batch:
                check(code in "hpv" and part=="review","Missing group")
                continue
            raw = sorted(x for *_,times in batch for x in times)
            middle = sorted(median(times) for *_,times in batch)
            k,t,steps,_ = max(batch,key=lambda r:max(r[-1]))
            row = dict(policy=model,group=part,scenarios=len({r[0] for r in batch}),
                       ticks=len(batch),calls=len(raw),review_ticks=sum(x[2]>0 for x in batch),
                       over_100us=sum(n>100000 for n in raw),over_1ms=sum(n>1000000 for n in raw),
                       worst_seed=k[0],worst_layout=k[2],worst_pulse=k[3],worst_tick=t,
                       worst_branch_steps=steps)
            for vec,prefix in ((raw,""),(middle,"median4_")):
                for label,p in (("p50",.50),("p95",.95),("p99",.99),("max",1)):
                    row[prefix+label+"_us"] = f"{quantile(vec,p)/1000:.4f}"
            results.append(row)
    return results


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()



def notes(rows):
    summaries = {r["policy"]:r for r in rows if r["group"]=="combined"}
    text = ["# What does a dispatch cycle cost?", "",
            "The same 297 evaluation scenarios supply 162 natural and 135 burst releases. "
            "The unit below is one outer tick that issued at least one order. "
            "Each policy ran once for warm-up and four times in rotated, mirrored order.", "",
            "| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name,r in summaries.items():
        values = [f'{float(r[k+"_us"]):,.2f}' for k in ("p50","p95","p99","max")]
        text.append(f'| {name} | {r["ticks"]:,} | {r["calls"]:,} | '+
                    " | ".join(values)+f' | {r["over_1ms"]:,} |')
    text.append("")
    for name in ("Main38","Fixed38"):
        def change(key):
            a,b = (float(summaries[k][key+"_us"]) for k in ("Main39",name))
            return f"{100*(a-b)/b:+.2f}%"
        text.append(f'Compared with {name}, Main39 changed median time by {change("p50")}, '
                    f'P95 by {change("p95")} and P99 by {change("p99")}. Positive changes mean more time.')
        text.append("")
    text.extend(["## What the timer includes", "",
        "The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. "
        "It includes capacity, candidate selection, matching, route costs, any branch simulations, station "
        "admission and the complete plant update for that tick. The timer stops after this update. "
        "Nested simulations contribute to the outer time only. Ticks without assignments and work outside "
        "the episode loop are excluded.", "",
        "The [summary](latency39.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). "
        "It also reports percentiles of the four-run medians per tick, release groups and separate ticks "
        "with review work or without it (ordinary). Different policies can issue different numbers of batches. "
        "The measurements share scenarios and are dependent. The maximum is an observation on this host. "
        "It does not certify a deadline.", "",
        "This single-threaded C++17 build used GCC 16.2.0 with `-O3 -ffp-contract=off` on Windows "
        "with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.",
        "", "## Reproduce", "",
        "With Python 3.10+ and its standard library, run `python -B v39/latency/check_cycles39.py` from "
        "the repository root. It verifies the [archived times](cycles39.csv.gz), 96,525 summary values "
        "against [the grid](../episodes39.csv.xz), the exact [timing sample](../clock39.csv.gz), issued orders "
        "and review steps. Each space-separated record stores tick, assigned count, branch steps and "
        "four nanosecond measurements. The instrumented executable checks final states, assignment times "
        "and tick identities against the warm-up.", "",
        "To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary "
        "copies and leaves the project sources untouched. Expect new times.", "",
        "```sh", "python -B v39/latency/measure39.py local-clock39-cycles.csv.gz",
        "python -B v39/latency/check_cycles39.py local-clock39-cycles.csv.gz", "```", ""])
    return "\n".join(text)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",nargs="?",default=HERE/"cycles39.csv.gz",type=Path)
    parser.add_argument("--write",action="store_true",help="Regenerate the archived summary")
    args=parser.parse_args()
    results = aggregate(read(args.archive))
    text = table(results)
    if args.archive.resolve()==(HERE/"cycles39.csv.gz").resolve():
        summary = HERE/"latency39.csv"
        for path,expected in ((summary,text),(HERE/"README.md",notes(results))):
            if args.write:
                path.write_text(expected,encoding="utf-8",newline="\n")
            else:
                check(expected==path.read_text(encoding="utf-8"),"Summary changed")
    else:
        check(not args.write,"Use a separate output for a new measurement")
    print("PASS 297 scenarios and 96,525 matched policy fields.")
    print(text,end="")


if __name__=="__main__":
    main()
