"""Independent per-order audit on five selected windows.

Run python -B v39/analysis/verify_orders39.py from the project root. The
script reads published inputs and a separate exit ledger. No model is run.
"""
import csv
import gzip
import lzma
import math
from collections import defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT/"data"/"holdout35.csv"
EXITS = ROOT/"v39"/"case_orders39.csv"
GRID = ROOT/"v39"/"episodes39.csv.xz"
SEEDS = (974517,974189,973785,974507,972725)
SEED_TEXT = set(map(str,SEEDS))
CODES = "gmhpabcdv"
LINES = tuple(range(1,193))
KEYS = tuple(product(SEEDS,range(1,9),(0,1)))


def check(flag, message, location):
    if not flag:
        raise ValueError(f"{message} at {location}")


def originals(path=INPUT):
    result = {}
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        indices = [header.index(k) for k in ("seed","line","seconds","release","rush")]
        for row in reader:
            if row[indices[0]] not in SEED_TEXT:
                continue
            seed,line,sec,tick,urgent = (int(row[j]) for j in indices)
            key = seed,line
            check(key not in result and urgent in (0,1) and tick==(sec+45)//90,"Source task",key)
            result[key] = tick,urgent
    check(set(result)==set(product(SEEDS,LINES)),"Source coverage",path.name)
    return result


def read_exits(source,path=EXITS):
    cases = defaultdict(dict)
    with path.open(encoding="ascii",newline="") as f:
        reader = csv.reader(f)
        check(next(reader)==["seed","layout","pulse","id","release","rush",*CODES],
              "Exit file header",path.name)
        for row in reader:
            seed,layout,pulse,line,release,urgent,*exits = map(int,row)
            key = seed,layout,pulse
            tag = (*key,line)
            check(key in KEYS and line in LINES and line not in cases[key],"Order key",tag)
            old,priority = source[seed,line]
            expected = 52 if pulse and 8<=old<=51 else old
            check((release,urgent)==(expected,priority),"Order metadata",tag)
            check(len(exits)==len(CODES) and min(exits)>=release+31 and max(exits)<=4000,
                  "Invalid exits",tag)
            cases[key][line] = release,urgent,exits
    check(set(cases)==set(KEYS) and all(len(lines)==192 for lines in cases.values()),
          "Exit coverage",path.name)
    return cases


def read_grid(path=GRID):
    cases = {}
    with (lzma.open if path.suffix=='.xz' else gzip.open)(path,"rt",encoding="ascii",newline="") as f:
        fields = next(csv.reader([next(f)]))
        prefixes = tuple(seed+"," for seed in SEED_TEXT)
        reader = csv.reader(line for line in f if line.startswith(prefixes))
        check(fields[:4]==["seed","fleet","layout","pulse"] and len(set(fields))==len(fields),
              "Grid header",path.name)
        for row in reader:
            if row[0] not in SEED_TEXT:
                continue
            seed,fleet,layout,pulse = map(int,row[:4])
            key = seed,layout,pulse
            check(key in KEYS and key not in cases and len(row)==len(fields) and fleet==128,
                  "Grid key",key)
            cases[key] = dict(zip(fields,row))
    check(set(cases)==set(KEYS),"Unmatched cases",path.name)
    return cases


def service(exits,release,urgent):
    lag = [2*(t-r) for t,r in zip(exits,release,strict=True)]
    ordinary = sorted(t for t,p in zip(lag,urgent) if not p)
    fast = [t for t,p in zip(lag,urgent) if p]
    def q(p):
        # Ordinary nearest-rank percentiles, converted back to ticks.
        return ordinary[math.ceil(p*len(ordinary)/100)-1]//2
    return dict(finish=max(exits),rush=sum(fast)/(2*len(fast)),
                p95=q(95),p99=q(99),maximum=max(ordinary)//2)


def delays(exits,reference,urgent):
    extra = [2*(x-y) for x,y in zip(exits,reference,strict=True)]
    positive = [x for x in extra if x>0]
    negative = [-x for x in extra if x<0]
    worst = max(positive,default=0)
    result = dict(early=len(negative),late=len(positive),
                  lateRush=sum(x>0 and p for x,p in zip(extra,urgent)),
                  worst=worst//2,sumLate=sum(positive)//2,sumEarly=sum(negative)//2,
                  worstID=(extra.index(worst)+1) if worst else 0)
    for t in (10,24,60,120,240):
        result["over"+str(t)] = sum(x>t for x in positive)
    return result


def verify(rows,grid,key):
    release,urgent,orders = zip(*(rows[line] for line in LINES))
    outputs = dict(zip(CODES,zip(*orders)))
    for code,x in outputs.items():
        values = service(x,release,urgent)
        for ref in "gmhp":
            for k,v in delays(x,outputs[ref],urgent).items():
                values[ref+"_"+k] = v
        check(len(values)==53,"Recomputed fields",key)
        for suffix,value in values.items():
            name = code+"_"+suffix
            ok = (math.isclose(value,float(grid[name]),rel_tol=0,abs_tol=1e-10)
                  if suffix=="rush" else int(grid[name])==value)
            check(ok,"Order and episode disagree",(*key,name,value,grid[name]))


def examples(cases):
    # Prior peak cases were selected before V39. Retain the same window,
    # layout, release pattern, line and two original policy clocks.
    for seed,l,p,j,old,ref,extra in (
        (974517,5,0,13,1,0,344), (974517,5,1,13,1,0,366),
        (974189,5,0,93,2,0,320), (973785,5,0,133,2,1,312),
        (974507,5,1,42,2,0,306), (972725,1,1,139,2,1,294)):
        ready,urgent,exits = cases[seed,l,p][j]
        check(not urgent and 2*(exits[old]-exits[ref])==extra,
              "Selected V38 order changed",(seed,l,p,j))
        yield seed,l,p,j,*[2*(exits[i]-ready) for i in (0,1,2,3,8)]


def main():
    cases = read_exits(originals())
    grid = read_grid()
    for key in KEYS:
        verify(cases[key],grid[key],key)
    print("PASS 80 selected scenarios, 15360 order rows, 138240 exit times, 38160 summary checks.")
    print("These are same-order latencies in six previously selected development cases.")
    print("seed,layout,pulse,line,Carry36_s,Main37_s,Main38_s,Fixed38_s,Main39_s")
    for row in examples(cases):
        print(",".join(map(str,row)))


if __name__=="__main__":
    main()
