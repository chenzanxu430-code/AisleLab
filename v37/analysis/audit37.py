"""Offline audit of V37 scenarios and the frozen V36 controls. Python 3.10+."""
import csv
import gzip
import hashlib
import math
import sys
from collections import namedtuple
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = ROOT / "upgrade" / "bench" / "episodes36.csv.gz"
SOURCE = HERE.parent / "episodes37.csv.gz"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "upgrade" / "analysis"))
from audit36 import demand, input_hashes, require

POLICIES = ("Fixed35", "Carry36", "AdaptOnly37", "NoRush37", "NoEnergy37",
            "FixedCap37", "Main37", "Tight37")
PREFIXES = "fgahetmb"
F, G, A, H, E, T, M, B = range(len(POLICIES))
KEYS = ("seed", "fleet", "layout", "pulse")
FIELDS = ("finish", "vehicleJ", "facilityJ", "rush", "p95", "p99", "maximum",
          "reviews", "steps", "branches", "attempt", "accept", "timeout", "cap",
          "early", "late", "lateRush", "worst", "sumLate", "sumEarly",
          "gEarly", "gLate", "gLateRush", "gWorst", "gSumLate", "gSumEarly",
          "candEarly", "candLate", "candWorst", "candRush", "candFinish", "candSix")
Record = namedtuple("Record", FIELDS)
Ledger = namedtuple("Ledger", "early late urgent worst delay advance")
RAW = 2958 * 8 * 2
SCORED = (2958 + 2391) * 8
OLD = FIELDS[:9] + FIELDS[10:13] + FIELDS[14:20]


def require_close(actual, expected, tag):
    require(abs(actual-expected) < 1e-8, "Numeric disagreement", tag)


def parse(items):
    return tuple(map(int, items[:3])) + (float(items[3]),) + tuple(map(int, items[4:]))


def archived():
    # Read only the older 128-robot rows. The full prior study has its own audit.
    require(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() ==
            "068a0684932c2ea78aa0c2a6af07f8f1832324c577aa23f0df8ffb45d5494d7e",
            "Changed V36 archive")
    with gzip.open(ARCHIVE, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        cols = [[header.index(p+"_"+k) for k in (*OLD, "hits")] for p in "fgu"]
        table = {}
        for line in reader:
            if line[1] == "128":
                key = tuple(map(int, line[:4]))
                require(key not in table, "Duplicate V36 key", key)
                table[key] = tuple(parse([line[j] for j in col]) for col in cols)
    require(len(table) == RAW, "V36 grid incomplete")
    return table


def values(r):
    # The first six entries are the service and energy measures.
    rate = 19200 / r.finish
    wh = (r.vehicleJ / .9 + r.facilityJ) / (3600 * 192)
    utility = rate - 26*(wh-8.4) - 1.3*(r.rush-66) - .48*(r.p95-175)
    return (rate, wh, 2*r.rush, 2*r.p95, 2*r.p99, 2*r.maximum, utility,
            r.steps, r.branches, r.reviews, 2*r.finish)


def costs(r, urgent):
    # Integer comparisons make a tie independent of unit conversion and rounding.
    return (r.finish, 10*r.vehicleJ + 9*r.facilityJ, round(r.rush*urgent),
            r.p95, r.p99, r.maximum)


def delay(r, model):
    if model == F:
        return Ledger(*r[14:20])
    if model == G:
        return Ledger(*r[20:26])
    raise ValueError("Order ledgers only cover Fixed35 and Carry36")


def audit_delta(x, ref, d, urgent, tag):
    require(min(d) >= 0 and d.early + d.late <= 192 and
            d.urgent <= min(urgent, d.late) and d.late-d.urgent <= 192-urgent,
            "Invalid delay counts", tag)
    require(d.early <= d.advance <= d.early*4000 and
            bool(d.late) == bool(d.worst) and
            d.worst + max(0, d.late-1) <= d.delay <= d.late*d.worst,
            "Invalid delay amounts", tag)
    change = round((x.rush-ref.rush)*urgent)
    require(d.urgent-d.advance <= change <= min(d.worst*d.urgent, d.delay-d.late+d.urgent),
            "Inconsistent urgent sum", tag)
    for k in (0, 4, 5, 6):
        # The change in any empirical quantile is bounded by the largest
        # per-order increase and the sum of decreases.
        require(-d.advance <= x[k]-ref[k] <= d.worst, "Inconsistent rank or exit", tag)


def limit(candidate):
    return min(12, max(0, 2*candidate.candFinish) + candidate.candEarly//8)


def audit_gate(i, x, tag):
    require(x.attempt in (0, 1) and x.timeout in (0, 1) and x.accept in (0, 1)
            and x.candSix in (0, 1) and x.accept+x.timeout <= x.attempt,
            "Review flags", tag)
    complete = x.attempt and not x.timeout
    fixed = i in (G, T)
    cap = 5 if fixed and x.attempt else limit(x) if complete else -1
    require(x.cap == cap, "Wrong gate threshold", tag)
    if not complete:
        require(not any(x[26:]), "Candidate without completed trial", tag)
        return
    require(min(x.candEarly, x.candLate, x.candWorst, x.candRush) >= 0 and
            x.candWorst <= x.candLate <= 192*x.candWorst and x.candRush <= x.candLate
            and -x.candWorst <= x.candFinish <= x.candEarly,
            "Candidate ledger inconsistent", tag)
    require(not x.candSix or x.candFinish >= 0, "Faster test failed", tag)
    passes = (x.candSix and not x.candRush and x.candWorst <= cap and
              (fixed or x.candLate <= x.candEarly))
    require(x.accept == int(passes), "Decision disagrees with gate", tag)


def audit_record(i, x, w, tag):
    require(0 < x.vehicleJ and 0 < x.facilityJ and w.last+31 <= x.finish <= 4000
            and 31 <= x.p95 <= x.p99 <= x.maximum <= x.finish
            and 31 <= x.rush <= x.finish and math.isfinite(x.rush),
            "Physical bounds", tag)
    require_close(x.rush*w.priority, round(x.rush*w.priority), tag)
    require(0 <= x.attempt <= x.reviews <= 3 and 0 <= x.branches <= 4 and
            x.branches <= x.steps <= min(800, x.branches*1800),
            "Review budget", tag)
    require(x.attempt == int(x.reviews == 3) and bool(x.reviews) == bool(x.branches)
            and x.reviews <= x.branches <= 2*x.reviews and (not x.attempt or x.branches == 4),
            "Branch count does not match reviews", tag)
    audit_gate(i, x, tag)


def check_base(x, old, tag):
    direct = x[:9] + x[10:13] + x[14:20]
    require(direct[:3] == old[:3] and direct[4:] == old[4:-1] and
            x.branches == 2*x.reviews-old[-1], "V36 replay differs", tag)
    require_close(x.rush, old[3], tag)


def decision_pair(base, alt, w, tag):
    require(base[7:11] == alt[7:11] and base.timeout == alt.timeout and
            base[26:] == alt[26:], "Gate comparison changed work or candidate", tag)
    if base.accept == alt.accept:
        require(base[:7] == alt[:7] and base[14:26] == alt[14:26],
                "Matching gate decisions differ", tag)
    else:
        candidate, default = (base, alt) if base.accept else (alt, base)
        require(all(a <= b for a, b in zip(costs(candidate, w.priority), costs(default, w.priority)))
                and values(candidate)[6] > values(default)[6]+1e-8,
                "Forced alternative failed protected metrics", tag)
        require(default.finish-candidate.finish == candidate.candFinish,
                "Wrong change in last exit", tag)
        for ref in (F, G):
            c, d = delay(candidate, ref), delay(default, ref)
            require((c.advance-c.delay) - (d.advance-d.delay) ==
                    candidate.candEarly-candidate.candLate, "Candidate net time", tag)


def check_key(key, xs, w, old):
    f, g, a, h, e, t, m, b = xs
    for i, x in enumerate(xs):
        tag = (*key, POLICIES[i])
        audit_record(i, x, w, tag)
        for ref in (F, G):
            audit_delta(x, xs[ref], delay(x, ref), w.priority, tag)
        df, dg, gf = delay(x, F), delay(x, G), delay(g, F)
        require(df.advance-df.delay == (dg.advance-dg.delay) + (gf.advance-gf.delay),
                "Relative clocks inconsistent", tag)
        require(abs(df.early+df.late-dg.early-dg.late) <= gf.early+gf.late
                <= df.early+df.late+dg.early+dg.late, "Exit counts inconsistent", tag)
        if not gf.early and not gf.late:
            require(df == dg, "Reference order ties disagree", tag)

    for i in (F, G):
        check_base(xs[i], old[i], (*key, POLICIES[i]))
        require(not any(delay(xs[i], i)), "Nonzero self-comparison", key)
    require(f.cap == -1 and not f.attempt and
            (f.gLate, f.gEarly, f.gSumLate, f.gSumEarly) ==
            (g.early, g.late, g.sumEarly, g.sumLate), "Inverted order counts", key)
    require(g.candSix == old[2][10], "Free36 candidate outcome", key)
    if g.candSix:
        require((g.candEarly, g.candLate, g.candWorst, g.candRush, g.candFinish) ==
                (old[2][17], old[2][16], old[2][15], old[2][14], f.finish-old[2][0]),
                "Candidate disagrees with Free36", key)
    decision_pair(g, a, w, key)
    decision_pair(t, m, w, key)
    for x in (a, g):
        if not x.accept:
            require(x[:7] == f[:7] and not any(delay(x, F)),
                    "No-op changed an outcome", key)
        else:
            require((x.sumEarly, x.sumLate, x.worst, x.lateRush, f.finish-x.finish) ==
                    (x.candEarly, x.candLate, x.candWorst, x.candRush, x.candFinish),
                    "Final gate changed another action", key)
    require(b.steps == min(m.steps, f.steps, g.steps), "Tight37 budget", key)
    if m.steps <= min(f.steps, g.steps):
        require(b == m, "Tight37 result changed within the smaller allowance", key)


def episodes():
    input_hashes()
    index = demand()
    history = archived()
    twins = {}
    count = 0
    with gzip.open(SOURCE, "rt", encoding="ascii", newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        columns = list(KEYS) + [p+"_"+k for p in PREFIXES for k in FIELDS]
        require(sorted(header) == sorted(columns), "V37 schema")
        keys = [header.index(k) for k in KEYS]
        cols = [[header.index(p+"_"+k) for k in FIELDS] for p in PREFIXES]
        for row in reader:
            require(len(row) == len(header), "V37 field count")
            key = tuple(int(row[k]) for k in keys)
            require(key in history, "Unknown key or duplicate", key)
            w = index[key[0]]
            xs = tuple(Record(*parse([row[j] for j in col])) for col in cols)
            check_key(key, xs, w, history.pop(key))
            if not w.changed:
                other = twins.pop(key[:3], None)
                if other is None:
                    twins[key[:3]] = xs
                else:
                    require(other == xs, "Unchanged burst produced another result", key)
                if key[3]:
                    continue
            count += 1
            yield key, w, xs
    require(not history and not twins and count == SCORED, "Incomplete V37 grid")


if __name__ == "__main__":
    print("Audited", sum(1 for _ in episodes()), "scored scenarios.")
