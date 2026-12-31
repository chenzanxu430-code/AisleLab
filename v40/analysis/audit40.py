"""Check the V40 replay against four frozen controllers. Python 3.10+."""
import csv
import gzip
import lzma
import hashlib
import itertools
import math
import sys
from collections import namedtuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V39 = ROOT/"v39"
GRID = HERE.parent/"episodes40.csv.xz"
CLOCK = HERE.parent/"clock40.csv.gz"
sys.dont_write_bytecode = True
sys.path.insert(0,str(V39/"analysis"))
from audit39 import (CORE, DATES, Delay, FIELDS as OLD, HEADER as OLD_HEADER, KEYS, LEDGER,
                     PREFIX as PRIOR, REPEATS, THRESHOLDS, audit_delay, load_inputs, require)

PREFIX = "ghvcabdef"
NAMES = ("Carry36", "Main38", "Main39", "Fixed39", "NoGroup40", "NoSlack40",
         "NoRoute40", "NoFast40", "Main40")
G, H, V, C, A, B, D, E, F = range(len(NAMES))
PRE = "pre95 pre99 premax pre120 pre180".split()
FIELDS = CORE+PRE+[r+"_"+k for r in PREFIX[:4] for k in LEDGER]
HEADER = KEYS+[p+"_"+k for p in PREFIX for k in FIELDS]
Record = namedtuple("Record",CORE+PRE+list(PREFIX[:4]))
INSPECTED = (974517,974189,973785,974507,972725,974125,974833,972788,972128)
COUNTS = {"all":(23664,19128), "dev":(3512,2843), "test":(20152,16285),
          "joint":(6783,5478), "inspected":(72,48)}


def development(seed,day,layout):
    return seed in INSPECTED or (day<=120 and layout<=5)


def rows(path,timed=False):
    with (lzma.open if path.suffix==".xz" else gzip.open)(path,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        fields = HEADER+([p+"_ns" for p in PREFIX] if timed else [])
        header = next(reader)
        require(sorted(header)==sorted(fields),"Unexpected columns",path.name)
        order = None if fields==header else [header.index(k) for k in fields]
        for row in reader:
            require(len(row)==len(fields),"Bad record length",row[:4])
            if order:
                row = [row[i] for i in order]
            yield tuple(map(int,row[:4])),row[4:]


def decode(row):
    result = []
    for i in range(0,len(row),len(FIELDS)):
        fields = row[i:i+len(FIELDS)]
        vals = [*map(int,fields[:3]),float(fields[3]),*map(int,fields[4:])]
        ledgers = [Delay(*vals[j:j+12]) for j in range(17,65,12)]
        result.append(Record(*vals[:17],*ledgers))
    return result


def archive():
    old = V39/"episodes39.csv.xz"
    require(hashlib.sha256(old.read_bytes()).hexdigest()==
        "efc9a6e4a928a48dfb626cb5f3edadcdc15bb96af5012bd37aa3e3283899bb91","V39 archive")
    with lzma.open(old,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        require(next(reader)==OLD_HEADER,"V39 columns")
        yield from reader


def check_pre(x,ordinary,tag):
    require(0<=x.pre95<=x.pre99<=x.premax<=x.maximum and
            x.pre95<=x.p95 and x.pre99<=x.p99 and 0<=x.pre180<=x.pre120<=ordinary,
            "Invalid assignment waits",tag)
    for cutoff,count in ((60,x.pre120),(90,x.pre180)):
        # If the nearest-rank quantile exceeds the threshold, the number
        # above threshold is greater than the number strictly beyond its rank.
        require((x.premax>cutoff)==bool(count) and
                (x.pre95>cutoff)==(count>ordinary//20) and
                (x.pre99>cutoff)==(count>ordinary//100),"Wait threshold and rank",tag)


def audit(key,w,tasks,xs):
    for i,x in enumerate(xs):
        tag = (*key,NAMES[i])
        require(w.last+31<=x.finish<=x.clear<=4000 and x.vehicleJ>0 and x.facilityJ>0
                and 0<=64*x.wait<=x.vehicleJ and 31<=x.p95<=x.p99<=x.maximum<=x.finish
                and 31<=x.rush<=x.finish and math.isfinite(x.rush)
                and abs(x.rush*w.priority-round(x.rush*w.priority))<1e-8,"Physical bound",tag)
        require(0<=x.reviews<=(3 if i==G else 0) and
                x.reviews<=x.branches<=min(4,x.reviews*2) and
                x.branches<=x.steps<=min(800,x.branches*1800) and
                (x.reviews!=3 or x.branches==4),"Budget",tag)
        check_pre(x,192-w.priority,tag)
        for j,d in enumerate(x[-4:]):
            ref = xs[j]
            if i==j:
                require(not any(d),"Self comparison",tag)
                continue
            audit_delay(x,ref,d,w.priority,tasks,tag)
            require(x.g.sumEarly-x.g.sumLate==d.sumEarly-d.sumLate+ref.g.sumEarly-ref.g.sumLate,
                    "Inconsistent relative clocks",tag)
            if i<4:
                back = ref[-4+i]
                require((d.early,d.late,d.sumEarly,d.sumLate)==
                        (back.late,back.early,back.sumLate,back.sumEarly),
                        "Nonreciprocal controls",tag)


def episodes(timing):
    index,tasks = load_inputs()
    clock = {}
    if timing is not None:
        expected = itertools.product(list(index)[::127],(128,),range(1,9),(0,1))
        for k,(key,record) in zip(expected,rows(CLOCK,True),strict=True):
            require(k==key,"Timing key",k)
            clock[key] = record
    expected = itertools.product(index,(128,),range(1,9),(0,1))
    previous = None
    spans = [(i*len(FIELDS),4+PRIOR.index(code)*len(OLD)) for i,code in enumerate(PREFIX[:4])]
    for key,(new,row),old in zip(expected,rows(GRID),archive(),strict=True):
        require(key==new==tuple(map(int,old[:4])),"Unmatched key",key)
        for i,j in spans:
            require(row[i:i+41]==old[j:j+29]+old[j+41:j+53],"V39 controller drift",key)
        width = len(FIELDS)
        require(row[E*width:F*width]==row[F*width:],"Fast path changed an outcome",key)
        seed,_,layout,p = key
        w = index[seed]
        duplicate = p and not w.changed
        if key in clock:
            timed = clock.pop(key)
            require(timed[:-9]==row,"Timing drift",key)
            times = tuple(map(int,timed[-9:]))
            require(min(times)>0,"Nonpositive duration",key)
            timed_xs = decode(row)
            timing.append((p,development(seed,w.day,layout),duplicate,times,w.priority,timed_xs))
        if duplicate:
            require(row==previous,"Unchanged burst drift",key)
            continue
        if not p:
            previous = row
        xs = decode(row)
        audit(key,w,tasks[seed],xs)
        yield key,w,tasks[seed],xs
    require(not clock,"Incomplete timing match")
