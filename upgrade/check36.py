"""Audit the four archived Simulink cases and their benchmark rows, without MATLAB.

Run python -B upgrade/check36.py from the package root. This read-only check
inspects the saved models and logs. Use validate36 in MATLAB to rerun Simulink.
"""
import csv
import gzip
import hashlib
import json
import math
import sys
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
HOST = ROOT / "host"
TRACES = ROOT / "matlab" / "traces"
KPIS = "tick pending shipped capacity active qc packing minSocPct totalWh waitTicks lastExit".split()
ORDERS = "order release urgent dispatch robot qc pack delivered".split()
# Pin the four distinct model workspaces even if the outer ZIP metadata changes.
CASES = {
    (972222, "Fixed35"): (3, 234, "5aad662c72b43da44ee4080ccdfd59d00f8f0dcf0fdebdd2b9d3b7deb85fa70c"),
    (972222, "Cache36"): (3, 234, "a9e3382719f8a9ab56ace5f3f31c53f702b029f9359c937e375653be1b13c5f5"),
    (972222, "Carry36"): (3, 228, "26ba8c70385c7248704f2eb2b75cc73ce7a8c92e8e98885f57f12719dd2def6d"),
    (974230, "Carry36"): (8, 252, "887ba68b3c6ba29386ee652b08d171b394004797f8cc14415d51f905070cbf32"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def match(actual, expected, label):
    for key, value in expected.items():
        got = actual[key]
        if isinstance(value, float):
            ok = math.isclose(got, value, rel_tol=0, abs_tol=1e-9)
        else:
            ok = got == value
        require(ok, f"{label} {key}: got {got!r}, expected {value!r}")


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def table(file, fields, n):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    require(rows[0] == fields and len(rows) == n + 1, f"{file.name} header or row count")
    require(all(len(r) == len(fields) for r in rows), f"{file.name} column count")
    return [dict(zip(fields, map(float, row))) for row in rows[1:]]


def check_model(name, samples, workspace):
    with zipfile.ZipFile(HOST / (name + ".slx")) as model:
        require(model.testzip() is None, f"{name} SLX checksum")
        blob = model.read("simulink/modelWorkspace.mxarray")
        require(hashlib.sha256(blob).hexdigest() == workspace, f"{name} model workspace")
        config = json.loads(model.read("simulink/configSet0.json"))
        system = ET.fromstring(model.read("simulink/systems/system_root.xml"))
    components = config["_properties"]["Components"]["_elements"]
    solver = next(x for x in components if x["_object_class"] == "Simulink.SolverCC")
    match(solver["_properties"], dict(FixedStep="2", SolverName="FixedStepDiscrete",
                                    StartTime="0", StopTime=str((samples-1)*2)), name)
    blocks = {x.get("Name"): x for x in system.findall("Block")}
    for role, kind, params in [
        ("Fleet state", "UnitDelay", dict(InitialCondition="fleetInitial36", SampleTime="2")),
        ("Review memory", "UnitDelay", dict(InitialCondition="cacheInitial36", SampleTime="2")),
        ("Observe fleet", "M-S-Function", dict(FunctionName="block261", Parameters="C36,1")),
        ("Dispatch and review", "M-S-Function", dict(FunctionName="block36", Parameters="C36")),
        ("Warehouse plant", "M-S-Function", dict(FunctionName="block261", Parameters="C36,3")),
        ("Service indicators", "M-S-Function", dict(FunctionName="block261", Parameters="C36,4")),
    ]:
        node = blocks[role]
        require(node.get("BlockType") == kind, f"{name} {role}")
        match({p.get("Name"): p.text for p in node.findall("P")}, params, name)
    edges = {(line.findtext("P[@Name='Src']"), dst.text)
             for line in system.findall("Line") for dst in line.findall(".//P[@Name='Dst']")}
    for source, outport, target, inport in [
        ("Fleet state", 1, "Observe fleet", 1), ("Observe fleet", 1, "Dispatch and review", 1),
        ("Review memory", 1, "Dispatch and review", 2), ("Dispatch and review", 2, "Review memory", 1),
        ("Observe fleet", 1, "State and action", 1), ("Dispatch and review", 1, "State and action", 2),
        ("State and action", 1, "Warehouse plant", 1), ("Warehouse plant", 1, "Fleet state", 1),
        ("Dispatch and review", 3, "Review log", 1), ("Fleet state", 1, "Service indicators", 1)
    ]:
        edge = (f"{blocks[source].get('SID')}#out:{outport}", f"{blocks[target].get('SID')}#in:{inport}")
        require(edge in edges, f"{name} missing {source} -> {target}")


@lru_cache(None)
def drive(kg):
    """Midpoint integral for one two-second motion step, in joules."""
    accel, energy = 1.4 / 1.3 / .7, 0
    for i in range(20):
        t = (i + .5) / 10
        speed = accel * min(.7, t, 2-t)
        traction = (205+kg) * (accel*((t < .7)-(t > 1.3))+.02*9.81) * speed
        energy += .1*(32 + max(0, traction)/.84 + .42*min(0, traction))
    return math.floor(energy + .5)


def reconstruct(trace, samples):
    """Rebuild the eleven pre-dispatch indicators from order phase boundaries."""
    jobs = trace["jobs"]
    outage = trace["outages"]
    soc = [93312 if i % 17 == 5 else 6480*(38+(37*i+23) % 59) for i in range(128)]
    charging = {i for i, v in enumerate(soc) if v < .18*648000}
    cap, gate, vehicle, facility, waits = 8, 0, 0, 0, 0
    for t, actual in enumerate(samples):
        pending = sum(j["release"] <= t <= j["tick"] for j in jobs)
        exits = [j["delivered"] for j in jobs if j["delivered"] <= t]
        expected = dict(tick=t, pending=pending, shipped=len(exits), capacity=cap,
                        active=sum(j["tick"] < t < j["returned"] for j in jobs),
                        qc=sum(j["startQC"] < t < j["startQC"]+8 for j in jobs),
                        packing=sum(j["startPack"] < t < j["startBelt"] for j in jobs),
                        minSocPct=min(soc)/6480, totalWh=(vehicle/.9+facility)/3600,
                        waitTicks=waits, lastExit=max(exits, default=0))
        match(actual, expected, f"order census at tick {t}")
        if t == len(samples)-1:
            break
        pressure = pending + sum(j["tick"] < t < j["startBelt"] for j in jobs)
        if t % 4 == 0 and t >= gate:
            old = cap
            if (cap == 8 and pressure >= 26) or (cap == 16 and pressure >= 64):
                cap += 8
            elif (cap == 16 and pressure < 15) or (cap == 24 and pressure < 42):
                cap -= 8
            if cap != old:
                gate = t + (20 if cap == 8 else 12)
        pairs, qc, packing, active = cap, set(), set(), set()
        for j in jobs:
            if not j["tick"] <= t < j["returned"]:
                continue
            robot = j["robot"]-1
            require(0 <= robot < 128 and robot not in active | charging, f"robot overlap at {t}")
            active.add(robot)
            if t < j["startBelt"]:
                pairs = max(pairs, j["pack"])
            if t < j["startQC"]+8:
                pairs = max(pairs, j["qc"])
            energy = 64
            if t < j["arrivePick"] or t >= j["startBelt"]:
                energy = drive(0)
            elif t < j["arrivePick"]+4:
                pass
            elif t < j["arriveQC"]:
                if outage and 42 <= t < 50:
                    waits += 1
                else:
                    energy = drive(j["kg"])
            elif t < j["startQC"]:
                waits += 1
            elif t < j["startQC"]+8:
                require(j["qc"] not in qc, f"QC overlap at {t}")
                qc.add(j["qc"])
            elif t < j["arrivePack"]:
                energy = drive(j["kg"])
            elif t < j["startPack"] or (outage and j["pack"] <= 6 and 72 <= t < 112):
                waits += 1
            else:
                require(j["pack"] not in packing, f"packing overlap at {t}")
                packing.add(j["pack"])
            vehicle += energy
            soc[robot] -= energy
        belts = sum(j["startBelt"] <= t < j["delivered"] for j in jobs)
        facility += 2*(36*pairs+160*len(qc)+360*len(packing)+70*belts)
        for robot in charging:
            soc[robot] = min(648000, soc[robot]+2160)
        charging = {i for i in charging if soc[i] < 648000}
        charging.update(j["robot"]-1 for j in jobs if j["returned"] == t+1
                        and soc[j["robot"]-1] < .18*648000)
        require(min(soc) >= 64800, f"battery reserve at {t}")
    return vehicle, facility


def benchmark():
    """Read all paired runs once. Retain the two keys exercised by the host."""
    selected, seen = {}, set()
    attempts = accepted = timeouts = slower = depleted = 0
    with gzip.open(ROOT / "bench" / "episodes36.csv.gz", "rt", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        idx = {key: i for i, key in enumerate(header)}
        for values in reader:
            key = tuple(map(int, values[:4]))
            seed, fleet, layout, pulse = key
            require(len(values) == len(header) and key not in seen and
                    972001 <= seed <= 974958 and fleet in (32, 128) and
                    1 <= layout <= 8 and pulse in (0, 1), f"benchmark row {key}")
            seen.add(key)
            if key in ((972222, 128, 3, 1), (974230, 128, 8, 1)):
                selected[seed] = dict(zip(header[4:], map(float, values[4:])))
            fixed, cache, carry = (int(values[idx[p + "_steps"]]) for p in "fcg")
            saved, spent, attempt, accept, timeout = (
                int(values[idx["g_" + k]]) for k in ("saved", "spent", "attempt", "accept", "timeout"))
            require(0 <= spent <= saved and cache == fixed-saved and carry == cache+spent
                    and int(values[idx["c_same"]]) == 1, f"budget or Cache36 mismatch at {key}")
            require(attempt == int(spent > 0) and 0 <= accept + timeout <= attempt <= 1
                    and int(values[idx["g_lateRush"]]) == 0 and int(values[idx["g_worst"]]) <= 5,
                    f"third review or individual delay at {key}")
            attempts += attempt
            accepted += accept
            timeouts += timeout
            for k in ("finish", "rush", "p95", "p99", "maximum"):
                slower += float(values[idx["g_"+k]]) > float(values[idx["f_"+k]])
            energy = [10*int(values[idx[p+"_vehicleJ"]])+9*int(values[idx[p+"_facilityJ"]]) for p in "fg"]
            depleted += energy[1] > energy[0]
    require(len(seen) == 94656 and not slower and not depleted, "coverage or six-metric regression")
    print(f"PASS {len(seen):,} paired runs | third reviews {attempts:,} | accepted {accepted:,} | "
          f"timed out {timeouts:,} | Carry36 regressions vs Fixed35 0")
    return selected


def verify_case(seed, policy, ref):
    layout, n, workspace = CASES[seed, policy]
    name = f"Aisle36_{policy}_L{layout}_N128_S{seed}_P1"
    check_model(name, n, workspace)
    host = read_json(HOST / (name+".json"))
    trace = read_json(TRACES / f"{seed}_{policy}.json")
    base = read_json(TRACES / f"{seed}_Fixed35.json")
    common = dict(seed=seed, layout=layout, pulse=True, outages=(seed == 972222), tickSeconds=2)
    match(host, dict(common, policy=policy, robots=128, orders=192), name)
    match(trace, dict(common, method=policy, fleet=128), name)
    match(host["host"], dict(engine="Simulink", model=name, mode="normal", reopened=True,
          samples=n, states=1481, actions=521, indicators=11, cacheWidth=4449, diagnosticWidth=19,
          matchedStates=True, matchedCache=True, matchedDiagnostics=True,
          maxActionError=0, maxKpiError=0), name)
    samples = table(HOST / (name+"_kpis.csv"), KPIS, n)
    orders = table(HOST / (name+"_orders.csv"), ORDERS, 192)
    jobs, stats, events = trace["jobs"], host["stats"], host["events"]
    require(len(trace["ticks"]) == n and len(jobs) == len(base["jobs"]) == 192, name)
    for t, sample in enumerate(samples):
        match(sample, trace["ticks"][t], f"{name} sample {t}")
    for i, (row, j, old) in enumerate(zip(orders, jobs, base["jobs"]), 1):
        require(j["job"] == old["job"] == i and j["urgent"] == old["urgent"]
                and j["release"] == old["release"] <= j["tick"]
                and j["delivered"] == j["startBelt"]+8, f"{name} order {i}")
        match(row, dict(order=i, release=j["release"], urgent=j["urgent"], dispatch=j["tick"],
                        robot=j["robot"], qc=j["qc"], pack=j["pack"], delivered=j["delivered"]), name)
    vehicle, facility = reconstruct(trace, samples)
    require(samples[-1]["shipped"] == 192 and samples[-1]["active"] == 0, f"{name} incomplete")
    plain = sorted(j["delivered"]-j["release"] for j in jobs if not j["urgent"])
    urgent = [j["delivered"]-j["release"] for j in jobs if j["urgent"]]
    finish = int(samples[-1]["lastExit"])
    rate, wh, rush = 19200/finish, samples[-1]["totalWh"]/192, sum(urgent)/len(urgent)
    p95, p99 = (plain[math.ceil(p*len(plain))-1] for p in (.95, .99))
    utility = rate-26*(wh-8.4)-1.3*(rush-66)-.48*(p95-175)
    match(stats, trace["stats"], name)
    match(stats, dict(finish=finish, rate=rate, wh=wh, rush=rush, ordinary=p95, p99=p99,
          maximum=max(plain), utility=utility, wait=samples[-1]["waitTicks"], clear=n-1,
          eligible=len(events), reviews=sum(e["review"] for e in events),
          overrides=sum(e["takeA"] for e in events), hits=sum(e["hit"] for e in events),
          steps=sum(e["aSteps"]+e["bSteps"] for e in events), saved=events[-1]["credit"],
          credit=events[-1]["credit"], spent=events[-1]["spent"], remaining=events[-1]["remaining"],
          fixedBudget=ref["f_steps"], misses=0, skips=0), name)
    require(stats["steps"]+stats["remaining"] == stats["fixedBudget"], name)
    reviews = [e for e in events if e["review"]]
    overrides = [e["tick"] for e in events if e["takeA"]]
    require([e["tick"] for e in reviews] == trace["reviewTicks"] and
            trace["overrideTicks"] in (overrides, overrides[0] if len(overrides)==1 else []), name)
    credit = spent = work = 0
    for i, e in enumerate(events, 1):
        t = e["tick"]
        require(t >= 112 and samples[t]["pending"] <= 16 and any(j["tick"] == t for j in jobs)
                and not e["miss"] and not e["skip"], f"{name} ineligible tick {t}")
        hit = i > 1 and policy != "Fixed35" and i <= len(reviews)
        if i == 2 and hit:
            credit = e["clearB"] - t
        if i == 3 and e["review"]:
            spent = e["aSteps"]
            require(e["clearB"]-t <= credit and spent <= credit and
                    e["maxUrgentDelay"] == 0 and e["maxOrdinaryDelay"] <= 5, name)
        match(e, dict(eligibleIndex=i, hit=hit, credit=credit, spent=spent, remaining=credit-spent,
                      review=i <= len(reviews), complete=i <= len(reviews)), name)
        if e["review"]:
            require(e["aSteps"] > 0 and e["bSteps"] == (0 if hit else e["clearB"]-t), name)
            work += (2-hit)*samples[t]["pending"]
            require(e["takeA"] == (e["utilityDelta"] > 1e-8 and e["sixPass"] and e["guardPass"]),
                    f"{name} failed acceptance condition at {t}")
        else:
            require(e["aSteps"] == e["bSteps"] == e["takeA"] == 0, f"{name} uncharged work")
    delta = {j["job"]: j["delivered"]-old["delivered"] for j, old in zip(jobs, base["jobs"])
             if j["delivered"] != old["delivered"]}
    main = seed == 972222 and policy == "Carry36"
    if main:
        require(delta == {107:-11, 124:5, 134:-5, 137:-1, 191:-2}, "order-level changes")
        require([(e["tick"],e["aSteps"],e["bSteps"],e["takeA"]) for e in reviews] ==
                [(122,120,111,0), (124,109,0,1), (126,101,0,1)], "third review decisions")
        match(reviews[2], dict(credit=109,spent=101,remaining=8,maxUrgentDelay=0,
              maxOrdinaryDelay=5,utilityDelta=utility-base["stats"]["utility"]), name)
    else:
        require(not delta and base["jobs"] == jobs and base["ticks"] == trace["ticks"]
                and len(reviews)==2, f"{name} unexpected schedule change")
    prefix = {"Fixed35":"f_", "Cache36":"c_", "Carry36":"g_"}[policy]
    values = {k:stats[k] for k in ("finish","rush","p99","maximum","reviews","steps","overrides",
                                    "eligible","hits","saved","spent")}
    values.update(vehicleJ=vehicle,facilityJ=facility,p95=p95,work=work,attempt=int(main),
                  accept=int(main),timeout=0,same=int(not main),
                  early=sum(d<0 for d in delta.values()),late=sum(d>0 for d in delta.values()),
                  lateRush=sum(jobs[j-1]["urgent"] and d>0 for j,d in delta.items()),
                  worst=max([0,*delta.values()]),sumLate=sum(max(d,0) for d in delta.values()),
                  sumEarly=sum(max(-d,0) for d in delta.values()))
    match(ref, {prefix+k:v for k,v in values.items()}, name)
    print(f"PASS {name} | {n} samples | 192 orders | {stats['steps']}/{stats['fixedBudget']} steps")
    return n


def main():
    rows = benchmark()
    count = sum(verify_case(seed, policy, rows[seed]) for seed, policy in CASES)
    require(count == 948, "sample count")
    print(f"PASS 4 SLX archives | {count} samples x 11 KPIs | 768 order records | no Simulink execution")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration, OSError, IndexError, TypeError, ET.ParseError,
            zipfile.BadZipFile) as exc:
        sys.exit(f"FAIL {exc}")
