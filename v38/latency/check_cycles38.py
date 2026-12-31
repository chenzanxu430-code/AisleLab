"""Verify the dispatch timing archive and recompute quantiles without compiling."""
import argparse
import csv
import gzip
import hashlib
import io
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
from measure38 import HERE,V38,NAMES,selection,check


def retained(keys):
    wanted = set(keys)
    with gzip.open(V38/"episodes38.csv.gz","rt",encoding="ascii",newline="") as f:
        reader = csv.reader(f)
        fields = next(reader)
        cols = list(range(4))+[i for i,k in enumerate(fields) if k[:2] in ("g_","m_","h_")]
        result = {}
        for r in reader:
            k = tuple(map(int,r[:4]))
            if k in wanted:
                check(k not in result,"Duplicate scenario")
                result[k] = [r[i] for i in cols]
    check(len(cols)==112 and set(result)==wanted,"Replay coverage")
    return [fields[i] for i in cols],result


def read(path):
    keys = selection()
    fields,ref = retained(keys)
    groups = defaultdict(list)
    with gzip.open(path,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        check(next(reader)==fields+[p+"_cycles" for p in NAMES],"Timing header")
        for k,row in zip(keys,reader,strict=True):
            check(row[:-3]==ref[k],f"Trial outcome drift at {k}")
            data = dict(zip(fields,row))
            for code,times in zip(NAMES,row[-3:]):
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
                check(code=="h" and part=="review","Missing group")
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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",nargs="?",default=HERE/"cycles38.csv.gz",type=Path)
    parser.add_argument("--write",action="store_true",help="Regenerate the archived summary")
    args=parser.parse_args()
    results = aggregate(read(args.archive))
    text = table(results)
    if args.archive.resolve()==(HERE/"cycles38.csv.gz").resolve():
        digest = hashlib.sha256(gzip.decompress(args.archive.read_bytes())).hexdigest()
        check(digest=="27cd09a09f9f249d08a557485ec9b90c2cb93cbce7f871dc05130aca39550a52",
              "Timing payload changed")
        summary = HERE/"latency38.csv"
        if args.write:
            summary.write_text(text,encoding="ascii",newline="\n")
        else:
            check(text==summary.read_text(encoding="ascii"),"Summary changed")
    else:
        check(not args.write,"Use a separate output for a new measurement")
    print("PASS 297 scenarios and 32,076 matched policy fields.")
    print(text,end="")


if __name__=="__main__":
    main()
