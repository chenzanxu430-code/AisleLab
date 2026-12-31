"""Audit or regenerate the C++ group-weight sensitivity study. Python 3.10+."""
import argparse
import csv
import gzip
import hashlib
import lzma
import math
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/"transfer"))
from run40 import compile40, parameters, check_files
from transfer40 import scenarios, extract, SHORT, counts, check
TABLE=HERE/"scales40.csv.gz"
SCALES=(0,25,50,75,100)


def edit(text,needle,replacement):
    check(text.count(needle)==1,"Unexpected V40 code at "+needle)
    return text.replace(needle,replacement)


def replay(args):
    check_files()
    with tempfile.TemporaryDirectory(dir=args.tmp) as d:
        temp=Path(d)
        compile40(temp,SimpleNamespace(cxx=args.cxx,serial=False))
        # Change the combined price in a temporary copy only.
        ref=temp/"reference.hpp"
        s=edit(ref.read_text("utf8"),"Candidate40 tune;","Candidate40 tune; int quarters=4;")
        s=edit(s,"add[j]+=gain;shift[j]+=gain;","gain=gain*quarters/4;add[j]+=gain;shift[j]+=gain;")
        ref.write_text(s,encoding="utf8")
        engine=(HERE.parent/"engine40.cpp").read_text("utf8")
        block=engine[engine.index("Output dispatch("):engine.index("string runOne(")]
        block=edit(block,"dispatch(const Job &job,char code)","scaled(const Job &job,char code,int q)")
        block=edit(block,"return p.execute();","p.quarters=q; return p.execute();")
        with (temp/"policy.hpp").open("a",encoding="utf8") as f:
            f.write("\nnamespace revision {\n"+block+"\n}\n")
        exe=temp/("balance.exe" if os.name=="nt" else "balance")
        subprocess.run([args.cxx,"-O3","-ffp-contract=off","-std=c++17","-fopenmp","-I",str(temp),
                        "-I",str(HERE.parent),"-I",str(ROOT/"v38"),str(HERE/"balance.cpp"),"-o",str(exe)],check=True)
        keys=temp/"keys"
        with keys.open("w") as f:
            print(parameters()[128,"Fixed35"],file=f)
            for key,eligible in scenarios().items():
                print(*key,int(eligible),file=f)
        raw=temp/"runs.csv"
        subprocess.run([str(exe),str(ROOT),str(keys),str(args.ledger),str(raw)],check=True,
                       env={**os.environ,"OMP_NUM_THREADS":str(args.workers)})
        with args.out.open("xb") as f,gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0,compresslevel=5) as gz:
            gz.write(raw.read_bytes().replace(b"\r\n",b"\n"))


HEADER="seed layout pulse percent finish vehicleJ facilityJ urgentSum p95 p99 over120 over240".split()
METRICS="rate wh rush_s p95_s p99_s".split()
RISK="over resolved persistent new both".split()


def values(finish,drive,facility,urgent,q95,q99):
    return (19200/finish,(drive/.9+facility)/691200,2*urgent,2*q95,2*q99)


def audit(path):
    keys=scenarios()
    rows=extract(SHORT)
    with (ROOT/"data/windows35.csv").open(encoding="utf-8-sig") as f:
        days={int(r["seed"]):int(r["day"]) for r in csv.DictReader(f)}
    with (ROOT/"data/holdout35.csv").open(encoding="utf-8-sig") as f:
        r=csv.reader(f)
        h=next(r)
        i,j=h.index("seed"),h.index("rush")
        urgent=defaultdict(int)
        for line in r:
            urgent[int(line[i])]+=int(line[j])
    results=defaultdict(lambda:defaultdict(list))
    events=defaultdict(lambda:[0]*5)
    with gzip.open(path,"rt",encoding="ascii",newline="") as file, \
            lzma.open(HERE.parent/"episodes40.csv.xz","rt",encoding="ascii",newline="") as grid:
        archive=csv.reader(file)
        check(next(archive)==HEADER,"Unexpected summary fields")
        original=csv.reader(grid)
        fields=next(original)
        loc={m:[fields.index(m+"_"+k) for k in ("finish","vehicleJ","facilityJ","rush","p95","p99",
                                                 "g_over120","g_over240")] for m in "vaf"}
        for (key,keep),base in zip(keys.items(),original,strict=True):
            s,l,p=key
            check(tuple(map(int,base[:4]))==(s,128,l,p),f"Wrong scenario {key}")
            if not keep:
                continue
            control={m:[float(base[k]) for k in loc[m]] for m in loc}
            lookup={cut:counts(rows.get(key,()),cut) for cut in (120,240)}
            for cut,k in ((120,6),(240,7)):
                check(all(len(lookup[cut][m])==control[m][k] for m in loc),f"Prior masks {key}")
            for tag in ("all",p):
                results[tag,"Main39"][days[s]].append(values(*control["v"][:6]))
            for pct in SCALES:
                line=next(archive)
                check(len(line)==12 and tuple(map(int,line[:4]))==(*key,pct),f"Pairing {key} {pct}")
                finish,drive,facility,rush,q95,q99=map(int,line[4:10])
                check(31<=q95<=q99<=finish and min(drive,facility)>0 and
                      31*urgent[s]<=rush<=urgent[s]*finish,f"KPI bounds {key} {pct}")
                point=(finish,drive,facility,rush/urgent[s],q95,q99)
                if pct in (0,100):
                    code="a" if pct==0 else "f"
                    check(all(abs(a-b)<1e-9 for a,b in zip(point,control[code][:6],strict=True)),
                          f"Endpoint mismatch {key} {pct}")
                for tag in ("all",p):
                    results[tag,pct][days[s]].append(values(*point))
                prev=0
                for cut,bits in ((120,line[10]),(240,line[11])):
                    mask=int(bits,16)
                    check(len(bits)==48 and 0<=mask<1<<192 and (cut==120 or mask&prev==mask),
                          f"ID mask mismatch {key} {pct}")
                    prev=mask
                    ref=lookup[cut]
                    if pct in (0,100):
                        check(mask==sum(1<<(i-1) for i in ref[code]),f"Endpoint IDs {key} {pct}")
                    old=sum(1<<(i-1) for i in ref["v"])
                    removed=(old&~mask).bit_count()
                    added=(mask&~old).bit_count()
                    remain=(old&mask).bit_count()
                    for tag in ("all",p):
                        vals=events[tag,pct,cut]
                        for k,v in enumerate((mask.bit_count(),removed,remain,added,removed>0 and added>0)):
                            vals[k]+=v
        check(next(archive,None) is None,"Extra summary records")
    output=[]
    for tag in ("all",0,1):
        for pct in ("Main39",*SCALES):
            each=results[tag,pct]
            daily=[tuple(map(fmean,zip(*v))) for v in each.values()]
            metrics=[fmean(c) for c in zip(*daily)]
            risks=[]
            for cut in (120,240):
                orig=events[tag,0,cut]
                total=orig[1]+orig[2]
                x=events[tag,pct,cut] if pct!="Main39" else [total,0,total,0,0]
                check(x[0]==x[2]+x[3] and total==x[1]+x[2],"Risk accounting")
                risks.extend(x)
            output.append([str(tag),str(pct),len(daily),sum(map(len,each.values())),*metrics,*risks])
    with (HERE.parent/"analysis/metrics40.csv").open(encoding="ascii") as f:
        cache={(r["pulse"],r["model"]):r for r in csv.DictReader(f) if r["scope"]=="test"}
    for row in output:
        tag,pct=row[:2]
        if tag!="all" and pct in ("Main39","0","100"):
            ref=cache[tag,{"0":"NoGroup40","100":"Main40","Main39":"Main39"}[pct]]
            check(all(abs(row[4+i]-float(ref[k]))<1e-8 for i,k in enumerate(METRICS)),"Date weighting")
    header=["pulse","percent","days","scenarios",*METRICS,
            *(k+str(c) for c in (120,240) for k in RISK)]
    lines=[header]+[[f"{v:.9f}" if isinstance(v,float) else str(v) for v in r] for r in output]
    with (HERE/"summary40.csv").open("r",encoding="ascii",newline="") as f:
        check(lines==list(csv.reader(f)),"Published summary differs")
    for row in lines:
        print(",".join(row))
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledger",type=Path,help="Complete V40 engine order ledger")
    p.add_argument("--out",type=Path,help="Fresh .csv.gz path")
    p.add_argument("--cxx",default="g++")
    p.add_argument("--tmp",type=Path)
    p.add_argument("--workers",type=int,default=8)
    args=p.parse_args()
    if bool(args.out)!=bool(args.ledger) or args.workers<1:
        p.error("Specify --ledger and --out together and use a positive number of workers")
    if args.ledger:
        check(not args.out.exists(),"Choose a fresh output path")
        replay(args)
    target=args.out or TABLE
    with gzip.open(target,"rb") as stream:
        check(hashlib.sha256(stream.read()).hexdigest()=="ea474170b1b40bab8852127a3c077dd5af9c35040959f30562b40b44b7651833",
              "Per-scenario records differ from the published study")
    audit(target)


if __name__=="__main__":
    main()
