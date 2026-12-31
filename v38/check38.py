"""Read-only audit of the archived V38 runs, using only Python 3.10+.

Run python -B v38/check38.py, or append --native-only to skip host records.
Run run_upgrade38 from MATLAB for a fresh
simulation. The host JSON records comparisons made after reopening each SLX.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
HOST = ROOT / "host"
TRACES = ROOT / "matlab" / "traces"
# The original travel, outage, energy and service models remain unchanged.
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "analysis"))
from verify_orders38 import CODES, KEYS, originals, read_exits, verify
sys.path.insert(0, str(ROOT.parent / "v37"))
from check37 import (DIAG as REVIEW, KPIS, ORDERS as BASE_ORDERS, as_list, check_jobs,
                     gate, match, read_json, reconstruct, require, table)

STAGES = "arrivePick arriveQC startQC arrivePack startPack startBelt returned".split()
ORDERS = BASE_ORDERS + STAGES + ["waitQC", "waitPack"]
DIAG = REVIEW + "queueQC queuePack grantQC grantPack peakQC peakPack changedQC changedPack".split()
CASES = {
    (974517,5,1,"Carry36"): (284, "14dc8fb89036363a1c4ceda56ffb0c2eb7c389be4e9afae599255c37feaf4f5a"),
    (974517,5,1,"Main37"): (278, "173f9cbf8b40dcb4714ef0632aa5b236f378c1668aa2829f031476a706900d20"),
    (974517,5,1,"Main38"): (274, "57bce448941f3a6661385425a754860145310dc6258f697b142df1bac28f3182"),
    (972037,3,1,"Main38"): (231, "17244778842a6fbc0a190037c7499b695c3992ad76a04c6b21892db4acd92690"),
}
MODE = {"Carry36":"g", "Main37":"m", "Main38":"h"}
CORE = "finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches wait clear".split()
DELAYS = "early late lateRush worst sumLate sumEarly over10 over24 over60 over120 over240 worstID".split()
T, R, Y = 11, 300, 1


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
        ("Fleet state", "UnitDelay", dict(InitialCondition="fleetInitial38", SampleTime="2")),
        ("Controller memory", "UnitDelay", dict(InitialCondition="cacheInitial38", SampleTime="2")),
        ("Observe fleet", "M-S-Function", dict(FunctionName="block261", Parameters="C38,1")),
        ("Dispatch and grants", "M-S-Function", dict(FunctionName="block38", Parameters="C38")),
        ("Warehouse plant", "M-S-Function", dict(FunctionName="plantBlock38", Parameters="C38")),
        ("Service indicators", "M-S-Function", dict(FunctionName="block261", Parameters="C38,4")),
        ("Peak waits", "Selector", dict(InputPortWidth="34", Indices="[31 32]")),
        ("Queue sizes", "Selector", dict(InputPortWidth="34", Indices="[27 28]")),
        *((label+" log", "ToWorkspace", dict(VariableName=var+"38", MaxDataPoints="inf"))
          for label, var in zip(("State", "Action", "Memory", "Control", "Indicator"),
                                ("states", "actions", "memory", "diagnostics", "indicators"))),
    ]:
        node = blocks[role]
        require(node.get("BlockType") == kind, f"{name} {role}")
        match({p.get("Name"): p.text for p in node.findall("P")}, params, name)
    edges = {(line.findtext("P[@Name='Src']"), dst.text)
             for line in system.findall("Line") for dst in line.findall(".//P[@Name='Dst']")}
    for source, outport, target, inport in [
        ("Fleet state", 1, "Observe fleet", 1), ("Observe fleet", 1, "Dispatch and grants", 1),
        ("Controller memory", 1, "Dispatch and grants", 2), ("Dispatch and grants", 2, "Controller memory", 1),
        ("Observe fleet", 1, "State and action", 1), ("Dispatch and grants", 1, "State and action", 2),
        ("State and action", 1, "Warehouse plant", 1), ("Warehouse plant", 1, "Fleet state", 1),
        ("Dispatch and grants", 3, "Control log", 1), ("Fleet state", 1, "Service indicators", 1),
        ("Fleet state", 1, "State log", 1), ("Controller memory", 1, "Memory log", 1),
        ("Dispatch and grants", 1, "Action log", 1), ("Service indicators", 1, "Indicator log", 1),
        ("Dispatch and grants", 3, "Peak waits", 1), ("Peak waits", 1, "Longest current wait QC and pack", 1),
        ("Dispatch and grants", 3, "Queue sizes", 1), ("Queue sizes", 1, "Waiting robots QC and pack", 1),
    ]:
        edge = (f"{blocks[source].get('SID')}#out:{outport}", f"{blocks[target].get('SID')}#in:{inport}")
        require(edge in edges, f"{name} missing {source} -> {target}")


def check_queues(trace, rows):
    """Reconstruct grants without consulting the saved controller's decisions."""
    main = trace["method"] == "Main38"
    jobs, stats = trace["jobs"], trace["stats"]
    for key, station in (("QC","qc"), ("Pack","pack")):
        starts, waiting, changes, peak = 0, 0, 0, 0
        start, arrival = "start"+key, "arrive"+key
        for t, row in enumerate(rows):
            label = f"{trace['method']} {key} tick {t}"
            locked = {1,2,3,4,5,6} if (station == "pack" and trace["outages"] and 72 <= t < 112) else set()
            queues = {}
            for j in jobs:
                end = j["startQC"]+8 if key == "QC" else j["startBelt"]
                if j[start] < t < end:
                    locked.add(j[station])
                elif j[arrival] <= t <= j[start]:
                    queues.setdefault(j[station], []).append(j)
            maximum = granted = changed = count = 0
            for h, queue in queues.items():
                count += len(queue)
                maximum = max(maximum, max(t-j[arrival] for j in queue))
                actual = [j["robot"] for j in queue if j[start] == t]
                if h in locked:
                    require(not actual, label+" locked station")
                    continue
                # Equal bids retain the lower ID used by legacy service.
                first = min(j["robot"] for j in queue)
                ranked = []
                for j in queue:
                    age, wait = t-j["release"], t-j[arrival]
                    threshold = max(1, T-min(age//16,8))
                    score = (wait >= threshold)*(10000+10*wait) + j["urgent"]*R + age*Y
                    ranked.append((score, -j["robot"]))
                winner = -max(ranked)[1] if main else first
                require(actual == [winner], f"{label} station {h} served {actual}, expected {winner}")
                granted += 1
                changed += winner != first
            if row is not None:
                match(row, {"queue"+key:count, "grant"+key:granted, "changed"+key:changed,
                            "peak"+key:maximum}, label)
            waiting += count-granted
            changes += changed
            starts += granted
            peak = max(peak,maximum)
        times = [j[start]-j[arrival] for j in jobs]
        require(starts == len(jobs) and max(times) == peak and sum(times) == waiting, key+" counts")
        match(stats, {"maxWait"+key:peak, "changed"+key:changes, "wait"+key:waiting}, key)


def check_work(trace, rows, events):
    """Replay the earlier review accounting and rule out any hidden rollout debit."""
    stats = trace["stats"]
    method = trace["method"]
    direct = method == "Main38"
    credit = spent = steps = branches = index = hits = stopped = 0
    cap = -1
    clear = None
    reviews, overrides = [], []
    for t, row in enumerate(rows):
        label = f"{method} control tick {t}"
        require(all(math.isfinite(v) and (k=="utilityDelta" or v.is_integer())
                    for k,v in row.items()), label)
        i, a, b = row["eligibleIndex"], row["aSteps"], row["bSteps"]
        if i:
            require(set(events[index]) == set(DIAG), label+" fields")
            match(row, events[index], label)
            index += 1
            require(t>=112 and t%2==0 and i==index and
                    0 < trace["ticks"][t]["pending"] <= 16 and
                    any(j["tick"]==t for j in trace["jobs"]), label+" eligibility")
        if i and i<=3 and not stopped and not direct:
            reviews.append(t)
            hit = i>1
            hits += hit
            require(a>0 and row["clearB"]>t and (row["clearB"]==clear and b==0 if hit
                    else b==row["clearB"]-t), label+" branch length")
            steps += a+b
            branches += 2-hit
            if i==2:
                credit = clear-t
            if i==3:
                spent = a
                require(spent <= credit and clear-t <= credit, label+" credit")
            done = not (method=="Carry36" and i==3)
            stopped = int(not done)
            match(row, dict(hit=hit, review=1, complete=done), label)
            if done:
                guard = True
                if i==3:
                    cap,guard = gate(method=="Main37", row["finishGain"], row["earlierTicks"],
                                     row["laterTicks"], row["maxUrgentDelay"], row["maxOrdinaryDelay"])
                take = row["sixPass"] and guard and row["utilityDelta"]>1e-8
                match(row, dict(guardPass=guard, takeA=take, limitTicks=cap), label)
                if take:
                    overrides.append(t)
                clear = t+a if take else row["clearB"]
            else:
                require(a == credit, label+" timeout")
                match(row, dict.fromkeys(REVIEW[11:16]+REVIEW[18:19]+REVIEW[20:23],0), label)
                match(row, dict(limitTicks=-1), label)
        else:
            match(row, dict(dict.fromkeys(REVIEW[2:7]+REVIEW[10:23],0), limitTicks=-1), label)
        match(row, dict(tick=t, miss=0, skip=0, stopped=stopped, credit=credit, spent=spent,
                        remaining=credit-spent, branchesUsed=branches, stepsLeft=800-steps), label)
        require(steps<=800 and branches<=4 and 0<=spent<=credit, label+" budget")
    require(index==len(events) and reviews==as_list(trace["reviewTicks"]) and
            overrides==as_list(trace["overrideTicks"]), method+" review indices")
    require(direct or clear==stats["clear"], method+" forecast horizon")
    match(stats, dict(steps=steps, branches=branches, hits=hits, saved=credit, credit=credit,
          spent=spent, remaining=credit-spent, overrides=len(overrides), eligible=index,
          reviews=len(reviews), extra=(len(reviews)==3), admitted=(len(reviews)==3 and reviews[2] in overrides),
          timeouts=stopped, skips=0, misses=0, limitTicks=cap), method)


def verify_trace(trace, host, orders, samples, rows, seed, layout, policy, pulse, n):
    name = f"{seed} {policy}"
    match(trace, dict(seed=seed, layout=layout, pulse=pulse, method=policy, fleet=128,
                      outages=(seed == 974517), tickSeconds=2), name)
    jobs, stats = trace["jobs"], trace["stats"]
    require(len(samples) == n and len(jobs) == 192, name)
    check_jobs(trace)
    vehicle, facility = reconstruct(trace, samples)
    require(samples[-1]["shipped"] == 192 and samples[-1]["active"] == 0 and
            max(max(j["returned"], j["delivered"]) for j in jobs) == n-1, f"{name} horizon")
    plain = sorted(j["delivered"]-j["release"] for j in jobs if not j["urgent"])
    urgent = [j["delivered"]-j["release"] for j in jobs if j["urgent"]]
    finish = max(j["delivered"] for j in jobs)
    rate, wh, rush = 19200/finish, (vehicle/.9+facility)/3600/192, sum(urgent)/len(urgent)
    p95, p99 = (plain[math.ceil(p*len(plain))-1] for p in (.95, .99))
    utility = rate-26*(wh-8.4)-1.3*(rush-66)-.48*(p95-175)
    match(stats, dict(finish=finish, rate=rate, wh=wh, rush=rush, ordinary=p95, p99=p99,
          maximum=max(plain), utility=utility, wait=samples[-1]["waitTicks"], clear=n-1,
          vehicleJ=vehicle, facilityJ=facility, branchLimit=4, stepLimit=800,
          stepsLeft=800-stats["steps"], swaps=stats["pairs"]-stats["overrides"]), name)
    if host is None:
        check_queues(trace, [None]*n)
        return
    match(host["stats"], stats, name)
    for t,(sample, expected) in enumerate(zip(samples, trace["ticks"], strict=True)):
        match(sample, expected, f"{name} tick {t}")
    for i,(j,row) in enumerate(zip(jobs, orders, strict=True),1):
        expected = {k:j[k] for k in STAGES+["release","urgent","robot","qc","pack","delivered"]}
        match(row, dict(expected, order=i, dispatch=j["tick"], waitQC=j["startQC"]-j["arriveQC"],
                        waitPack=j["startPack"]-j["arrivePack"]), f"{name} order {i}")
    check_queues(trace, rows)
    check_work(trace, rows, as_list(host["events"]))


def logs(folder, name, n):
    return (read_json(folder / (name+".json")),
            table(folder / (name+"_orders.csv"), ORDERS, 192),
            table(folder / (name+"_kpis.csv"), KPIS, n),
            table(folder / (name+"_diagnostics.csv"), DIAG, n))


def verify_case(seed, layout, pulse, policy, n, workspace):
    name = f"Aisle38_{policy}_L{layout}_N128_S{seed}_P{pulse}"
    check_model(name, n, workspace)
    trace = read_json(TRACES / f"{seed}_{policy}_P{pulse}.json")
    host, orders, samples, rows = logs(HOST, name, n)
    match(host, dict(seed=seed, layout=layout, pulse=pulse, policy=policy, outages=(seed==974517),
                     robots=128, orders=192, tickSeconds=2), name)
    match(host["host"], dict(engine="Simulink", version="26.2.0.3468271 (R2026b) Update 2", model=name, mode="normal", reopened=True,
          samples=n, states=1481, actions=649, indicators=11, cacheWidth=136 if policy=="Main38" else 4579,
          diagnosticWidth=34, matchedStates=True, matchedCache=True, matchedDiagnostics=True,
          maxActionError=0, maxKpiError=0), name)
    verify_trace(trace, host, orders, samples, rows, seed, layout, policy, pulse, n)
    print(f"PASS {name} | {n} samples | 384 grants | {trace['stats']['steps']}/800 rollout steps")
    return trace


def benchmark():
    """Check the common ceilings and all 32 scenarios with per-order C++ exits."""
    ledger = read_exits(originals())
    selected, seen = {}, set()
    metrics = CORE + [k+"_"+name for k in "gm" for name in DELAYS]
    fields = ["seed","fleet","layout","pulse"] + [k+"_"+name for k in CODES for name in metrics]
    with gzip.open(ROOT / "episodes38.csv.gz", "rt", newline="") as stream:
        reader = csv.reader(stream)
        require(next(reader)==fields, "C++ headers")
        for row in reader:
            seed, fleet, layout, pulse = map(int,row[:4])
            key = seed, layout, pulse
            require(key not in seen and len(row)==len(fields) and 972001<=seed<=974958 and
                    fleet==128 and 1<=layout<=8 and pulse in (0,1), f"C++ coverage at {key}")
            seen.add(key)
            for i, mode in enumerate(CODES):
                start = 4+i*len(metrics)+7
                reviews, steps, branches = map(int,row[start:start+3])
                require(0<=reviews<=3 and reviews<=branches<=4 and 0<=steps<=800 and
                        (mode in "gmf" or (reviews,steps,branches)==(0,0,0)), f"budget {key} {mode}")
            if key in ledger:
                values = dict(zip(fields,row))
                verify(ledger[key], values, key)
                selected[key] = values
    require(len(seen)==47328 and set(selected)==set(KEYS), "incomplete C++ replay")
    print(f"PASS {len(seen):,} paired scenarios x 8 policies | 32 detailed scenarios | 49,152 C++ exits")
    return ledger, selected


def check_replay(trace, ledger, grid):
    mode = MODE[trace["method"]]
    key = trace["seed"], trace["layout"], int(trace["pulse"])
    for j in trace["jobs"]:
        release, urgent, exits = ledger[key][j["job"]]
        match(j, dict(urgent=urgent, release=release, delivered=exits[CODES.index(mode)]),
              f"{mode} vs C++ {key} order {j['job']}")
    stats = trace["stats"]
    values = {k:stats["ordinary" if k=="p95" else k] for k in CORE}
    match({k:float(grid[key][mode+"_"+k]) for k in CORE}, values, f"{mode} vs C++ {key}")


def explain(cases):
    """Verify the simultaneous arrivals, the tie rule and the changed service order."""
    base, old, new = (cases[974517,5,1,k]["jobs"] for k in ("Carry36","Main37","Main38"))
    for jobs in (base,old,new):
        match(jobs[12], dict(job=13, robot=124, tick=2, release=1, urgent=False, qc=4,
              startQC=27, pack=4, arrivePack=38), "order 13")
    match(base[12], dict(startPack=41, delivered=60), "Carry36 order 13")
    match(old[12], dict(startPack=224, delivered=243), "Main37 order 13")
    match(new[12], dict(startPack=41, delivered=60), "Main38 order 13")
    for jobs, start in ((old,41),(new,52)):
        match(jobs[42], dict(job=43, robot=62, urgent=False, release=7, pack=4,
              arrivePack=38, startPack=start, delivered=start+19), "order 43")
        ready = [j["job"] for j in jobs if j["pack"]==4 and j["arrivePack"]<=41<=j["startPack"]]
        require(ready==[13,43], "packing station 4 queue")
    print("PASS 974517 L5 burst | #13 earlier by 366 s vs Main37 | #43 later by 22 s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-only", action="store_true", help="Check native traces and C++ ledgers only")
    args = parser.parse_args()
    cases = {}
    for key,(n,workspace) in CASES.items():
        seed,layout,pulse,policy = key
        if args.native_only:
            trace = read_json(TRACES / f"{seed}_{policy}_P{pulse}.json")
            verify_trace(trace, None, None, trace["ticks"], None, seed, layout, policy, pulse, n)
            cases[key] = trace
        else:
            cases[key] = verify_case(*key,n,workspace)
    explain(cases)
    ledger, grid = benchmark()
    for trace in cases.values():
        check_replay(trace, ledger, grid)
    count = sum(len(trace["ticks"]) for trace in cases.values())
    require(count==1067, "unexpected total samples")
    if args.native_only:
        print(f"PASS 4 native traces | {count:,} samples | 768 orders | 1,536 station grants "
              "| host and Simulink checks skipped")
        return
    print(f"PASS 4 archived SLX models | {count:,} samples x (11 KPIs + 34 diagnostics) "
          "| 768 host orders | 1,536 station grants | no Simulink execution")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration, OSError, IndexError, TypeError, ET.ParseError,
            csv.Error, EOFError, ArithmeticError, zipfile.BadZipFile) as exc:
        sys.exit(f"FAIL {exc}")
