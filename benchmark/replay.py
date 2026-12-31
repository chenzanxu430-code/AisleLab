"""Compile the V35 simulator, rerun episodes and compare to the original log."""
import argparse
import csv
import gzip
import json
import os
import subprocess
import tempfile
import time
from contextlib import nullcontext
from itertools import product
from pathlib import Path

from episodes import (COLUMNS, FLEETS, HEADER, HERE, LAYOUTS, LOG, METHODS, PULSES,
                      ROOT, check_files, compact, require, windows)


def build(folder, cxx, serial):
    text = (HERE / "fast35.cpp").read_text(encoding="utf-8-sig")
    # The archived engine also reads V32 development seeds for training.
    # Release replays use only the separate 972001..974958 evaluation range.
    loader = '{"holdout32.csv","holdout35.csv"}'
    veto = "if(current)accept=accept&&a.p99<=b.p99&&a.maximum<=b.maximum;"
    require(text.count(loader) == text.count(veto) == 1, "Unexpected engine version")
    text = text.replace(loader, '{"holdout35.csv"}')
    binaries = []
    for name, src in (("full", text), ("four", text.replace(veto, ""))):
        cpp = folder / (name + ".cpp")
        cpp.write_text(src, encoding="utf-8")
        exe = folder / (name + (".exe" if os.name == "nt" else ""))
        flags = ["-std=c++17", "-O3", "-ffp-contract=off"]
        if not serial:
            flags.append("-fopenmp")
        subprocess.run([cxx, *flags, str(cpp), "-o", str(exe)], check=True)
        binaries.append(exe)
    return binaries


def parameters():
    def read(name, key="profiles"):
        return json.loads((ROOT / name).read_text(encoding="utf-8"))[key]

    a = read("native/policy31.json", "weights")
    b = read("extension/priority.json", "weights")
    fusion = read("native/fusion32.json")
    route = read("native/policy33.json")
    old, new = read("native/policy34.json"), read("native/policy35.json")
    weights = {}
    for i, n in enumerate(FLEETS):
        for m in METHODS:
            v = new[i]
            if m.endswith("34") or m == "ResidualConstant":
                v = old[i] + [0] * 24
            elif m == "NoTail35":
                v = old[i][:8] + new[i][8:124] + [0] * 4
            nums = a[i] + b[i] + [x / 1000 for x in fusion[i] + route[i] + v]
            require(len(v) == 128 and len(nums) == 359, "Wrong policy size")
            weights[n, m] = " ".join(map(str, nums))
    return weights


def simulate(exe, jobs, workers, weights):
    """Emit one parameter vector per fleet/method, then reference its row."""
    req, out = exe.parent / "request.txt", exe.parent / "batch.csv"
    refs = {}
    aliases = {"Four35": "Fixed35", "ResidualConstant": "Bias35"}
    with req.open("w", encoding="ascii") as f:
        for j, (s, n, l, p, m) in enumerate(jobs):
            k = n, m
            values = str(refs[k]) if k in refs else "-1 " + weights[k]
            refs.setdefault(k, j)
            f.write(f"{j} {n} {s} {l} {aliases.get(m, m)} {p} {values}\n")
    subprocess.run([str(exe), str(ROOT), str(req), str(out)], check=True,
                   env={**os.environ, "OMP_NUM_THREADS": str(workers)})
    with out.open(newline="", encoding="ascii") as f:
        for key, row in zip(jobs, csv.DictReader(f), strict=True):
            s, n, l, p, m = key
            actual = tuple(int(row[k]) for k in COLUMNS[:4]) + (row["method"],)
            require(actual == (s, n, l, p, aliases.get(m, m)), key)
            row["method"] = m
            yield key, row


def archived(seeds):
    # The default run starts with the demo window plus an outage case.
    remaining = set(seeds)
    per_seed = len(FLEETS) * len(LAYOUTS) * len(PULSES) * len(METHODS)
    with gzip.open(LOG, "rt", encoding="ascii") as f:
        require(f.readline() == HEADER, "Column mismatch")
        for window in windows():
            seed = window["seed"]
            if seed in remaining:
                for _ in range(per_seed):
                    yield next(f)
                remaining.remove(seed)
                if not remaining:
                    return
            else:
                for _ in range(per_seed):
                    next(f)
    require(not remaining, "Missing reference episode")


def compare(key, row, expected):
    actual = compact(row)
    if actual == expected:
        return
    for name, observed, ref in zip(COLUMNS, actual.strip().split(","),
                                   expected.strip().split(","), strict=True):
        if observed == ref or (name == "rush" and abs(float(observed) - float(ref)) < 1e-9):
            continue
        raise ValueError(f"{key} {name} differs, replay {observed}, expected {ref}")


def main(a):
    start = time.monotonic()
    check_files()
    weights = parameters()
    all_seeds = [w["seed"] for w in windows()]
    seeds = all_seeds if a.full else sorted(set(a.seeds or [972001, 974958]))
    require(set(seeds).issubset(all_seeds) and a.workers > 0, "Check seeds and worker count")
    ref = archived(seeds)
    writer = None
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        main_exe, four_exe = build(Path(tmp), a.cxx, a.serial)
        with (a.output.open("x", newline="", encoding="ascii") if a.output else nullcontext()) as f:
            for i in range(0, len(seeds), 64):
                keys = list(product(seeds[i:i+64], FLEETS, LAYOUTS, PULSES, METHODS))
                results = {}
                for exe in (main_exe, four_exe):
                    jobs = [k for k in keys if (k[-1] == "Four35") == (exe == four_exe)]
                    results.update(simulate(exe, jobs, a.workers, weights))
                for k in keys:
                    row = results[k]
                    compare(k, row, next(ref))
                    if f is not None:
                        if writer is None:
                            writer = csv.DictWriter(f, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)
                    count += 1
                print(f"{count:,} episodes matched in {time.monotonic() - start:.1f} s", flush=True)
    require(next(ref, None) is None, "Unexpected reference episode")
    print("PASS. All released fields match.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--seeds", type=int, nargs="+", help="Window IDs from windows35.csv")
    select.add_argument("--full", action="store_true", help="All 2,958 windows")
    parser.add_argument("--cxx", default="g++", help="C++17 compiler")
    parser.add_argument("--workers", type=int, default=4, help="OpenMP threads")
    parser.add_argument("--serial", action="store_true", help="Build without OpenMP")
    parser.add_argument("--output", type=Path, help="New file for all 29 raw columns")
    main(parser.parse_args())
