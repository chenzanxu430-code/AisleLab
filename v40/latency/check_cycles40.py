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
from measure40 import HERE,V40,NAMES,selection,check


def retained(keys):
    wanted = set(keys)
    with lzma.open(V40/"episodes40.csv.xz","rt",encoding="ascii",newline="") as f:
        fields = next(csv.reader([next(f)]))
        windows = {str(k[0]) for k in keys}
        reader = csv.reader(line for line in f if line.split(",",1)[0] in windows)
        cols = list(range(len(fields)))
        result = {}
        for r in reader:
            k = tuple(map(int,r[:4]))
            if k in wanted:
                check(k not in result,"Duplicate scenario")
                result[k] = [r[i] for i in cols]
    check(len(cols)==589 and set(result)==wanted,"Replay coverage")
    return [fields[i] for i in cols],result


def read(path,shared=False):
    keys = selection(shared)
    fields,ref = retained(keys)
    groups = defaultdict(list)
    with gzip.open(path,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        check(next(reader)==fields+[p+"_cycles" for p in NAMES],"Timing header")
        for k,row in zip(keys,reader,strict=True):
            check(row[:-9]==ref[k],f"Trial outcome drift at {k}")
            data = dict(zip(fields,row))
            for code,times in zip(NAMES,row[-9:]):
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
                    item = k,tick,steps,n,ns
                    groups[code,"combined"].append(item)
                    groups[code,("natural","burst")[k[3]]].append(item)
                    groups[code,"review" if steps else "ordinary"].append(item)
                check(issued==192 and work==int(data[code+"_steps"])
                      and reviewed==int(data[code+"_reviews"]),f"Cycle ledger at {k} {code}")
    first,second = groups["e","combined"],groups["f","combined"]
    check(len(first)==len(second) and all(a[:-1]==b[:-1] for a,b in zip(first,second)),
          "Fast and reference cycles differ")
    if shared:
        # Require even the per-tick dispatch sizes and charged work to agree.
        for code,series in original_ticks():
            actual = (record[:-1] for record in groups[code,"combined"])
            check(all(a==b for a,b in zip(actual,series,strict=True)),f"Shared cycle drift for {code}")
    return groups


def original_ticks():
    original = {code:[] for code in NAMES}
    with gzip.open(HERE/"cycles40.csv.gz","rt",encoding="ascii",newline="") as f:
        for row in csv.DictReader(f):
            k = tuple(int(row[c]) for c in ("seed","fleet","layout","pulse"))
            for code in NAMES:
                for item in row[code+"_cycles"].split():
                    tick,n,steps = map(int,item.split(":",3)[:3])
                    original[code].append((k,tick,steps,n))
    return original.items()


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
                check(code!="g" and part=="review","Missing group")
                continue
            raw = sorted(x for *_,times in batch for x in times)
            middle = sorted(median(times) for *_,times in batch)
            k,t,steps,_,_ = max(batch,key=lambda r:max(r[-1]))
            row = dict(policy=model,group=part,scenarios=len({r[0] for r in batch}),
                       ticks=len(batch),calls=len(raw),review_ticks=sum(x[2]>0 for x in batch),
                       over_100us=sum(n>100000 for n in raw),over_1ms=sum(n>1000000 for n in raw),
                       worst_seed=k[0],worst_layout=k[2],worst_pulse=k[3],worst_tick=t,
                       worst_branch_steps=steps)
            for vec,prefix in ((raw,""),(middle,"median4_")):
                for label,p in (("p50",.50),("p95",.95),("p99",.99),("max",1)):
                    row[prefix+label+"_us"] = f"{quantile(vec,p)/1000:.4f}"
            row.update(equal_tick_delta_us="",equal_tick_faster="",equal_tick_ties="")
            if code=="f":
                control = groups["e",part]
                differences = [median(a[-1])-median(b[-1]) for a,b in zip(batch,control,strict=True)]
                row.update(equal_tick_delta_us=f"{median(differences)/1000:.4f}",
                           equal_tick_faster=sum(d<0 for d in differences),equal_tick_ties=differences.count(0))
            results.append(row)
    return results


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()



def notes(rows,shared=False):
    summaries = {r["policy"]:r for r in rows if r["group"]=="combined"}
    text = ["# What does a dispatch cycle cost?", "",
            "The same 291 evaluation scenarios supply 159 natural and 132 burst releases. "
            "The unit below is one outer tick that issued at least one order. "
            "Each policy ran once for warm-up and four times in rotated, mirrored order.", "",
            "| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name,r in summaries.items():
        values = [f'{float(r[k+"_us"]):,.2f}' for k in ("p50","p95","p99","max")]
        text.append(f'| {name} | {r["ticks"]:,} | {r["calls"]:,} | '+
                    " | ".join(values)+f' | {r["over_1ms"]:,} |')
    text.append("")
    for name in ("Main38","Main39","Fixed39","NoFast40"):
        def change(key):
            a,b = (float(summaries[k][key+"_us"]) for k in ("Main40",name))
            return f"{100*(a-b)/b:+.2f}%"
        text.append(f'Compared with {name}, Main40 changed median time by {change("p50")}, '
                    f'P95 by {change("p95")} and P99 by {change("p99")}. Positive changes mean more time.')
        text.append("")
    eq = summaries["Main40"]
    text.extend([f'Main40 and NoFast40 issued the same batches at the same ticks. '
                 f'Main40 had a lower four-run median in {eq["equal_tick_faster"]:,} of '
                 f'{eq["ticks"]:,} paired ticks with {eq["equal_tick_ties"]:,} ties. '
                 f'The median paired difference (Main40 minus NoFast40) was {eq["equal_tick_delta_us"]} µs. '
                 'NoFast40 disables both the optimized scans and the vectorized 16-column matcher. '
                 'Their comparison measures the combined cost of both implementation choices.', "",
        'As a sensitivity check, take the median of the four readings for each dispatch tick, '
        'then compute the P99 of those medians. Results in microseconds are ' +
        ', '.join(f'{name} {float(summaries[name]["median4_p99_us"]):.2f}'
                  for name in ("Main38","Main39","Fixed39","NoFast40","Main40")) + '. '
        'This suppresses occasional slow calls. Use the raw percentiles above to assess those calls.',
        "", "The [initial timings](../initial/latency40.csv) predate the new matching path. "
        "They used the same sample in a separate run. Host load and code layout can affect every "
        "policy between runs. The comparisons above use the current run throughout.",
                 "", "## What the timer includes", "",
        "The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. "
        "It includes capacity, candidate selection, matching, route costs, any branch simulations, station "
        "admission and the complete plant update for that tick. The timer stops after this update. "
        "Nested simulations contribute to the outer time only. Ticks without assignments and work outside "
        "the episode loop are excluded.", "",
        "The [summary](latency40.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). "
        "It also reports percentiles of the four-run medians per tick, release groups and separate ticks "
        "with review work or without it (ordinary). Different policies can issue different numbers of batches. "
        "The measurements share scenarios and are dependent. The maximum is an observation on this host. "
        "It does not certify a deadline.", "",
        "The C++17 build uses `-O3 -ffp-contract=off -fopenmp`. One worker runs all cases, retaining SIMD "
        "directives for the optimized scans. This measurement used GCC 16.2.0 on Windows "
        "with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.",
        "", "## Reproduce", "",
        "With Python 3.10+ and its standard library, run `python -B v40/latency/check_cycles40.py` from "
        "the repository root. It verifies the [archived times](cycles40.csv.gz), 170,235 summary values "
        "against [the grid](../episodes40.csv.xz), the exact [timing sample](../clock40.csv.gz), issued orders "
        "and review steps. Each space-separated record stores tick, assigned count, branch steps and "
        "four nanosecond measurements. The instrumented executable checks final states, assignment times "
        "and tick identities against the warm-up.", "",
        "To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary "
        "copies and leaves the project sources untouched. Expect new times.", "",
        "```sh", "python -B v40/latency/measure40.py local-clock40-cycles.csv.gz",
        "python -B v40/latency/check_cycles40.py local-clock40-cycles.csv.gz", "```", ""])
    result = "\n".join(text)
    if not shared:
        return result.replace("## Reproduce", "For equal access to the fast paths, see the "
                              "[shared-kernel comparison](shared.md).\n\n## Reproduce")
    result = result.replace("What does a dispatch cycle cost?", "Dispatch cycles with shared kernels")
    result = result.replace("The same 291", "Every policy except NoFast40 can use the optimized scans "
                            "and the exact 16-column vectorized matching path under the same conditions. "
                            "The audit compares the dispatch ticks, batch sizes and review work "
                            "against the [primary run](README.md). The same 291")
    return (result.replace("](cycles40.csv.gz)","](shared_cycles40.csv.gz)")
            .replace("](latency40.csv)","](shared_latency40.csv)")
            .replace("](../clock40.csv.gz)","](../shared/clock40.csv.gz)")
            .replace("check_cycles40.py","check_cycles40.py --shared")
            .replace("measure40.py","measure40.py --shared"))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",nargs="?",type=Path)
    parser.add_argument("--shared",action="store_true",help="Check the common-kernel experiment")
    parser.add_argument("--write",action="store_true",help="Regenerate the archived summary")
    args=parser.parse_args()
    prefix = "shared_" if args.shared else ""
    default = HERE/(prefix+"cycles40.csv.gz")
    source = args.archive or default
    results = aggregate(read(source,args.shared))
    text = table(results)
    if source.resolve()==default.resolve():
        summary = HERE/(prefix+"latency40.csv")
        page = HERE/("shared.md" if args.shared else "README.md")
        for path,expected in ((summary,text),(page,notes(results,args.shared))):
            if args.write:
                path.write_text(expected,encoding="utf-8",newline="\n")
            else:
                check(expected==path.read_text(encoding="utf-8"),"Summary changed")
    else:
        check(not args.write,"Use a separate output for a new measurement")
    print("PASS 291 scenarios and 170,235 matched policy fields.")
    print(text,end="")


if __name__=="__main__":
    main()
