"""Stream a synchronized V37/V38 replay audit. Python 3.10+ standard library."""
import csv
import gzip
import hashlib
import itertools
import json
import math
import sys
from collections import namedtuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/"upgrade"/"analysis"))
from audit36 import demand, input_hashes, require

V37 = ROOT/"v37"
GRID = HERE.parent/"episodes38.csv.gz"
CLOCK = HERE.parent/"clock38.csv.gz"
CALENDAR = ROOT/"data"/"source35.json"
DATES = json.loads(CALENDAR.read_text("utf-8-sig"))["dayDates"]
PREFIX = "gmadrpfh"
NAMES = ("Carry36", "Main37", "NoReview38", "NoGuard38", "NoRoute38",
         "Fixed38", "FullReview38", "Main38")
G, M, A, D, R, P, F, H = range(len(NAMES))
KEYS = "seed fleet layout pulse".split()
CORE = "finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches wait clear".split()
LEDGER = ("early late lateRush worst sumLate sumEarly over10 over24 over60 "
          "over120 over240 worstID").split()
FIELDS = CORE + [r+"_"+k for r in "gm" for k in LEDGER]
HEADER = KEYS+[p+"_"+k for p in PREFIX for k in FIELDS]
Record = namedtuple("Record", CORE+["g","m"])
Delay = namedtuple("Delay", LEDGER)
THRESHOLDS = (5, 12, 30, 60, 120)  # seconds divided by two
BLIND_SPOT = 974517
REPEATS = 4
COUNTS = {"all":(23664,19128), "dev":(3453,2808), "test":(20211,16320),
          "joint":(6804,5490)}


def development(seed, day, layout):
    return seed == BLIND_SPOT or (day <= 120 and layout <= 5)


def load_inputs():
    input_hashes()
    for path, digest in (
        (V37/"episodes37.csv.gz","90c86acb8e603d364c6b37b9d22e96163ec5a5922f1030318bef2f0d442c9f2b"),
        (V37/"episodes37-diagnostics.csv.gz","a6949af3f1740b7b628b5c3168f36391af174963b5e2c3b47f352b94b99295cc"),
        (CALENDAR,"2117fe6bfc336ca415140c9fd7c24c11edc94604bf250cd0f8a4f79c37e9fe6b")):
        data = path.read_bytes()
        if path == CALENDAR:
            data = data.replace(b"\r\n",b"\n")
        require(hashlib.sha256(data).hexdigest()==digest, "Changed source", path.name)
    index = demand()
    # Preserve 1-based order IDs when testing the feasibility of the maximum.
    with (ROOT/"data"/"holdout35.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        tasks = {seed:[None]+[(int(r[4]),int(r[8])) for r in itertools.islice(rows,192)]
                 for seed in index}
    return index, tasks


def rows(path, timed=False):
    with gzip.open(path, "rt", encoding="ascii", newline="") as file:
        reader = csv.reader(file)
        fields = HEADER+([p+"_ns" for p in PREFIX] if timed else [])
        require(next(reader)==fields, "Unexpected columns", path.name)
        for row in reader:
            require(len(row)==len(fields), "Bad record length", row[:4])
            yield tuple(map(int,row[:4])), row[4:]


def archive():
    with gzip.open(V37/"episodes37.csv.gz","rt",encoding="ascii",newline="") as f, \
         gzip.open(V37/"episodes37-diagnostics.csv.gz","rt",encoding="ascii",newline="") as g:
        grid, diag = csv.reader(f), csv.reader(g)
        fields, aux = next(grid), next(diag)
        starts = [fields.index(p+"_finish") for p in "gm"]
        waits = [aux.index(p+"_wait") for p in "gm"]
        delta = fields.index("m_gEarly")
        for old, note in zip(grid,diag,strict=True):
            key = tuple(map(int,old[:4]))
            require(tuple(map(int,note[:3]))==(key[0],*key[2:]), "V37 key", key)
            yield key, tuple(old[i:i+10]+[note[j]] for i,j in zip(starts,waits)), old[delta:delta+6]


def decode(row):
    result = []
    for i in range(0,len(row),len(FIELDS)):
        fields = row[i:i+len(FIELDS)]
        values = [*map(int,fields[:3]),float(fields[3]),*map(int,fields[4:])]
        result.append(Record(*values[:12],Delay(*values[12:24]),Delay(*values[24:])))
    return result


def audit_delay(x, ref, d, priority, tasks, tag):
    """Check ledger bounds, including tight aggregate bounds for delay bins."""
    require(min(d)>=0 and d.early+d.late<=192 and d.lateRush<=min(priority,d.late)
            and d.late-d.lateRush<=192-priority and d.early<=d.sumEarly<=d.early*ref.finish,
            "Order counts", tag)
    if not d.late:
        require(not (d.worst or d.sumLate or any(d[6:])), "Spurious delay", tag)
    else:
        require(1<=d.worstID<=192 and d.worst>=1, "Peak record", tag)
        release, urgent = tasks[d.worstID]
        if tag[3] and 8 <= release < 52:
            release = 52
        require(release+31+d.worst<=x.finish and
                (d.lateRush if urgent else d.late-d.lateRush)>0,
                "Infeasible peak order", tag)
        bound = x.maximum if not urgent else round(x.rush*priority)-31*(priority-1)
        require(d.worst+31<=bound, "Peak exceeds class latency bound", tag)
        # Each occupied bin (lower, upper] admits integral amounts in that
        # range. At least one delay must equal the reported maximum.
        prev, bottom, least, most = d.late, 0, 0, 0
        for high, count in zip(THRESHOLDS,d[6:11]):
            require(count<=prev and bool(count)==(d.worst>high), "Threshold count", tag)
            if d.worst<=high:
                break
            least += (prev-count)*(bottom+1)
            most += (prev-count)*high
            prev, bottom = count, high
        least += d.worst+(prev-1)*(bottom+1)
        most += prev*d.worst
        require(least<=d.sumLate<=most, "Threshold mass", tag)
    rush = round((x.rush-ref.rush)*priority)
    require(d.lateRush-d.sumEarly<=rush<=min(d.worst*d.lateRush,d.sumLate-d.late+d.lateRush),
            "Urgent sum", tag)
    for i in (0,4,5,6):
        require(-d.sumEarly<=x[i]-ref[i]<=d.worst, "Rank or final exit", tag)


def audit(key, w, tasks, xs):
    g, m, a, _, _, _, f, h = xs
    require(not any(g.g) and not any(m.m) and
            (m.g.early,m.g.late,m.g.sumEarly,m.g.sumLate)==
            (g.m.late,g.m.early,g.m.sumLate,g.m.sumEarly), "Inverted controls", key)
    require(m.reviews or m==a, "Review-free Main37 mismatch", key)
    require(f.reviews or f==h, "Review-free FullReview38 mismatch", key)
    for i,x in enumerate(xs):
        tag = (*key,NAMES[i])
        require(w.last+31<=x.finish<=x.clear<=4000 and x.vehicleJ>0 and x.facilityJ>0
                and 0<=64*x.wait<=x.vehicleJ and 31<=x.p95<=x.p99<=x.maximum<=x.finish
                and 31<=x.rush<=x.finish and math.isfinite(x.rush)
                and abs(x.rush*w.priority-round(x.rush*w.priority))<1e-8, "Physical bound", tag)
        require(0<=x.reviews<=(3 if i in (G,M,F) else 0) and
                x.reviews<=x.branches<=min(4,x.reviews*2) and
                x.branches<=x.steps<=min(800,x.branches*1800) and
                (x.reviews!=3 or x.branches==4), "Budget", tag)
        audit_delay(x,g,x.g,w.priority,tasks,tag)
        audit_delay(x,m,x.m,w.priority,tasks,tag)
        require(x.g.sumEarly-x.g.sumLate == x.m.sumEarly-x.m.sumLate+m.g.sumEarly-m.g.sumLate,
                "Net advance against both controls", tag)
        if not (m.g.late or m.g.early):
            require(x.m==x.g, "Equal reference clocks", tag)


def episodes(timing):
    index, tasks = load_inputs()
    clock = {}
    if timing is not None:
        sampled = list(index)[::127]
        expected = itertools.product(sampled,(128,),range(1,9),(0,1))
        for k,(key,record) in zip(expected,rows(CLOCK,True),strict=True):
            require(k==key, "Timing key", k)
            clock[key] = record
    expected = itertools.product(index,(128,),range(1,9),(0,1))
    previous = None
    for key, (new, row), (old, controls, ledger) in zip(expected,rows(GRID),archive(),strict=True):
        require(key==new==old, "Unmatched key", key)
        seed, _, layout, p = key
        w = index[seed]
        for j, record in zip((0,len(FIELDS)),controls):
            require(row[j:j+11]==record, "Baseline drift", key)
        require(row[len(FIELDS)+12:len(FIELDS)+18]==ledger, "Main37 delay drift", key)
        duplicate = p and not w.changed
        if key in clock:
            timed = clock.pop(key)
            require(timed[:-8]==row, "Timing differs from grid", key)
            times = tuple(map(int,timed[-8:]))
            require(min(times)>0, "Nonpositive elapsed time", key)
            timing.append((p,development(seed,w.day,layout),duplicate,times))
        if duplicate:
            require(row==previous,"Unchanged burst drift",key)
            continue
        if not p:
            previous = row
        xs = decode(row)
        audit(key,w,tasks[seed],xs)
        yield key,w,tasks[seed],xs
    require(not clock, "Incomplete timing match")
