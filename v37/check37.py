"""Audit the four archived Simulink cases and their benchmark rows, without MATLAB.

Run python -B v37/check37.py from the package root. This read-only check
inspects the saved models and logs. Use run_upgrade37 in MATLAB to rerun Simulink.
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
DIAG = ("tick eligibleIndex review hit miss aSteps bSteps credit spent remaining complete "
        "sixPass guardPass takeA maxUrgentDelay maxOrdinaryDelay skip clearB utilityDelta "
        "limitTicks earlierTicks laterTicks finishGain branchesUsed stepsLeft stopped").split()
CASES = {
    (972037, "Fixed35"): (3, 1, 243, "267a753ede194ff15193b338d95f186703db7d31c1c1d1de1c094d0b16c3e39a"),
    (972037, "Carry36"): (3, 1, 243, "03304d38b6a2501dec109e59c4117bb3275a0636f0fa8a27c8a9f26206b7edf9"),
    (972037, "Main37"): (3, 1, 232, "d06593aec32aa3f093241114d110505c8ac9d50286bcd7df728f5bf324f70d8b"),
    (972073, "Main37"): (5, 0, 248, "4a1d72d1d9ffbc55136f7317c9b5d2a33c0cb451f8465595140a7bace52605db"),
}
PREFIX = {"Fixed35": "f", "Carry36": "g", "FixedCap37": "t", "Main37": "m"}
FIELDS = ("finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches attempt "
          "accept timeout cap early late lateRush worst sumLate sumEarly gEarly gLate gLateRush "
          "gWorst gSumLate gSumEarly candEarly candLate candWorst candRush candFinish candSix").split()
MODES = "fgahetmb"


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
        ("Fleet state", "UnitDelay", dict(InitialCondition="fleetInitial37", SampleTime="2")),
        ("Review memory", "UnitDelay", dict(InitialCondition="cacheInitial37", SampleTime="2")),
        ("Observe fleet", "M-S-Function", dict(FunctionName="block261", Parameters="C37,1")),
        ("Dispatch and review", "M-S-Function", dict(FunctionName="block37", Parameters="C37")),
        ("Warehouse plant", "M-S-Function", dict(FunctionName="block261", Parameters="C37,3")),
        ("Service indicators", "M-S-Function", dict(FunctionName="block261", Parameters="C37,4")),
        ("Budget fields", "Selector", dict(InputPortWidth="26", Indices="[8 9 10]")),
        ("Compute cap", "Selector", dict(InputPortWidth="26", Indices="[24 25]")),
        *((label+" log", "ToWorkspace", dict(VariableName=var+"37", MaxDataPoints="inf"))
          for label, var in zip(("State", "Action", "Memory", "Review", "Indicator"),
                                ("states", "actions", "memory", "diagnostics", "indicators"))),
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
        ("Dispatch and review", 3, "Review log", 1), ("Fleet state", 1, "Service indicators", 1),
        ("Fleet state", 1, "State log", 1), ("Review memory", 1, "Memory log", 1),
        ("Dispatch and review", 1, "Action log", 1), ("Service indicators", 1, "Indicator log", 1),
        ("Dispatch and review", 3, "Budget fields", 1), ("Budget fields", 1, "Saved spent remaining", 1),
        ("Dispatch and review", 3, "Compute cap", 1), ("Compute cap", 1, "Branches used and steps left", 1),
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


def gate(adaptive, gain, early, late, rush, worst):
    cap = min(12, 2*max(0, gain)+early//8) if adaptive else 5
    return cap, not rush and worst <= cap and (not adaptive or late <= early)


def check_budget(policy, row, key):
    reviews, steps, branches, attempt, accept, timeout, cap = row[7:14]
    early, late, worst, rush, gain, six = row[26:]
    require(0 <= steps <= 800 and 0 <= reviews <= branches <= 4 and
            0 <= reviews <= 2+attempt and attempt in (0, 1) and
            min(timeout, accept) >= 0 and accept+timeout <= attempt and
            attempt == (reviews == 3), f"{key} {policy} budget")
    adaptive = policy not in "gt"
    if attempt and not timeout:
        limit, allowed = gate(adaptive, gain, early, late, rush, worst)
        require(min(early, late, worst, rush) >= 0 and worst <= late and six in (0, 1)
                and cap == limit and accept == (six and allowed), f"{key} {policy} gate")
    else:
        require(cap == (5 if attempt and not adaptive else -1) and not any(row[26:]),
                f"{key} {policy} invalid or incomplete candidate")


def benchmark():
    """Recheck every budget and third review, retaining rows for the archived cases."""
    selected, seen = {}, set()
    totals = [0, 0, 0]
    header = ["seed", "fleet", "layout", "pulse"] + [f"{p}_{f}" for p in MODES for f in FIELDS]
    details = ("seed layout pulse urgent g_eligible g_pending g_unfinished m_eligible "
               "m_pending m_unfinished m_wait g_wait b_halt").split()
    with gzip.open(ROOT / "episodes37.csv.gz", "rt", newline="") as f, \
            gzip.open(ROOT / "episodes37-diagnostics.csv.gz", "rt", newline="") as g:
        wide, aux = csv.reader(f), csv.reader(g)
        require(next(wide) == header and next(aux) == details, "benchmark headers")
        for vals, extra in zip(wide, aux, strict=True):
            key = tuple(map(int, vals[:4]))
            seed, fleet, layout, pulse = key
            require(len(vals) == len(header) and key not in seen and
                    972001 <= seed <= 974958 and fleet == 128 and
                    1 <= layout <= 8 and pulse in (0, 1), f"benchmark row {key}")
            seen.add(key)
            auxrow = list(map(int, extra))
            require(len(auxrow) == len(details) and auxrow[:3] == [seed, layout, pulse]
                    and auxrow[-1] in (0, 1), f"diagnostic row {key}")
            for i in (4, 7):
                eligible, waiting, active = auxrow[i:i+3]
                require(0 <= waiting <= active <= auxrow[3] <= 192 and
                        0 <= eligible <= 192 and (eligible or not active), f"{key} urgency counts")
            rows = {}
            for j, mode in enumerate(MODES):
                start = 4+j*len(FIELDS)
                raw = vals[start:start+len(FIELDS)]
                r = list(map(int, raw[:3])) + [float(raw[3])] + list(map(int, raw[4:]))
                check_budget(mode, r, key)
                rows[mode] = r
            for first, second in ("ga", "tm"):
                x, y = rows[first], rows[second]
                require(x[7:11] == y[7:11] and x[12] == y[12] and x[26:] == y[26:] and
                        (x[11] != y[11] or x[:7]+x[14:26] == y[:7]+y[14:26]),
                        f"{key} {first}/{second} unmatched comparisons")
            tight = min(rows["f"][8], rows["g"][8])
            require(rows["b"][8] <= tight and (rows["m"][8] > tight or rows["m"] == rows["b"]),
                    f"{key} tight replay")
            for i in range(3):
                totals[i] += rows["m"][10+i]
            if key in ((972037, 128, 3, 1), (972073, 128, 5, 0)):
                selected[seed] = {p:dict(zip(FIELDS, r)) for p, r in rows.items()}
                selected[seed]["aux"] = dict(zip(details, auxrow))
    require(len(seen) == 47328, "incomplete benchmark coverage")
    print(f"PASS {len(seen):,} paired scenarios x 8 policies | Main37 third reviews {totals[0]:,} "
          f"| accepted {totals[1]:,} | timed out {totals[2]:,}")
    return selected


@lru_cache(None)
def scene(layout):
    """Rebuild layouts 3 and 5 and private endpoint distances as in scene28."""
    root = ROOT.parent / "native"
    a = read_json(root / "layout.json")
    orig = read_json(root / "variants28.json")["transverse"]
    extra = 8 if layout == 5 else 0
    w, h = a["W"]+extra, a["H"]

    def point(u):
        y, x = divmod(u, 42)
        return [x+extra*(x >= 21), y]

    def shift(kind, n):
        v = a[kind]
        k = n if extra else 0
        return [point(u) for u in v[-k:]+v[:-k]]

    homes, q, b = shift("homes", -11), shift("q", 3), shift("b", -5)
    walls = [point(u) for u in orig]
    walls += [[x, y] for y in sorted({t//42 for t in orig}) for x in range(21, 21+extra)]
    geo = dict(W=w, H=h, home=homes[:128], q=q, b=b, walls=walls)
    slots = [point(u) for u in sorted({j[1] for j in a["jobs"]})]
    if layout == 5:
        slots = [slots[(17*i+29) % 73] for i in range(73)]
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


@lru_cache(None)
def demand(seed):
    with (ROOT.parent / "data" / "holdout35.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = []
        for row in csv.DictReader(f):
            if int(row["seed"]) == seed:
                rows.append({k:int(v) for k,v in row.items()})
                if len(rows) == 192:
                    break
    require(len(rows) == 192, f"missing orders {seed}")
    return rows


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


def verify_trace(trace, archive, seed, layout, policy, pulse, n):
    name = f"{seed} {policy}"
    match(trace, dict(seed=seed, layout=layout, pulse=pulse, method=policy, fleet=128,
                      outages=(seed == 972073), tickSeconds=2), name)
    jobs, samples, stats = trace["jobs"], trace["ticks"], trace["stats"]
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
    mode = PREFIX[policy]
    metrics = {k:stats[k] for k in FIELDS[:10] if k != "p95"}
    match(archive[mode], dict(metrics, p95=p95, attempt=stats["extra"], accept=stats["admitted"],
          timeout=stats["timeouts"], cap=stats["limitTicks"]), name+" vs C++")
    if mode in "gm":
        t = as_list(trace["reviewTicks"])[0]
        u = [j for j in jobs if j["urgent"]]
        match(archive["aux"], {"urgent":len(u), mode+"_eligible":stats["eligible"],
              mode+"_wait":stats["wait"], mode+"_unfinished":sum(j["delivered"]>t for j in u),
              mode+"_pending":sum(j["tick"]>=t for j in u)}, name+" urgency")


def as_list(v):
    return v if isinstance(v, list) else [v]


def check_diagnostics(trace, host, rows, reference):
    """Replay the accounting. All archived host reviews completed, including rejected proposals."""
    name, policy = host["host"]["model"], trace["method"]
    stats = trace["stats"]
    events = as_list(host["events"])
    reviews, overrides = [], []
    index = used = branches = hits = credit = spent = 0
    cap = -1
    for t, row in enumerate(rows):
        label = f"{name} diagnostics {t}"
        require(all(math.isfinite(v) and (k == "utilityDelta" or v.is_integer())
                    for k,v in row.items()), label)
        i, a, b = row["eligibleIndex"], row["aSteps"], row["bSteps"]
        if i:
            match(row, events[index], label)
            index += 1
            require(t >= 112 and t%2 == 0 and i == index and
                    0 < trace["ticks"][t]["pending"] <= 16 and
                    any(j["tick"] == t for j in trace["jobs"]), label+" eligibility")
        if i and i <= (2 if policy == "Fixed35" else 3):
            reviews.append(t)
            hit = i >= 2 and policy != "Fixed35"
            hits += hit
            # In these cases the default remains unchanged until the final review.
            require(a > 0 and row["clearB"] > t and b == (0 if hit else row["clearB"]-t)
                    and row["clearB"] == rows[reviews[0]]["clearB"], label+" rollout")
            used += a+b
            branches += 2-hit
            if i == 2 and hit:
                credit = row["clearB"]-t
            guard = True
            if i == 3:
                spent = a
                require(row["clearB"]-t <= credit and a <= credit, label+" credit")
                cap, guard = gate(policy=="Main37", row["finishGain"], row["earlierTicks"],
                                  row["laterTicks"], row["maxUrgentDelay"], row["maxOrdinaryDelay"])
                match(reference, dict(candFinish=row["finishGain"], candEarly=row["earlierTicks"],
                      candLate=row["laterTicks"], candWorst=max(row["maxUrgentDelay"], row["maxOrdinaryDelay"]),
                      candRush=0, candSix=(row["sixPass"] and row["utilityDelta"]>1e-8)), label)
            take = guard and row["sixPass"] and row["utilityDelta"]>1e-8
            require(row["sixPass"] in (0,1) and row["maxUrgentDelay"] == 0 and
                    0 <= row["maxOrdinaryDelay"] <= row["laterTicks"] and row["earlierTicks"] >= 0,
                    label+" delays")
            match(row, dict(hit=hit, review=1, complete=1, guardPass=guard, limitTicks=cap, takeA=take), label)
            if take:
                overrides.append(t)
        else:
            empty = dict.fromkeys(DIAG[2:7]+DIAG[10:23], 0)
            match(row, dict(empty, limitTicks=-1), label)
        match(row, dict(tick=t, miss=0, skip=0, stopped=0, credit=credit, spent=spent, remaining=credit-spent,
                        branchesUsed=branches, stepsLeft=800-used), label)
        require(0 <= used <= 800 and 0 <= branches <= 4 and 0 <= spent <= credit, label+" budget")
    require(index == len(events) and reviews == as_list(trace["reviewTicks"]) and
            overrides == as_list(trace["overrideTicks"]), name+" review indices")
    match(stats, dict(steps=used, branches=branches, hits=hits, saved=credit, credit=credit, spent=spent,
          remaining=credit-spent, overrides=len(overrides), eligible=index, reviews=len(reviews),
          extra=(len(reviews)==3), admitted=(len(reviews)==3 and reviews[2] in overrides),
          timeouts=0, skips=0, misses=0, limitTicks=cap), name)


def verify_case(seed, policy, archive):
    layout, pulse, n, workspace = CASES[seed, policy]
    name = f"Aisle37_{policy}_L{layout}_N128_S{seed}_P{pulse}"
    check_model(name, n, workspace)
    trace = read_json(TRACES / f"{seed}_{policy}.json")
    verify_trace(trace, archive, seed, layout, policy, pulse, n)
    host = read_json(HOST / (name+".json"))
    match(host, dict(seed=seed, layout=layout, pulse=pulse, outages=trace["outages"], policy=policy,
                     robots=128, orders=192, tickSeconds=2), name)
    match(host["host"], dict(engine="Simulink", version="26.2.0.3468271 (R2026b) Update 2", model=name, mode="normal", reopened=True,
          samples=n, states=1481, actions=521, indicators=11, cacheWidth=4451, diagnosticWidth=26,
          matchedStates=True, matchedCache=True, matchedDiagnostics=True,
          maxActionError=0, maxKpiError=0), name)
    samples = table(HOST / (name+"_kpis.csv"), KPIS, n)
    orders = table(HOST / (name+"_orders.csv"), ORDERS, 192)
    rows = table(HOST / (name+"_diagnostics.csv"), DIAG, n)
    for t, sample in enumerate(samples):
        match(sample, trace["ticks"][t], f"{name} sample {t}")
    for i, (row, j) in enumerate(zip(orders, trace["jobs"]), 1):
        match(row, dict(order=i, release=j["release"], urgent=j["urgent"], dispatch=j["tick"],
                        robot=j["robot"], qc=j["qc"], pack=j["pack"], delivered=j["delivered"]), name)
    match(host["stats"], trace["stats"], name)
    check_diagnostics(trace, host, rows, archive[PREFIX[policy]])
    print(f"PASS {name} | {n} samples | 192 orders | {trace['stats']['steps']}/800 steps")
    return trace, rows


def changes(before, after):
    return {j["job"]:j["delivered"]-old["delivered"] for old,j in zip(before["jobs"], after["jobs"])
            if j["delivered"] != old["delivered"]}


def contrast(cases, archive):
    fixed = cases[972037, "Fixed35"][0]
    carry = cases[972037, "Carry36"][0]
    early = cases[972037, "Main37"][0]
    require(fixed["jobs"] == carry["jobs"] and fixed["ticks"] == carry["ticks"], "reference agreement")
    delta = changes(carry, early)
    urgent = [d for i,d in delta.items() if early["jobs"][i-1]["urgent"]]
    counts = dict(early=sum(d<0 for d in delta.values()), late=sum(d>0 for d in delta.values()),
                  lateRush=sum(d>0 for d in urgent), worst=max(delta.values()),
                  sumLate=sum(max(0,d) for d in delta.values()), sumEarly=sum(max(0,-d) for d in delta.values()))
    ref = archive[972037]["m"]
    match(ref, counts, "early change vs Fixed35")
    match(ref, {"g"+k[0].upper()+k[1:]:v for k,v in counts.items()}, "early change vs Carry36")
    require(delta[164] == -30 and delta[187] == 61 and len(urgent) == 8, "early example")
    print(f"PASS 972037 vs Carry36 | {counts['early']} earlier, {counts['late']} later, "
          f"{192-len(delta)} unchanged | worst delay {2*counts['worst']} s")

    main, diagnostics = cases[972073, "Main37"]
    base = read_json(TRACES.parent / "contrast" / "972073_FixedCap37.json")
    verify_trace(base, archive[972073], 972073, 5, "FixedCap37", 0, 252)
    require(main["ticks"][:129] == base["ticks"][:129] and
            main["reviewTicks"] == base["reviewTicks"] == [122,124,128] and
            not base["overrideTicks"] and as_list(main["overrideTicks"]) == [128],
            "gate contrast prefix")
    delta = changes(base, main)
    require(delta == {81:-25,107:-9,127:8,145:11,153:5,170:-6,175:4,183:-3} and
            all(not main["jobs"][i-1]["urgent"] for i in delta), "gate contrast orders")
    a, b = main["stats"], base["stats"]
    gain = b["finish"]-a["finish"]
    win = sum(max(0,-d) for d in delta.values())
    loss = sum(max(0,d) for d in delta.values())
    worst = max(delta.values())
    six = all(a[k] <= b[k] for k in ("finish", "wh", "rush", "ordinary", "p99", "maximum"))
    require(six and a["utility"] > b["utility"]+1e-8 and b["limitTicks"] < worst <= a["limitTicks"],
            "counterfactual decision")
    match(diagnostics[128], dict(aSteps=a["clear"]-128, clearB=b["clear"], maxUrgentDelay=0,
          maxOrdinaryDelay=worst, earlierTicks=win, laterTicks=loss, finishGain=gain,
          sixPass=six, utilityDelta=a["utility"]-b["utility"], takeA=1), "third review")
    print(f"PASS 972073 vs native FixedCap37 | early {win}, late {loss}, worst {worst} ticks "
          f"| limits {b['limitTicks']} -> {a['limitTicks']} ticks | saved {2*gain} s at last exit")


def main():
    archive = benchmark()
    cases = {(s,p):verify_case(s,p,archive[s]) for s,p in CASES}
    contrast(cases, archive)
    count = sum(len(rows) for _,rows in cases.values())
    require(count == 966, "sample count")
    print(f"PASS 4 archived SLX models | {count} samples x (11 KPIs + 26 diagnostics) "
          "| 768 host orders | independent checks only, no Simulink execution")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration, OSError, IndexError, TypeError, ET.ParseError,
            csv.Error, EOFError, ArithmeticError, zipfile.BadZipFile) as exc:
        sys.exit(f"FAIL {exc}")
