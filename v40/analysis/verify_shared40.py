"""Reproduce the matched timing comparison when controls get the same kernels."""
import argparse
import itertools
from audit40 import CLOCK, GRID, HERE, decode, development, load_inputs, require, rows
from verify40 import timing_rows, serialize, verify_or_write

SHARED = HERE.parent/"shared"/"clock40.csv.gz"


def calculate():
    index,_ = load_inputs()
    timetable = {}
    expected = itertools.product(list(index)[::127],(128,),range(1,9),(0,1))
    for key,(k,a),(l,b) in zip(expected,rows(CLOCK,True),rows(SHARED,True),strict=True):
        require(key==k==l and a[:-9]==b[:-9],"Shared clock drift",key)
        timetable[key] = (a[:-9],tuple(map(int,a[-9:])),tuple(map(int,b[-9:])))
    samples = [[],[]]
    for key,record in rows(GRID):
        if key not in timetable:
            continue
        data,left,right = timetable.pop(key)
        seed,_,layout,pulse = key
        require(record==data and min(left+right)>0,"Clock or episode drift",key)
        w = index[seed]
        xs = decode(data)
        for out,times in zip(samples,(left,right)):
            out.append((pulse,development(seed,w.day,layout),pulse and not w.changed,times,w.priority,xs))
    require(not timetable,"Incomplete clock cases")
    return [timing_rows(sample) for sample in samples]


def report(rows,primary):
    active = [r for r in rows if r["scope"]=="test" and r["sample"]=="active"]
    def saved(table,reference):
        return next(r["total_saving_pct"] for r in table if r["scope"]=="test"
                    and r["sample"]=="active" and r["reference"]==reference)
    intro = [
        "# What happens when the controls use the same optimized code?", "",
        f'Main40 time savings against Main39 changed from **{saved(primary,"Main39"):+.2f}%** '
        f'with the original Main39 implementation to **{saved(rows,"Main39"):+.2f}%** with '
        f'shared kernels. Against its own scalar ablation, Main40 saved **{saved(rows,"NoFast40"):+.2f}%** '
        'in the shared build. These comparisons distinguish the implementation benefit from '
        'the cost of the additional scheduling rules.', "",
        "The [shared build](../shared/clock40.csv.gz) offers the same optimized scans and exact "
        "16-column vectorized matching path to Main40 and all controls. Only NoFast40 deliberately "
        "disables them. The comparison holds scheduling rules fixed for each policy. "
        "The audit requires every one of the 384 raw cases to reproduce all 585 recorded policy fields "
        "in both builds and the original replay.", "",
        "This table covers 291 evaluation scenarios after exclusions. Each controller runs once for "
        "warm-up and four times in interleaved order on a single thread. Times include simulation "
        "and scheduling. Each scenario contributes its mean time over the four runs. A positive saving "
        "means less total time for Main40 within the shared build.", "",
        "| Reference | Main40 (µs) | Reference (µs) | Time saved (%) | Main40 faster | Main40 dominates | Control dominates |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for r in active:
        intro.append(f'| {r["reference"]} | {r["mean_us"]:.2f} | {r["reference_us"]:.2f} | '
                     f'{r["total_saving_pct"]:+.2f} | {r["faster"]} | '
                     f'{r["pareto_seven"]} | {r["dominated_seven"]} |')
    intro.extend(["",
        "Dominance counts a scenario if one policy improves at least one outcome without losing on "
        "any of seven outcomes. These are throughput, energy per order, urgent mean, ordinary P95, P99, "
        "maximum and episode time. Identical service outcomes leave only timing in the comparison with NoFast40.",
        "", "### Runtime by release pattern", "",
        "| Reference | Natural saving (%) | Burst saving (%) |",
        "|---|---:|---:|"])
    pairs = {(r["reference"],r["sample"]):r["total_saving_pct"] for r in rows if r["scope"]=="test"}
    for r in active:
        name = r["reference"]
        intro.append(f'| {name} | {pairs[name,"natural"]:+.2f} | {pairs[name,"burst"]:+.2f} |')
    intro.extend(["",
        "The [full comparison](shared_time40.csv) splits natural and burst releases into 159 and 132 "
        "scenarios. The [dispatch measurements](../latency/shared.md) cover individual ticks with "
        "assigned orders. The [primary comparison](README.md) uses a separate timing run. Differences "
        "between runs may reflect load and compiler layout. Report within-run comparisons for each "
        "configuration. The measured sample contains 24 windows before exclusions and does not "
        "establish deadlines on other hardware.", "",
        "Verify from the project root with `python -B v40/analysis/verify_shared40.py`. "
        "Add `--write` to regenerate the shared table and this page. The primary timing table "
        "must already agree with the primary timing replay.", ""])
    return "\n".join(intro)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    write = parser.parse_args().write
    primary,shared = calculate()
    verify_or_write("time40.csv",serialize(primary),False)
    verify_or_write("shared_time40.csv",serialize(shared),write)
    verify_or_write("shared.md",report(shared,primary),write)
    print("PASS 384 cases, 224,640 fields match both timing runs and the replay.")
    for r in shared:
        if r["scope"]=="test" and r["sample"]=="active":
            print(f'{r["reference"]} {r["mean_us"]:.3f} us vs {r["reference_us"]:.3f} us '
                  f'saving {r["total_saving_pct"]:+.3f}%, faster in {r["faster"]}/{r["runs"]}')


if __name__=="__main__":
    main()
