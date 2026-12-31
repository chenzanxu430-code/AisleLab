"""Verify the archived timing sample and calculate paired whole-episode times."""
import argparse
import csv
import gzip
import io
import itertools
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
CLOCK = HERE.parent / "bench" / "clock36.csv.gz"
GRID = HERE.parent / "bench" / "episodes36.csv.gz"
WINDOWS = HERE.parents[1] / "data" / "windows35.csv"
ROUNDS = 4
POLICIES = ("Fixed35", "Cache36", "Free36", "Carry36")
PREFIXES = "fcug"


def check(ok, error):
    if not ok:
        raise ValueError(error)


def sample():
    with WINDOWS.open(encoding="utf-8-sig", newline="") as f:
        index = list(csv.DictReader(f))
    check(len(index) == 2958, "Unexpected window count")
    subset = {int(r["seed"]): (int(r["day"]), int(r["changed"])) for r in index[::127]}
    expected = list(itertools.product(subset, (32, 128), range(1, 9), (0, 1)))
    check(len(subset) == 24 and len({d for d, _ in subset.values()}) == 24
          and sum(bool(v) for _, v in subset.values()) == 20, "Timing strata changed")
    timed = {}
    with gzip.open(CLOCK, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        columns = next(reader)
        check(columns[-4:] == [f"{p}_ns" for p in PREFIXES], "Timing columns")
        for key, r in zip(expected, reader, strict=True):
            check(len(r) == len(columns) and tuple(map(int, r[:4])) == key, ("Clock row", key))
            check(all(int(t) > 0 for t in r[-4:]), ("Invalid elapsed time", key))
            timed[key] = r
    with gzip.open(GRID, "rt", encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        fields = next(reader)
        check(len(fields) == 104 and fields == columns[:-4], "Shared fields")
        todo = set(expected)
        for r in reader:
            if int(r[0]) in subset:
                key = tuple(map(int, r[:4]))
                check(key in todo and r == timed[key][:-4], ("Timing replay drift", key))
                todo.remove(key)
        check(not todo, "Missing timing scenarios in the full archive")
    for (seed, n, layout, pulse), r in timed.items():
        _, changed = subset[seed]
        if pulse and not changed:
            natural = timed[seed, n, layout, 0]
            check(r[4:-4] == natural[4:-4], "Unchanged burst output differs")
        scopes = ["raw"]
        if not pulse or changed:
            scopes.extend(("active", "burst" if pulse else "natural"))
        elapsed = list(map(int, r[-4:]))
        steps = [int(r[columns.index(p+"_steps")]) for p in PREFIXES]
        for scope in scopes:
            yield n, scope, elapsed, steps


def summarize():
    items = list(sample())
    rows = []
    for n in (32, 128):
        for scope, count in (("active", 352), ("natural", 192), ("burst", 160), ("raw", 384)):
            pairs = [(times, steps) for k, group, times, steps in items if k == n and group == scope]
            check(len(pairs) == count, ("Unexpected sample size", n, scope))
            base_ns = sum(t[0] for t, _ in pairs)
            base_steps = sum(s[0] for _, s in pairs)
            unit = ROUNDS * 1000
            for i, method in enumerate(POLICIES):
                times = [t[i] for t, _ in pairs]
                differences = [t[i]-t[0] for t, _ in pairs]
                pct = [100*(t[i]-t[0])/t[0] for t, _ in pairs]
                total_steps = sum(s[i] for _, s in pairs)
                rows.append(dict(fleet=n, sample=scope, model=method, reference="Fixed35",
                                 scenarios=count, repeats=ROUNDS, executions=ROUNDS*count,
                                 mean_us=sum(times)/(unit*count), median_us=median(times)/unit,
                                 mean_diff_us=sum(differences)/(unit*count),
                                 median_pair_diff_us=median(differences)/unit,
                                 total_time_change_pct=100*sum(differences)/base_ns,
                                 median_pair_change_pct=median(pct),
                                 faster=sum(x < 0 for x in differences),
                                 tied=differences.count(0), slower=sum(x > 0 for x in differences),
                                 branch_steps=total_steps,
                                 total_step_change_pct=100*(total_steps-base_steps)/base_steps))
    return rows


def main(write):
    rows = summarize()
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: f"{v:.6f}" if isinstance(v, float) else v for k, v in row.items()})
    table = HERE / "time36.csv"
    if write or not table.exists():
        table.write_text(output.getvalue(), encoding="utf-8", newline="\n")
    else:
        check(table.read_text(encoding="utf-8") == output.getvalue(), "Timing table mismatch")
    print("PASS. All 768 sampled scenarios matched all 104 shared fields.")
    for r in rows:
        if r["sample"] == "active":
            middle = Decimal(str(r["median_us"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            print(f"{r['fleet']:3} {r['model']:7} mean {r['mean_us']:8.2f} us, "
                  f"median {middle:8.2f} us, time {r['total_time_change_pct']:+6.2f}%, "
                  f"steps {r['total_step_change_pct']:+6.2f}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate time36.csv")
    main(parser.parse_args().write)
