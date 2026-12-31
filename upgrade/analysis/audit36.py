"""Independent checks on matched V36 policy summaries and the V35 baseline."""
import csv
import gzip
import hashlib
import json
import math
from collections import namedtuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOG = HERE.parent / "bench" / "episodes36.csv.gz"
OLD = ROOT / "benchmark" / "episodes.csv.gz"
POLICIES = ("Fixed35", "Cache36", "Free36", "Carry36")
PREFIXES = ("f_", "c_", "u_", "g_")
KEYS = ("seed", "fleet", "layout", "pulse")
FIELDS = ("finish", "vehicleJ", "facilityJ", "rush", "p95", "p99", "maximum",
          "reviews", "steps", "overrides", "eligible", "work", "hits", "saved",
          "spent", "attempt", "accept", "timeout", "early", "late", "lateRush",
          "worst", "sumLate", "sumEarly", "same")
Trace = namedtuple("Trace", FIELDS)
Window = namedtuple("Window", "day extra clean outage changed priority last")
KEY_COUNT = 2958 * 2 * 8 * 2
SCORED = (2958 + 2391) * 2 * 8


def require(ok, label, key=None):
    if not ok:
        raise ValueError(f"{label} at {key}" if key is not None else label)


def input_hashes():
    frozen = json.loads((ROOT / "benchmark" / "provenance.json").read_text("utf-8"))["sha256"]
    for path in (OLD, ROOT / "data" / "windows35.csv", ROOT / "data" / "holdout35.csv"):
        name = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if path.suffix != ".gz":
            data = data.replace(b"\r\n", b"\n")
        require(hashlib.sha256(data).hexdigest() == frozen[name], "Changed V35 input", name)


def demand():
    """Use the window index for trading dates and the task file for class counts."""
    index = {}
    with (ROOT / "data" / "windows35.csv").open(encoding="utf-8-sig", newline="") as wf, \
         (ROOT / "data" / "holdout35.csv").open(encoding="utf-8-sig", newline="") as tf:
        tasks = csv.reader(tf)
        next(tasks)
        for i, row in enumerate(csv.DictReader(wf), 1):
            seed, day, extra, clean, outage, changed = (
                int(row[k]) for k in ("seed", "day", "extra", "clean", "outages", "changed"))
            require(seed == 972000+i and 0 <= clean <= extra <= 1, "Window index", seed)
            priority, moved, last = 0, 0, 0
            for j in range(1, 193):
                s, number, line, sec, t, _, _, _, urgent = map(int, next(tasks))
                require((s, number, line) == (seed, i, j) and urgent in (0, 1)
                        and t >= last and t == (sec+45)//90, "Task sequence", (seed, j))
                moved += 8 <= t < 52
                priority += urgent
                last = t
            require(moved == changed and 0 < priority < 192, "Release or priority count", seed)
            index[seed] = Window(day, extra, clean, outage, changed, priority, last)
        require(next(tasks, None) is None and len(index) == 2958, "Incomplete window coverage")
    require(len({w.day for w in index.values()}) == 484 and
            len({w.day for w in index.values() if w.changed}) == 473 and
            sum(bool(w.changed) for w in index.values()) == 2391, "Trading date totals")
    return index


def parse(values):
    return tuple(map(int, values[:3])) + (float(values[3]),) + tuple(map(int, values[4:]))


def original(index):
    reference = {}
    with gzip.open(OLD, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        require(tuple(next(reader)) == KEYS + ("method",) + FIELDS[:12], "V35 schema")
        for row in reader:
            if row[4] == "Fixed35":
                key = tuple(map(int, row[:4]))
                s, n, l, p = key
                require(s in index and n in (32, 128) and 1 <= l <= 8 and p in (0, 1)
                        and key not in reference, "Invalid or duplicate V35 key", key)
                reference[key] = parse(row[5:])
    require(len(reference) == KEY_COUNT, "V35 grid incomplete")
    return reference


def metrics(x):
    """Place the six service/energy metrics first. Time outputs use seconds."""
    rate = 19200 / x.finish
    wh = (x.vehicleJ / .9 + x.facilityJ) / (3600 * 192)
    value = rate - 26*(wh-8.4) - 1.3*(x.rush-66) - .48*(x.p95-175)
    return (rate, wh, 2*x.rush, 2*x.p95, 2*x.p99, 2*x.maximum, value,
            x.steps, x.work, 2*x.reviews-x.hits, x.reviews, x.hits, x.saved, x.spent)


def costs(x, priority):
    """All six costs minimize. Integer numerators avoid floating tie ambiguity."""
    return (x.finish, 10*x.vehicleJ + 9*x.facilityJ, round(x.rush * priority),
            x.p95, x.p99, x.maximum)


def check_record(x, w, key):
    require(min(x) >= 0 and x.vehicleJ and x.facilityJ and w.last+31 <= x.finish <= 4000
            and 31 <= x.p95 <= x.p99 <= x.maximum <= x.finish
            and 31 <= x.rush <= x.finish and math.isfinite(x.rush), "Physical bounds", key)
    ticks = x.rush * w.priority
    require(abs(ticks-round(ticks)) < 1e-8, "Non-integral urgent delay sum", key)
    require(x.attempt <= 1 and x.accept + x.timeout <= x.attempt and x.same <= 1
            and x.overrides <= x.reviews <= min(3, x.eligible) and x.eligible <= 16
            and x.hits <= min(2, x.reviews), "Review counts", key)
    arms = 2*x.reviews - x.hits
    require(0 <= arms <= 4 and arms <= x.steps <= 1800*arms and
            arms <= x.work <= 16*arms and x.spent <= x.saved <= 1800 and
            bool(x.spent) == bool(x.attempt), "Physical branch budget", key)
    require(x.early+x.late <= 192 and x.lateRush <= min(x.late, w.priority)
            and x.late-x.lateRush <= 192-w.priority
            and x.same == (x.early+x.late == 0), "Order counts", key)
    require(x.early <= x.sumEarly <= 4000*x.early and x.worst <= x.finish-31
            and bool(x.late) == bool(x.worst) and
            x.worst+max(x.late-1, 0) <= x.sumLate <= x.worst*x.late,
            "Order delay totals", key)


def audit(key, w, policies, archived):
    f, c, u, g = policies
    for m, x in zip(POLICIES, policies):
        check_record(x, w, (*key, m))
    require(f[:3] == archived[:3] and abs(f.rush-archived[3]) < 1e-9 and
            f[4:12] == archived[4:], "Fixed35 differs from archived replay", key)
    require(f.same and not any(f[12:18]) and f.reviews == min(2, f.eligible)
            and f.work % 2 == 0, "Fixed35 counters", key)
    require(c.same and c[:8] == f[:8] and c[9:11] == f[9:11] and
            not any(c[14:18]), "Cache36 changed the reference outcome", key)
    require(c.hits == (f.reviews == 2) and bool(c.saved) == bool(c.hits) and
            c.steps+c.saved == f.steps, "Incorrect cached continuation", key)
    second = f.work-c.work
    if c.hits:
        first = f.work//2 - second
        require(1 <= second < first <= 16, "Cached branch work", key)
    else:
        require(second == 0, "Work saved without a hit", key)
    require(u[12:16] == g[12:16] and u.timeout == g.timeout and u.steps == g.steps
            and u.work == g.work, "Unmatched third-review cost", key)
    require(g.accept == (u.accept and u.worst <= 5 and u.lateRush == 0),
            "Incorrect per-order decision", key)
    require(g.worst <= 5 and g.lateRush == 0, "Carry36 delayed an order beyond its limit", key)
    if g.accept == u.accept:
        require(u == g, "Identical decisions produced different results", key)
    before = costs(f, w.priority)
    for m, x in (("Free36", u), ("Carry36", g)):
        tag = (*key, m)
        require(x.saved == c.saved and x.hits == c.hits+x.attempt and
                x.reviews == f.reviews+x.attempt and x.overrides == f.overrides+x.accept and
                x.steps == c.steps+x.spent <= f.steps, "Extra review accounting", tag)
        require((not x.attempt and x.work == c.work) or
                (x.attempt and c.hits and 1 <= x.work-c.work < second),
                "Extra branch work", tag)
        require(not x.timeout or x.spent == x.saved, "Incomplete timeout charge", tag)
        require(all(a <= b for a, b in zip(costs(x, w.priority), before)),
                "A protected metric got worse", tag)
        if x.same:
            require(x.finish == f.finish and x[3:7] == f[3:7], "Contradictory delivery flag", tag)
        if x.accept:
            require(metrics(x)[6] > metrics(f)[6]+1e-8, "No utility gain on acceptance", tag)
        else:
            require(x.same and x[:7] == f[:7] and x.eligible == f.eligible,
                    "Unaccepted proposal changed the outcome", tag)


def episodes():
    """Read in any order. Verify even the unmodified bursts before excluding them."""
    input_hashes()
    index = demand()
    reference = original(index)
    twins = {}
    count = 0
    with gzip.open(LOG, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        head = next(reader)
        names = list(KEYS) + [p+k for p in PREFIXES for k in FIELDS]
        require(sorted(names) == sorted(head), "V36 schema")
        positions = [[head.index(p+k) for k in FIELDS] for p in PREFIXES]
        keycols = [head.index(k) for k in KEYS]
        for row in reader:
            require(len(row) == len(names), "V36 field count")
            key = tuple(int(row[i]) for i in keycols)
            require(key in reference, "Unknown or duplicate V36 scenario", key)
            w = index[key[0]]
            policies = tuple(Trace(*parse([row[i] for i in cols])) for cols in positions)
            audit(key, w, policies, reference.pop(key))
            if not w.changed:
                anchor = twins.pop(key[:3], None)
                if anchor is None:
                    twins[key[:3]] = policies
                else:
                    require(anchor == policies, "Unchanged burst drift", key)
                if key[3]:
                    continue
            count += 1
            yield key, w, policies
    require(not reference and not twins and count == SCORED, "Incomplete V36 grid")
