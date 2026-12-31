"""English report. Read the verified numerical tables before rounding for display."""
from audit39 import NAMES, G, M, H, P, A, B, C, D, V

LABELS = ("Natural","Burst")


def report(tables):
    def index(name,fields):
        return {tuple(r[k] for k in fields.split()):r for r in tables[name]}
    means = index("metrics","scope pulse model")
    pair = index("paired","scope pulse reference")
    ledger = index("orders","scope pulse model reference")
    clock = index("time","scope sample reference")
    sensitivity = index("stability","scope pulse reference measure")
    lines = []
    def add(paragraph):
        lines.extend([paragraph,""])
    def table(head,rows):
        lines.append("| "+" | ".join(head)+" |")
        lines.append("|---|"+"---:|"*(len(head)-1))
        for row in rows:
            lines.append("| "+" | ".join(map(str,row))+" |")
        lines.append("")
    def pooled(src,k,field):
        return sum(src["test",p,NAMES[k]][field] for p in (0,1))
    def total(model,ref,field):
        return sum(ledger["test",p,NAMES[model],NAMES[ref]][field] for p in (0,1))
    def shift(p,j,scope="test"):
        r = pair[scope,p,NAMES[j]]
        return [LABELS[p],NAMES[j],f'{r["throughput_gain_pct"]:+.3f}',f'{r["energy_saving_pct"]:+.3f}',
                f'{r["urgent_saved_s"]:+.3f}',*[f'{-r["delta_"+m+"_s"]:+.3f}'
                for m in ("p95","p99","maximum","pre99")]]
    def both(j,key):
        return [pair["test",p,NAMES[j]][key] for p in (0,1)]

    add("# Main39 dispatch results for 128 robots")
    add("The [paired replay](../episodes39.csv.xz) compares nine policies on the same historical input. "
        "After removing unchanged bursts and development cases, 36,483 scenarios remain. "
        "Natural releases retain the simulated timetable. Bursts move releases from ticks 8–51 to tick 52.")
    add(f'Against Main38, Main39 achieved higher throughput, lower energy and lower mean urgent latency '
        f'together in {pooled(pair,H,"win_three"):,} scenarios. At least one of six service or energy '
        f'measures worsened in {pooled(pair,H,"any_loss"):,}. Those counts can overlap if ordinary tails '
        f'worsen. Against Fixed38 the corresponding counts were {pooled(pair,P,"win_three"):,} and '
        f'{pooled(pair,P,"any_loss"):,}.')
    add("![Paired monthly intervals, ordinary assignment delay and host cost](overview39.svg)")
    add("Main39 improved all six average outcomes against Main38 and Fixed38 in both release patterns. The three principal gains held together in 23 of 25 months in each comparison. Layout 5 was the exception among burst releases. Energy per order rose by 0.044% against Main38 and 0.043% against Fixed38.")
    add("## End-to-end performance")
    add("Each scenario contributes a completion rate in orders per 100 ticks, energy per order and service "
        "times in seconds. Average them within a trading date, then give dates equal weight. Urgent latency "
        "is the mean from release to conveyor exit. P95, P99 and maximum cover ordinary orders in each "
        "scenario, also from release to exit.")
    controls = (G,M,H,P)
    models = (*controls,V)
    table(["Release","Policy","Rate","Wh / order","Urgent (s)","P95 (s)","P99 (s)","Max (s)"],
          [[LABELS[p],NAMES[i],*[f'{r[k]:.4f}' for k in ("rate","wh","rush_s","p95_s","p99_s","maximum_s")]]
           for p in (0,1) for i in models for r in [means["test",p,NAMES[i]]]])
    add("The next comparisons show **improvements for Main39**. Positive values favor Main39. "
        "Percentage changes use ratios of date-weighted means. The last five columns show seconds saved. "
        "Dispatch P99 stops at assignment, before the robot begins serving that order.")
    header = ["Release","Against","Rate gain (%)","Wh saved (%)","Urgent","P95","P99","Max","Dispatch P99"]
    table(header,[shift(p,j) for j in controls for p in (0,1)])

    add("## How long did orders wait for assignment?")
    add("Assignment delay runs from release until dispatch to a robot. These are ordinary orders only. "
        "The first three columns of times are date-weighted averages. Peak is the single longest wait. "
        "The last two counts pool order instances, so dates with many scenarios have more weight. "
        "Thresholds are strict and nested.")
    table(["Release","Policy","P95 (s)","P99 (s)","Mean max (s)","Peak (s)",">120 s",">180 s"],
          [[LABELS[p],NAMES[i],*[f'{r[k]:.3f}' for k in ("pre95_s","pre99_s","premax_s")],
            r["peak_pre_s"],f'{r["total_pre120"]:,}',f'{r["total_pre180"]:,}']
           for p in (0,1) for i in models for r in [means["test",p,NAMES[i]]]])
    add(f'Across {pooled(means,V,"ordinary"):,} ordinary order instances, the number waiting more than '
        f'180 seconds was {pooled(means,H,"total_pre180"):,} under Main38, '
        f'{pooled(means,P,"total_pre180"):,} under Fixed38 and {pooled(means,V,"total_pre180"):,} under '
        f'Main39. Assignment and exit percentiles can refer to different orders. Subtracting them does '
        f'not recover travel time.')

    add("## Individual exit delays")
    add("An exit delay is the extra time for the same order relative to the indicated control. "
        "It can differ from the change in maximum latency. The [order table](orders39.csv) includes "
        "the first order ID tied at each largest delay and the number of affected scenarios.")
    table(["Release","Policy","Control","Later","Urgent later",">24 s",">120 s",">240 s","Worst (s)"],
          [[LABELS[p],NAMES[i],NAMES[j],*[f'{r[k]:,}' for k in
           ("late","late_urgent","orders_gt_24s","orders_gt_120s","orders_gt_240s","worst_s")]]
           for i,j in ((H,G),(P,G),(V,G),(V,M),(V,H),(V,P)) for p in (0,1)
           for r in [ledger["test",p,NAMES[i],NAMES[j]]]])
    add(f'Using Carry36 as a common reference, delays above four minutes affected '
        f'{total(H,G,"orders_gt_240s"):,} Main38, {total(P,G,"orders_gt_240s"):,} Fixed38 and '
        f'{total(V,G,"orders_gt_240s"):,} Main39 orders. In direct comparisons, Main39 still delayed '
        f'{total(V,H,"orders_gt_240s"):,} orders by more than four minutes versus Main38 and '
        f'{total(V,P,"orders_gt_240s"):,} versus Fixed38. Each comparison uses a different reference '
        f'clock. These counts cannot be added.')
    add("The common-reference comparison below counts fewer delays above 240 seconds per 100,000 "
        "instances. Each month draw recomputes the pooled rate. Positive values favor Main39. "
        "The [risk table](risk39.csv) includes shorter thresholds and the joint subset.")
    table(["Release","Against","Saved / 100k","95% month interval","Omit one month"],
          [[LABELS[r["pulse"]],r["reference"],f'{r["saved_per_100k"]:+.3f}',
            f'[{r["low_025"]:+.3f}, {r["high_975"]:+.3f}]',f'[{r["omit_min"]:+.3f}, {r["omit_max"]:+.3f}]']
           for r in tables["risk"] if r["scope"]=="test" and r["threshold_s"]==240])

    from verify_orders39 import examples,read_exits,originals
    add("These six ordinary orders generated extreme exit delays in earlier versions. Follow each order "
        "on the same window, layout and release pattern. All times run from release to exit in seconds. "
        "The five inspected windows are development cases and have no weight in the evaluation results.")
    table(["Window","Layout","Release","Order","Carry36","Main37","Main38","Fixed38","Main39"],
          [[seed,l,LABELS[p],j,*times] for seed,l,p,j,*times in examples(read_exits(originals()))])
    add("The observed four-minute count rose against the common reference, and all four monthly intervals above include zero. The replay does not establish a reduction in these rare delays. The longest assignment wait also stayed at 272 seconds for natural and 268 seconds for burst releases.")
    add("## What the ablations change")
    add("Main39 extends Fixed38. NoPool39 removes credits at initial selection and refill while retaining "
        "the distance adjustments for each dispatch stage. NoMatch39 removes the credit for serving an "
        "order immediately in the assignment matrix. Fixed39 fixes the new assignment threshold at 50 "
        "ticks (100 seconds). NoRoute39 restores V38 robot selection and station prices after matching. "
        "It keeps the new queue priorities. Effects can interact.")
    table(header,[shift(p,j) for j in (A,B,C,D) for p in (0,1)])

    add("A fixed trigger reduced the count of exits more than four minutes behind Carry36 to 247, compared with 463 for Main39. The adaptive trigger improved rate and end-to-end P99 in both release patterns, with higher assignment P99 than Fixed39. Removing the added match credit saved energy but cost throughput.")
    add("## Layout and calendar sensitivity")
    add("The next table counts wins across eight simulated layouts. Each layout contributes only its "
        "evaluation cases. This means layouts 1–5 and 6–8 have different date coverage. A three-way win "
        "requires higher throughput, lower energy and lower mean urgent latency. A six-way win also requires "
        "lower ordinary P95, P99 and maximum. The [paired file](paired39.csv) identifies individual losses.")
    wins = []
    for j in controls:
        for p in (0,1):
            samples = [pair[f"test_L{i}",p,NAMES[j]] for i in range(1,9)]
            deltas = [[r["throughput_gain_pct"],r["energy_saving_pct"],r["urgent_saved_s"],
                       -r["delta_p95_s"],-r["delta_p99_s"],-r["delta_maximum_s"]] for r in samples]
            wins.append([LABELS[p],NAMES[j],*[sum(v>1e-9 for v in col) for col in zip(*deltas)],
                         sum(min(d[:3])>1e-9 for d in deltas),sum(min(d)>1e-9 for d in deltas)])
    table(["Release","Against","Rate","Energy","Urgent","P95","P99","Max","Three-way","Six-way"],wins)
    add("The joint subset requires date IDs above 120 **and** layouts 6–8, with inspected windows "
        "removed. It retains 6,792 natural and 5,484 changed burst scenarios. The following comparisons "
        "cover these 12,276 scenarios only.")
    table(header,[shift(p,j,"joint") for j in (H,P) for p in (0,1)])
    add("We resampled whole calendar months 10,000 times, drawing the observed number of months uniformly "
        "with replacement. Each selected month contributes all its represented daily means. All policies "
        "and outcomes use the same draws within each release pattern and subset. The intervals are the "
        "2.5th and 97.5th percentiles by linear interpolation. The last columns count three-way wins within "
        "individual months and after dropping one month at a time.")
    intervals = []
    for scope in ("test","joint"):
        for j in (controls if scope=="test" else (H,P)):
            for p in (0,1):
                data = [sensitivity[scope,p,NAMES[j],key] for key in
                        ("throughput_gain_pct","energy_saving_pct","urgent_saved_s")]
                r = data[0]
                intervals.append([scope,LABELS[p],NAMES[j],
                    *[f'[{a["low_025"]:+.3f}, {a["high_975"]:+.3f}]' for a in data],
                    f'{r["months_win3"]}/{r["months"]}',f'{r["omit_win3"]}/{r["months"]}'])
    table(["Scope","Release","Against","Rate gain (%)","Wh saved (%)","Urgent saved (s)","Month","Omit one"],
          intervals)
    add("The [intervals](stability39.csv) measure sensitivity to the mix of months from one retailer. "
        "Months are treated as exchangeable. Dependence across months, parameter selection, and deployment "
        "at a new site are outside this calculation. Intervals are marginal and unadjusted for multiple "
        "comparisons. Overlap with zero is consistent with changes in either direction.")

    add("## Host cost")
    add("The [host sample](../clock39.csv.gz) takes every 127th window starting with the first. "
        "Of its 384 scenarios, 297 remain after the evaluation and duplicate filters. A warm-up precedes "
        "four interleaved single-thread runs per policy. Divide the summed nanoseconds by 4,000 for average "
        "microseconds per episode. The [timing table](time39.csv) uses equal scenario weights. Savings "
        "compare summed durations. The full episode includes simulated plant motion and controller setup.")
    table(["Against","Main39 (µs)","Control (µs)","Time saved (%)","Faster / cases"],
          [[NAMES[j],f'{r["mean_us"]:.2f}',f'{r["reference_us"]:.2f}',
            f'{r["total_saving_pct"]:+.2f}',f'{r["faster"]}/{r["runs"]}']
           for j in controls for r in [clock["test","active",NAMES[j]]]])
    add("Only Carry36 and Main37 spend branch simulation steps. Zero branch steps still leaves ranking, "
        "matching and station admission work. Host times depend on the machine, build and load. "
        "The [dispatch tick benchmark](../latency/README.md) measures individual cycles separately.")

    add("Measured episode times were similar to both V38 controls. Main39 was faster in 148 of 297 cases against Main38 and 151 against Fixed38. Its measured P99 dispatch cycle was slower than both, so there is no clear decision-speed advantage.")
    add("## Verification and limits")
    add("Run `python -B v39/analysis/verify39.py` from the repository root with Python 3.10+ and the "
        "standard library. It checks all six CSV files, this report and the figure. Add `--write` to "
        "rebuild them. Run `python -B v39/analysis/test39.py` for synthetic boundary tests.")
    add("- The raw 47,328 scenarios pair 2,958 windows of 192 tasks with eight layouts and two release "
        "patterns. Four previous controllers must match the [V38 archive](../../v38/episodes38.csv.gz) "
        "on all 36 previously recorded fields. The audit checks exact agreement before dropping 4,536 "
        "unchanged burst duplicates.\n"
        "- Of 42,792 remaining cases, 6,309 are development. These cover date IDs 1–120 with layouts 1–5 "
        "and all layouts of five previously inspected windows (974517, 974189, 973785, 974507, 972725). "
        "The `test` partition comprises 20,179 natural and 16,304 burst cases. Date IDs are not chronological "
        "and previous versions used these inputs. Layout changes do not constitute independent field trials.\n"
        "- [Absolute results](metrics39.csv) compute rate as 19,200 divided by the final exit tick. A tick "
        "is two seconds. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 and 192 for "
        "Wh per order. Fields beginning with `delta_` in the paired file use Main39 minus the control.\n"
        "- Assignment counts are cross-checked with nearest-rank percentiles. Exit delay bins are checked "
        "against total and maximum delay and the identified order. Run `python -B v39/analysis/verify_orders39.py` "
        "to recompute 38,160 summary values from the [five-window exit ledger](../case_orders39.csv). "
        "It contains 138,240 exit timestamps across all 80 raw scenarios, including unchanged bursts. "
        "Those timestamps cannot independently establish assignment times.")
    return "\n".join(lines)
