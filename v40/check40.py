"""Read-only audit of the archived V40 runs, using only Python 3.10+.

Run python -B v40/check40.py, or append --native-only to skip host records.
Use run_upgrade40 in MATLAB to repeat the simulation. Host JSON records
contain comparisons made after reopening each SLX.
"""

import argparse
import csv
import hashlib
import json
import lzma
import math
import sys
import zipfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
HOST = ROOT / "host"
TRACES = ROOT / "matlab" / "traces"
# The original travel, outage, energy and service models remain unchanged.
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "analysis"))
from verify_orders40 import CODES, KEYS, originals, read_exits, verify, frozen
sys.path.insert(0, str(ROOT.parent / "v37"))
from check37 import (DIAG as REVIEW, KPIS, ORDERS as BASE_ORDERS, as_list, demand,
                     drive, match, read_json, reconstruct, require, table)

STAGES = "arrivePick arriveQC startQC arrivePack startPack startBelt returned".split()
ORDERS = BASE_ORDERS + STAGES + ["waitQC", "waitPack"]
DIAG = REVIEW + "queueQC queuePack grantQC grantPack peakQC peakPack changedQC changedPack".split()
CASES = {
    (974125,8,0,"Main38"):  (260, "2c3c353989f102210905722f3a1c7f944ef255235c80ea696b4a568284841f61"),
    (974125,8,0,"Main39"):  (276, "768a8c524f4049e8c547f0063326ca76f25f7a9beeb14e0af8c7db144a076695"),
    (974125,8,0,"Fixed39"): (280, "f650de74885029a2d4d013fb138364793b4e021485163581f0acfd25afe31d45"),
    (974125,8,0,"Main40"):  (250, "fec43e2b957937b564125095e0b84ea6c588ebb9e1c6d32bc1711eaca5ad22ea"),
    (974189,5,0,"Main40"):  (248, "04908d5a381d8dfef82f328eee471d89fb2d283f2c6035f9e4eb8ca4126b3390"),
    (972128,8,1,"Main40"):  (300, "4d00343945ed95e527c5918eb31a1dd9f427a6cc600cc64a2f8ed178c3babd8d"),
}
MODE = {"Main38":"h", "Main39":"v", "Fixed39":"c", "Main40":"f"}
CORE = ("finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches wait clear "
        "pre95 pre99 premax pre120 pre180").split()
DELAYS = "early late lateRush worst sumLate sumEarly over10 over24 over60 over120 over240 worstID".split()
T, R, Y = 11, 300, 1


@lru_cache(None)
def scene(layout):
    """Rebuild layouts 5 and 8 and private endpoint distances as in scene28."""
    root = ROOT.parent / "native"
    a = read_json(root / "layout.json")
    orig = read_json(root / "variants28.json")["transverse"]
    require(layout in (5,8),"unsupported layout")
    extra = 8 if layout == 5 else 16
    w, h = a["W"]+extra, a["H"]

    def point(u):
        y, x = divmod(u, 42)
        return [x+extra*(x >= 21), y]

    def shift(kind, n):
        v = a[kind]
        k = n
        return [point(u) for u in v[-k:]+v[:-k]]

    walls = [point(u) for u in orig]
    slots = [point(u) for u in sorted({j[1] for j in a["jobs"]})]
    if layout == 8:
        homes, q, b = shift("homes",17), shift("b",-9), shift("q",5)
        walls += [[x+5*(i%2),y] for i,y in enumerate((5,9,12,15,18,21,24,28)) for x in range(21,32)]
        slots = [slots[(41*i+5)%73] for i in range(73)]
    else:
        homes, q, b = shift("homes",-11), shift("q",3), shift("b",-5)
        walls += [[x,y] for y in sorted({t//42 for t in orig}) for x in range(21,29)]
        slots = [slots[(17*i+29)%73] for i in range(73)]
    geo = dict(W=w, H=h, home=homes[:128], q=q, b=b, walls=walls)
    interior = {(x,y) for x in range(1, w-1) for y in range(1, h-1)} - set(map(tuple, walls+homes))
    doors = [(x,y+(1 if y < 16 else -1)) for x,y in homes]
    doors += [(x+(1 if x < 20 else -1),y) for x,y in q+b]
    endpoints = dict(zip(map(tuple, homes+q+b), doors))
    distances = {}
    for start, door in endpoints.items():
        wave, d = [door], {door:1}
        for x,y in wave:
            for v in ((x-1,y),(x+1,y),(x,y+1),(x,y-1)):
                if v in interior and v not in d:
                    d[v] = d[x,y]+1
                    wave.append(v)
        d.update({p:d[z]+1 for p,z in endpoints.items()})
        distances[start] = d
    return geo, slots, distances


def check_jobs(trace):
    seed, pulse = trace["seed"], trace["pulse"]
    geo, slots, distances = scene(trace["layout"])
    inputs = demand(seed)
    match(trace, dict(geo, pick=[slots[row["sku"] % len(slots)] for row in inputs]), "map")
    for i,(j, src, pick) in enumerate(zip(trace["jobs"], inputs, trace["pick"], strict=True), 1):
        label = f"{seed} order {i}"
        release = src["release"]
        require(src["line"] == i and release == (src["seconds"]+45)//90 and
                src["kg"] == 10+min(80,2*src["quantity"]) and src["rush"] in (0,1), label)
        if pulse and 8 <= release < 52:
            release = 52
        require(release <= j["tick"] and j["tick"]%2 == 0 and
                1 <= j["robot"] <= 128 and 1 <= j["qc"] <= 24 and 1 <= j["pack"] <= 24 and
                j["arriveQC"] <= j["startQC"] and j["arrivePack"] <= j["startPack"], label)
        h, q, b = (tuple(geo[role][j[k]-1]) for role,k in (("home","robot"),("q","qc"),("b","pack")))
        d = [distances[h][tuple(pick)], distances[q][tuple(pick)], distances[b][q], distances[h][b]]
        load = j["tick"]+d[0]
        move = j["arriveQC"]-load-4
        pack = j["startBelt"]-j["startPack"]
        if trace["outages"]:
            move -= max(0, min(50,j["arriveQC"])-max(42,load+4))
            if j["pack"] <= 6:
                pack -= max(0, min(112,j["startBelt"])-max(72,j["startPack"]))
        require(move == d[1] and pack == 11, label+" service")
        match(j, dict(job=i, urgent=src["rush"], kg=src["kg"], release=release, distance=d,
                      arrivePick=load, arrivePack=j["startQC"]+8+d[2],
                      returned=j["startBelt"]+d[3], delivered=j["startBelt"]+8), label)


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
        ("Fleet state", "UnitDelay", dict(InitialCondition="fleetInitial40", SampleTime="2")),
        ("Controller memory", "UnitDelay", dict(InitialCondition="cacheInitial40", SampleTime="2")),
        ("Observe fleet", "M-S-Function", dict(FunctionName="block261", Parameters="C40,1")),
        ("Dispatch and grants", "M-S-Function", dict(FunctionName="block40", Parameters="C40")),
        ("Warehouse plant", "M-S-Function", dict(FunctionName="plantBlock38", Parameters="C40")),
        ("Service indicators", "M-S-Function", dict(FunctionName="block261", Parameters="C40,4")),
        ("Peak waits", "Selector", dict(InputPortWidth="34", Indices="[31 32]")),
        ("Queue sizes", "Selector", dict(InputPortWidth="34", Indices="[27 28]")),
        *((label+" log", "ToWorkspace", dict(VariableName=var+"40", MaxDataPoints="inf"))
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
    method = trace["method"]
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
                    threshold = max(1, T-min(age//16,8)) if method == 'Main38' else T
                    score = (wait >= threshold)*(10000+10*wait) + j["urgent"]*R + age*Y
                    if method != "Main38":
                        score += 20000*j["urgent"] + (2*j["distance"][3] if key=="Pack" else 0)
                    ranked.append((score, -j["robot"]))
                winner = -max(ranked)[1]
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
    """All six archived controllers use the direct path."""
    stats = trace["stats"]
    method = trace["method"]
    index = 0
    for t,row in enumerate(rows):
        label = f"{method} control tick {t}"
        i = row["eligibleIndex"]
        if i:
            require(set(events[index])==set(DIAG), label+" fields")
            match(row, events[index], label)
            index += 1
            require(t>=112 and t%2==0 and i==index and
                    0<trace["ticks"][t]["pending"]<=16 and
                    any(j["tick"]==t for j in trace["jobs"]), label+" eligibility")
        match(row, dict(dict.fromkeys(REVIEW,0), tick=t,eligibleIndex=i,
                        limitTicks=-1,stepsLeft=800), label)
    require(index==len(events) and not as_list(trace["reviewTicks"]) and
            not as_list(trace["overrideTicks"]), method+" review indices")
    match(stats, dict(steps=0,branches=0,hits=0,saved=0,credit=0,spent=0,remaining=0,
          overrides=0,eligible=index,reviews=0,extra=0,admitted=0,timeouts=0,
          skips=0,misses=0,limitTicks=-1), method)


def verify_trace(trace, host, orders, samples, rows, seed, layout, policy, pulse, n):
    name = f"{seed} {policy}"
    match(trace, dict(seed=seed, layout=layout, pulse=pulse, method=policy, fleet=128,
                      outages=True, tickSeconds=2), name)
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
    name = f"Aisle40_{policy}_L{layout}_N128_S{seed}_P{pulse}"
    check_model(name, n, workspace)
    trace = read_json(TRACES / f"{seed}_{policy}_P{pulse}.json")
    host, orders, samples, rows = logs(HOST, name, n)
    match(host, dict(seed=seed, layout=layout, pulse=pulse, policy=policy, outages=True,
                     robots=128, orders=192, tickSeconds=2), name)
    match(host["host"], dict(engine="Simulink", version="26.2.0.3468271 (R2026b) Update 2", model=name, mode="normal", reopened=True,
          samples=n, states=1481, actions=649, indicators=11, cacheWidth=136,
          diagnosticWidth=34, matchedStates=True, matchedCache=True, matchedDiagnostics=True,
          maxActionError=0, maxKpiError=0), name)
    verify_trace(trace, host, orders, samples, rows, seed, layout, policy, pulse, n)
    print(f"PASS {name} | {n} samples | 384 grants | {trace['stats']['steps']}/800 rollout steps")
    return trace


def benchmark():
    """Check the common ceilings and all 144 scenarios with per-order C++ exits."""
    ledger = read_exits(originals())
    frozen(ledger)
    selected, seen = {}, set()
    metrics = CORE + [k+"_"+name for k in "ghvc" for name in DELAYS]
    fields = ["seed","fleet","layout","pulse"] + [k+"_"+name for k in CODES for name in metrics]
    with lzma.open(ROOT / "episodes40.csv.xz", "rt", newline="") as stream:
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
                        (mode=="g" or (reviews,steps,branches)==(0,0,0)), f"budget {key} {mode}")
            span = len(metrics)
            require(row[4+7*span:4+8*span]==row[4+8*span:], f"CPU shortcut discrepancy {key}")
            if key in ledger:
                values = dict(zip(fields,row))
                verify(ledger[key], values, key)
                selected[key] = values
    require(len(seen)==47328 and set(selected)==set(KEYS), "incomplete C++ replay")
    # Check the ablations cited in the walkthrough against individual exits.
    for key,job,no_group,no_slack,final in (
            ((974125,8,0),111,63,159,63), ((974125,8,0),136,82,195,82),
            ((974189,5,0),93,71,71,71), ((974189,5,0),171,109,198,109),
            ((972128,8,1),157,160,232,184)):
        exits = ledger[key][job][2]
        require(tuple(exits[CODES.index(m)] for m in "abf")== (no_group,no_slack,final),
                f"reported ablations {key} #{job}")
    print(f"PASS {len(seen):,} paired scenarios x 9 policies | 144 detailed scenarios | 248,832 C++ exits")
    return ledger, selected


def check_replay(trace, ledger, grid):
    mode = MODE[trace["method"]]
    key = trace["seed"], trace["layout"], int(trace["pulse"])
    for j in trace["jobs"]:
        release, urgent, exits = ledger[key][j["job"]]
        match(j, dict(urgent=urgent, release=release, delivered=exits[CODES.index(mode)]),
              f"{mode} vs C++ {key} order {j['job']}")
    stats = trace["stats"]
    values = {k:stats["ordinary" if k=="p95" else k] for k in CORE[:12]}
    pre = sorted(j["tick"]-j["release"] for j in trace["jobs"] if not j["urgent"])
    values.update(pre95=pre[math.ceil(.95*len(pre))-1], pre99=pre[math.ceil(.99*len(pre))-1],
                  premax=pre[-1], pre120=sum(v>60 for v in pre), pre180=sum(v>90 for v in pre))
    match({k:float(grid[key][mode+"_"+k]) for k in CORE}, values, f"{mode} vs C++ {key}")


TRAIL = ("tick order age pending free opportunity poolSize seeded poolPosition inPool "
         "immediate selected robot bestPickup agentPickup span fillRank deadline").split()
SIGNALS = "samePickup remaining firstInGroup groupBid slackBid pickupRoom".split()
C40 = {"T":50,"C":1,"S":1,"B":0,"Group":2000,"Same":13500,
       "Cap":5,"To":108,"E":240,"Brake":-200}
GAP = "tick order decidedCost forcedCost gap".split()


def trail(trace, order, counts):
    """Check the logged pool and timing. Run probe40 to recompute the auction itself."""
    method = trace["method"]
    prefix = f"{trace['seed']}_{method}_P{int(trace['pulse'])}"
    jobs = trace["jobs"]
    focal, pick = jobs[order-1], tuple(trace["pick"][order-1])
    release, dispatch = focal["release"], focal["tick"]
    fields = TRAIL+SIGNALS if method=="Main40" else TRAIL
    rows = table(TRACES / f"{prefix}_order{order}.csv", fields, dispatch-release+1)
    geo, _, distances = scene(trace["layout"])
    # The initial charges cannot have completed yet. Even a fully loaded
    # robot moving at every tick could not have triggered another charge.
    peak = max(64,drive(0),*(drive(j["kg"]) for j in jobs))
    require(not focal["urgent"] and dispatch<math.ceil((648000-93312)/2160)
            and dispatch*peak < (38-18)*6480, prefix+" charge interval")
    ready = {i+1 for i in range(128) if i%17!=5}
    admitted = []
    for t, row in enumerate(rows,release):
        label = f"{prefix} #{order} tick {t}"
        require(all(v.is_integer() for v in row.values()), label+" fractional entry")
        free = ready-{j["robot"] for j in jobs if j["tick"]<t<j["returned"]}
        pending = sum(j["release"]<=t<=j["tick"] for j in jobs)
        batch = min(len(free),pending,4) if t%2==0 else 0
        require(sum(j["tick"]==t for j in jobs)==batch, label+" dispatch count")
        match(row, dict(tick=t, order=order, age=t-release, pending=pending, free=len(free),
                        opportunity=batch>0, selected=t==dispatch,
                        robot=focal["robot"] if t==dispatch else 0), label)
        if not batch:
            match(row, dict(dict.fromkeys(fields[6:],0), deadline=-1), label)
            continue
        cap = trace["ticks"][t+1]["capacity"]
        span = min(distances[tuple(q)][pick]+distances[tuple(b)][tuple(q)]
                   for q in geo["q"][:cap] for b in geo["b"][:cap])
        options = {distances[tuple(geo["home"][i-1])][pick] for i in free}
        best, size = min(options), min(16,pending)
        target = {"Fixed39":50, "Main38":128-best-span-min(64,pending)//4,
                  "Main39":50-(4*min(80,pending)+5*span)//10,
                  "Main40":C40["T"]-(C40["C"]*min(80,pending)+C40["S"]*span+C40["B"]*best)//10}[method]
        match(row, dict(poolSize=size, bestPickup=best, span=span, deadline=target), label)
        require(row["agentPickup"] in options, label+" candidate robot")
        if method=="Main40":
            peers = [j["job"] for j,p in zip(jobs,trace["pick"],strict=True)
                     if not j["urgent"] and j["release"]<=t<=j["tick"] and tuple(p)==pick]
            age = t-release
            remaining = sum(j["tick"]>=t for j in jobs)
            first = min(peers)==order
            room = max(0,18-best)
            weight = min(C40["Cap"],len(peers)-1)
            group = 0
            if len(peers)>1 and remaining<=C40["To"]:
                group = C40["Group"]*weight + C40["Same"]*first
            old = 50-(4*min(80,pending)+5*span)//10
            slack = 39*(max(0,age-target)-max(0,age-old))
            if remaining>96:
                slack += (C40["E"]+150)*best
            if pending<=48:
                slack += C40["Brake"]*best
            match(row,dict(samePickup=len(peers),remaining=remaining,firstInGroup=first,
                           groupBid=group,slackBid=slack,pickupRoom=room),label)
        pos, rank = row["poolPosition"], row["fillRank"]
        require(0<=pos<=size and 0<=rank<=pending-batch and
                ((rank==0 and 0<pos<=batch) or
                 (rank>0 and pos==(batch+rank if batch+rank<=size else 0))), label+" refill")
        match(row, dict(seeded=rank==0, inPool=pos>0), label)
        require(row["immediate"] in (0,1) and
                max(row["selected"],row["immediate"])<=row["inPool"], label+" selection")
        if pos:
            admitted.append(t)
    actual = tuple(sum(row[k] for row in rows) for k in
                   ("opportunity","seeded","inPool","immediate","selected"))
    require(actual==counts, prefix+" opportunity counts")
    gaps = {}
    if admitted:
        costs = table(TRACES / f"{prefix}_gap{order}.csv", GAP, len(admitted))
        for t, row in zip(admitted,costs,strict=True):
            require(all(v.is_integer() for v in row.values()) and row["gap"]>=0, prefix+" cost")
            match(row,dict(tick=t,order=order,gap=row["forcedCost"]-row["decidedCost"]),prefix)
            gaps[t] = row
        require(gaps[dispatch]["gap"]==0,prefix+" actual match")
    return {int(r["tick"]):r for r in rows}, gaps


def explain(cases):
    for mode, counts in {
        "Main38":((7,0,3,0,1),(61,1,23,1,1)),
        "Main39":((60,4,12,3,1),(60,1,9,1,1)),
        "Fixed39":((7,0,3,0,1),(61,2,24,1,1)),
    }.items():
        case = cases[974125,8,0,mode]
        require(case["pick"][110]==case["pick"][135]==[3,7], "same pickup")
        for job,count in zip((111,136),counts,strict=True):
            by_tick,gaps = trail(case,job,count)
            if mode=="Main39":
                for t,best,gap in ((120,10,9676),(126,11,1384),(128,30,0)):
                    match(by_tick[t],dict(inPool=1,bestPickup=best,selected=t==128),mode)
                    match(gaps[t],dict(gap=gap),mode)
        if mode=="Main39":
            for j,robot,travel,exit_tick in ((111,22,53,219),(136,106,56,222)):
                match(case["jobs"][j-1],dict(robot=robot,tick=128,arrivePick=128+travel,
                      delivered=exit_tick),mode)
        else:
            match(case["jobs"][110],dict(tick=12,robot=90,delivered=63),mode)
    cases40 = {seed:c for (seed,_,_,m),c in cases.items() if m=='Main40'}
    for seed,job,tick,robot,exit_tick,counts in (
        (972128,157,126,18,184,(34,0,8,0,1)),
        (974125,111,12,90,63,(7,1,4,1,1)),
        (974125,136,18,102,82,(10,3,6,3,1)),
        (974189,93,16,12,71,(7,1,5,1,1)),
        (974189,171,40,14,109,(19,1,7,1,1)),
    ):
        case = cases40[seed]
        match(case["jobs"][job-1],dict(job=job,tick=tick,robot=robot,delivered=exit_tick),f"{seed} #{job}")
        by_tick,_ = trail(case,job,counts)
        active = [int(t) for t,r in by_tick.items() if r["groupBid"]]
        if job==157:
            require(len(active)==18 and active[0]==84 and active[-1]==126, "group activation")
            match(by_tick[126],dict(groupBid=15500,slackBid=-702,samePickup=2,
                                    immediate=0,selected=1), "order 157")
        else:
            require(not active, f"unexpected shared-pickup adjustment on {job}")
    files = sorted(TRACES.glob("*.csv"))
    raw = b"".join(f.name.encode()+b"\n"+f.read_bytes().replace(b"\r\n",b"\n") for f in files)
    require(len(files)==22 and hashlib.sha256(raw).hexdigest()==
            "8a656b1b4ecac63e096a94b11697293606998a5b8ec990efaf1fbcf0d82ce38b", "archived decision trails")
    print("PASS 11 dispatch trails | 104 in-pool comparisons | 5 focal orders")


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
    require(count==sum(n for n,_ in CASES.values()), "unexpected total samples")
    if args.native_only:
        print(f"PASS 6 native traces | {count:,} samples | 1,152 orders | 2,304 station grants "
              "| host and Simulink checks skipped")
        return
    print(f"PASS 6 archived SLX models | {count:,} samples x (11 KPIs + 34 diagnostics) "
          "| 1,152 host orders | 2,304 station grants | no Simulink execution")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration, OSError, IndexError, TypeError, ET.ParseError,
            csv.Error, EOFError, ArithmeticError, lzma.LZMAError, zipfile.BadZipFile) as exc:
        sys.exit(f"FAIL {exc}")
