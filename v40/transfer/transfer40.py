"""Reproduce the original-ID delay comparison using Python 3.10+."""
import argparse
import csv
import gzip
import hashlib
import itertools
import lzma
from pathlib import Path
import sys
from collections import defaultdict

HERE = Path(__file__).resolve().parent
V40 = HERE.parent
ROOT = V40.parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(V40/"analysis"))
from audit40 import development, PREFIX, NAMES

HEADER = ["seed","layout","pulse","id","release","rush",*PREFIX]
SHORT = HERE/"crossings40.csv.gz"
LABEL = dict(zip(PREFIX,NAMES))
COMPARE = "vchabd"
LIMITS = (120,240)
FOCUS = {(974125,8,0):(111,136), (974189,5,0):(93,171), (972128,8,1):(157,)}


def check(ok,message):
    if not ok:
        raise ValueError(message)


def scenarios():
    keys = {}
    with (ROOT/"data/windows35.csv").open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            seed,day,changed = (int(row[k]) for k in ("seed","day","changed"))
            for layout,pulse in itertools.product(range(1,9),range(2)):
                keys[seed,layout,pulse] = (not development(seed,day,layout)
                                          and (not pulse or bool(changed)))
    check(len(keys)==47328 and sum(keys.values())==36437,"Unexpected evaluation split")
    return keys


def rebuild(source,target):
    """Stream the engine ledger, retaining only the union above 60 ticks."""
    keys = scenarios()
    header = (",".join(HEADER)+"\n").encode("ascii")
    with source.open("rb") as src, target.open("xb") as out:
        check(src.readline().rstrip()==header.rstrip(),"Unexpected engine header")
        with gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0,compresslevel=5) as gz:
            gz.write(header)
            for key,keep in keys.items():
                prefix = ("%d,%d,%d," % key).encode()
                for j in range(1,193):
                    row = src.readline()
                    values = row.split(b",")
                    if (len(values)!=15 or not row.startswith(prefix) or int(values[3])!=j
                            or int(values[13])!=int(values[14])):
                        raise ValueError(f"Unexpected row at {key} order {j}")
                    if keep and max(map(int,values[7:]))>int(values[6])+60:
                        gz.write(row.rstrip()+b"\n")
            check(not src.read(1),"Trailing rows")

def extract(path):
    cases = defaultdict(list)
    with gzip.open(path,"rt",encoding="ascii",newline="") as f:
        reader=csv.reader(f)
        check(next(reader)==HEADER,"Unexpected crossing header")
        for row in reader:
            seed,layout,pulse,line,release,rush,*z = map(int,row)
            key=seed,layout,pulse
            check(len(z)==9 and z[-1]==z[-2] and max(z)>z[0]+60 and min(z)>=release+31
                  and max(z)<=4000 and 1<=line<=192 and rush in (0,1),f"Bad exit {key} #{line}")
            check(not cases[key] or cases[key][-1][0]<line,f"Repeated or unordered ID {key}")
            cases[key].append((line,release,rush,z))
    return cases


def counts(rows,cut):
    return {m:{j for j,_,_,z in rows if z[i]-z[0]>cut//2} for i,m in enumerate(PREFIX)}


def summary(cases):
    stats = defaultdict(lambda:[0]*11)
    for key,items in cases.items():
        for cut in LIMITS:
            events=counts(items,cut)
            f=events["f"]
            for m in COMPARE:
                old=events[m]
                gone,stay,new=len(old-f),len(old&f),len(f-old)
                x=stats[cut,m]
                for i,k in enumerate([len(old),gone,stay,new,len(f),gone>0,new>0,
                                      gone>0 and new>0,gone>new,gone==new and gone>0,gone<new]):
                    x[i]+=k
    return stats


def show(stats):
    print("seconds,reference,old,resolved,persistent,new,Main40,with_resolutions,with_additions,both,net_fewer,changed_same_count,net_more")
    for cut in LIMITS:
        for m in COMPARE:
            print(cut,LABEL[m],*stats[cut,m],sep=",")

def groups():
    with (V40/"case_orders40.csv").open(newline="",encoding="ascii") as f:
        lines=defaultdict(list)
        for row in csv.DictReader(f):
            key=tuple(int(row[k]) for k in HEADER[:3])
            if key in FOCUS:
                lines[key].append((int(row["id"]),2*(int(row["f"])-int(row["v"]))))
    print("seed,layout,pulse,focal_delta_s,others_earlier,others_later,others_tied,others_saved_s,others_lost_s,others_net_delay_s,worst_other_id,worst_other_delta_s,all_net_delay_s")
    for key,focus in FOCUS.items():
        pairs=lines[key]
        check(sorted(j for j,_ in pairs)==list(range(1,193)),"Incomplete focus window")
        extra=sum(d for j,d in pairs if j in focus)
        rest=[(j,d) for j,d in pairs if j not in focus]
        shifts=[d for j,d in rest]
        saved=sum(-d for d in shifts if d<0)
        lost=sum(d for d in shifts if d>0)
        worst=max(rest,key=lambda item:item[1])
        print(*key,extra,sum(d<0 for d in shifts),sum(d>0 for d in shifts),shifts.count(0),
              saved,lost,lost-saved,*worst,extra+lost-saved,sep=",")


def verify(cases):
    keys=scenarios()
    check(set(cases)<=set(k for k,eligible in keys.items() if eligible),"Unexpected scenario")
    with lzma.open(V40/"episodes40.csv.xz","rt",encoding="ascii",newline="") as f:
        reader=csv.reader(f)
        fields=next(reader)
        cols=[fields.index(m+"_g_over"+str(cut)) for cut in LIMITS for m in PREFIX]
        for (key,keep),row in zip(keys.items(),reader,strict=True):
            seed,layout,pulse=key
            check(tuple(map(int,row[:4]))==(seed,128,layout,pulse),f"Unexpected key {key}")
            if not keep:
                continue
            rows=cases.get(key,())
            expected=[len(events[m]) for cut in LIMITS for events in [counts(rows,cut)] for m in PREFIX]
            check(expected==[int(row[i]) for i in cols],f"Threshold disagreement {key}")
    by_seed=defaultdict(dict)
    for (s,_,p),items in cases.items():
        for j,release,rush,z in items:
            check(by_seed[s].setdefault((j,p),(release,rush))==(release,rush),
                  f"Inconsistent source identity {s} {j} {p}")
    with (ROOT/"data/holdout35.csv").open(newline="",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            s,j,t,u=(int(row[k]) for k in ("seed","line","release","rush"))
            seen=by_seed.get(s)
            if not seen:
                continue
            for p in (0,1):
                tag=j,p
                if tag in seen:
                    check(seen.pop(tag)==(52 if p and 8<=t<52 else t,u),f"Source mismatch {s} {j}")
    check(not any(by_seed.values()),"Missing input order")
    print("PASS 36437 evaluation scenarios, 655866 policy and threshold counts")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger",type=Path,help="Full engine CSV with 47328 paired scenarios")
    parser.add_argument("--out",type=Path,help="Fresh .csv.gz file to build from --ledger")
    args=parser.parse_args()
    if bool(args.ledger)!=bool(args.out):
        parser.error("Provide both --ledger and --out")
    target=args.out or SHORT
    if args.ledger:
        rebuild(args.ledger,target)
    with gzip.open(target,"rb") as stream:
        digest=hashlib.sha256()
        for chunk in iter(lambda:stream.read(1048576),b""):
            digest.update(chunk)
    check(digest.hexdigest()=="59e5554c208b9cc814ea250878b21cb32d438615243349f1107f34f1acdaa59d",
          "Unexpected original-ID records or exit times")
    cases=extract(target)
    print(len(cases),"scenarios with crossings,",sum(map(len,cases.values())),"retained rows")
    show(summary(cases))
    groups()
    verify(cases)


if __name__=="__main__":
    main()
