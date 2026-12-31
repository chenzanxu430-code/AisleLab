"""Check the V39 replay against four frozen controllers. Python 3.10+."""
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
V38 = ROOT/"v38"
GRID = HERE.parent/"episodes39.csv.xz"
CLOCK = HERE.parent/"clock39.csv.gz"
sys.dont_write_bytecode = True
sys.path.insert(0,str(V38/"analysis"))
from audit38 import (CORE, DATES, Delay, FIELDS as OLD, HEADER as OLD_HEADER, KEYS, LEDGER,
                     PREFIX as PRIOR, REPEATS, THRESHOLDS, audit_delay, load_inputs, require)

PREFIX = "gmhpabcdv"
NAMES = ("Carry36", "Main37", "Main38", "Fixed38", "NoPool39", "NoMatch39",
         "Fixed39", "NoRoute39", "Main39")
G, M, H, P, A, B, C, D, V = range(len(NAMES))
PRE = "pre95 pre99 premax pre120 pre180".split()
FIELDS = CORE+PRE+[r+"_"+k for r in PREFIX[:4] for k in LEDGER]
HEADER = KEYS+[p+"_"+k for p in PREFIX for k in FIELDS]
Record = namedtuple("Record",CORE+PRE+list(PREFIX[:4]))
INSPECTED = (974517,974189,973785,974507,972725)
COUNTS = {"all":(23664,19128), "dev":(3485,2824), "test":(20179,16304),
          "joint":(6792,5484), "inspected":(40,24)}


def development(seed,day,layout):
    return seed in INSPECTED or (day<=120 and layout<=5)


def rows(path,timed=False):
    with (lzma.open if path.suffix=='.xz' else gzip.open)(path,"rt",encoding="ascii",newline="") as file:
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
    old = V38/"episodes38.csv.gz"
    require(hashlib.sha256(old.read_bytes()).hexdigest()==
        "edb73ebe4d7f482876d8525fb89ac8c36b451d0dd9091cb2d4f495c7592d18de","V38 archive")
    with gzip.open(old,"rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        require(next(reader)==OLD_HEADER,"V38 columns")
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
        require(0<=x.reviews<=(3 if i in (G,M) else 0) and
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
            require(row[i:i+12]+row[i+17:i+41]==old[j:j+36],"V38 controller drift",key)
        seed,_,layout,p = key
        w = index[seed]
        duplicate = p and not w.changed
        if key in clock:
            timed = clock.pop(key)
            require(timed[:-9]==row,"Timing drift",key)
            times = tuple(map(int,timed[-9:]))
            require(min(times)>0,"Nonpositive duration",key)
            timing.append((p,development(seed,w.day,layout),duplicate,times))
        if duplicate:
            require(row==previous,"Unchanged burst drift",key)
            continue
        if not p:
            previous = row
        xs = decode(row)
        audit(key,w,tasks[seed],xs)
        yield key,w,tasks[seed],xs
    require(not clock,"Incomplete timing match")
