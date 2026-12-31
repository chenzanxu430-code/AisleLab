"""Common schema and provenance for released and regenerated episode logs."""
import csv
import gzip
import hashlib
import json
import sys
from contextlib import ExitStack
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG = HERE / "episodes.csv.gz"
FLEETS = (32, 128)
LAYOUTS = tuple(range(1, 9))
PULSES = (0, 1)
PRIMARY = ("Neural34", "Fixed34", "Hard34", "Neural35", "Fixed35", "Bias35",
           "Static35", "NoTail35", "NoPrice35", "Hard35")
METHODS = PRIMARY + ("Four35", "ResidualConstant")
INPUTS = ("benchmark/fast35.cpp", "data/holdout35.csv", "data/windows35.csv",
          "data/windows34.csv", "data/source35.json", "native/maps35.txt",
          "native/policy31.json", "extension/priority.json", "native/fusion32.json",
          "native/policy33.json", "native/policy34.json", "native/policy35.json")
SOURCES = ("study35.csv", "four35.csv", "legacyBias35.csv")
COLUMNS = ("seed", "fleet", "layout", "pulse", "method", "finish", "vehicleJ",
           "facilityJ", "rush", "p95", "p99", "maximum", "reviews", "steps",
           "overrides", "eligible", "work")
HEADER = ",".join(COLUMNS) + "\n"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    # Normalize text line endings for checkouts with Git autocrlf enabled.
    data = path.read_bytes()
    if path.suffix != ".gz":
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def check_files():
    meta = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
    for name in INPUTS + ("benchmark/episodes.csv.gz",):
        require(digest(ROOT / name) == meta["sha256"][name], f"Altered file {name}")


def windows():
    with (ROOT / "data/windows35.csv").open(encoding="utf-8-sig", newline="") as f:
        data = [dict((k, int(x)) for k, x in r.items()) for r in csv.DictReader(f)]
    require([d["seed"] for d in data] == list(range(972001, 974959)), "Window order")
    require(len({d["day"] for d in data}) == 484, "Trading dates")
    return data


def compact(raw, alias=None):
    require(raw["jobs"] == "192" and raw["retail"] == "1", "Incomplete episode")
    if alias:
        raw["method"] = alias
    return ",".join(raw[k] for k in COLUMNS) + "\n"


def export(source):
    """Optional one-time projection from the original V35 result directory."""
    counts = [0, 0, 0]
    with ExitStack() as stack:
        inputs = [csv.DictReader(stack.enter_context((source / f).open(newline="")))
                  for f in SOURCES]
        out = stack.enter_context(gzip.GzipFile(filename="", mode="wb", compresslevel=6,
                                  fileobj=stack.enter_context(LOG.open("xb")), mtime=0))
        out.write(HEADER.encode("ascii"))
        for window, n, layout in product(windows(), FLEETS, LAYOUTS):
            seed = window["seed"]
            batch = {}
            for i, methods in enumerate((PRIMARY, ("Four35",), ("ResidualConstant",))):
                for method, pulse in product(methods, PULSES):
                    r = next(inputs[i])
                    key = (int(r["seed"]), int(r["fleet"]), int(r["layout"]),
                           int(r["pulse"]), r["method"])
                    require(key == (seed, n, layout, pulse, method), key)
                    require(int(r["outages"]) == window["outages"], key)
                    batch[pulse, method] = compact(r)
                    counts[i] += 1
            out.write("".join(batch[k] for k in product(PULSES, METHODS)).encode("ascii"))
        require(all(next(f, None) is None for f in inputs), "Additional episodes")
    sources = {}
    for f, n in zip(SOURCES, counts):
        with (source / f).open("rb") as stream:
            sha = hashlib.sha256()
            for block in iter(lambda: stream.read(1048576), b""):
                sha.update(block)
        sources[f] = {"rows": n, "sha256_original_bytes": sha.hexdigest()}
    names = INPUTS + ("benchmark/episodes.csv.gz",)
    info = {"original_exports": sources, "sha256": {f: digest(ROOT / f) for f in names}}
    (HERE / "provenance.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print("Archived", sum(counts), "episodes in", LOG.stat().st_size, "bytes")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python episodes.py ORIGINAL_V35_RESULTS_DIRECTORY")
    export(Path(sys.argv[1]))
