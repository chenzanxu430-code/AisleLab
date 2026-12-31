"""Generate an English summary from the unrounded V40 results."""
from audit40 import NAMES, G, H, V, C, A, B, D, E, F
from verify_orders40 import examples,read_exits,originals

LABELS = ("Natural","Burst")
CONTROLS = (G,H,V,C)
DIRECT = (H,V,C)
OTHERS = (A,B,D,E)
POLICIES = (*CONTROLS,*OTHERS,F)


def report(data):
    def keyed(name,columns):
        return {tuple(r[c] for c in columns.split()):r for r in data[name]}
    means = keyed("metrics","scope pulse model")
    paired = keyed("paired","scope pulse reference")
    orders = keyed("orders","scope pulse model reference")
    timings = keyed("time","scope sample reference")
    stability = keyed("stability","scope pulse reference measure")
    lines = []

    def add(text):
        lines.extend([text,""])

    def table(head,rows):
        lines.append("| "+" | ".join(head)+" |")
        lines.append("|---|"+"---:|"*(len(head)-1))
        for row in rows:
            lines.append("| "+" | ".join(map(str,row))+" |")
        lines.append("")

    def paired_total(ref,field):
        return sum(paired["test",p,NAMES[ref]][field] for p in (0,1))

    def count(i,j,field):
        return sum(orders["test",p,NAMES[i],NAMES[j]][field] for p in (0,1))

    def severe(i,ref=G):
        return count(i,ref,"orders_gt_240s")

    def shifts(j,p,scope="test"):
        v = paired[scope,p,NAMES[j]]
        return [LABELS[p],NAMES[j],f'{v["throughput_gain_pct"]:+.3f}',f'{v["energy_saving_pct"]:+.3f}',
                f'{v["urgent_saved_s"]:+.3f}',*[f'{-v["delta_"+m+"_s"]:+.3f}'
                for m in ("p95","p99","maximum","pre99")]]

    cases = paired_total(V,"runs")
    add("# What changes when 128 robots use Main40?")
    add(f'This study compares nine controllers over **{cases:,} evaluation scenarios**. Main40 improved '
        f'throughput, energy per order and mean urgent latency together in {paired_total(V,"win_three"):,} '
        f'scenarios relative to Main39. It improved at least one of six outcomes without hurting any '
        f'in {paired_total(V,"pareto_six"):,} cases. These groups overlap.')
    add(f'Using Carry36 exit times as a common reference, delays above four minutes affected '
        f'{severe(H):,} order instances for Main38, {severe(V):,} for Main39, {severe(C):,} for Fixed39 '
        f'and {severe(F):,} for Main40. These counts preserve the original order IDs. A separate direct '
        f'comparison finds {severe(F,V):,} Main40 orders more than four minutes later than Main39.')
    add("For runtime, the chart shows the original Main39 implementation. With [the same optimizations for all controls](shared.md), Main40 takes longer per episode than Main38, Main39 and Fixed39. The speed comparison depends on which code the controls use.")
    add("![Mean performance, individual exit delays and runtime](overview40.svg)")

    add("## End-to-end performance")
    add("Each scenario contributes a completion rate in orders per 100 ticks, energy per order in Wh "
        "and seconds of latency. We average over the scenarios of one date first and then give all dates "
        "equal weight. Urgent time is the mean from release to conveyor exit. Ordinary P95, P99 and maximum "
        "also run from release to exit. They are within-scenario statistics, averaged over dates.")
    table(["Release","Policy","Rate","Wh / order","Urgent (s)","P95 (s)","P99 (s)","Max (s)"],
          [[LABELS[p],NAMES[i],*[f'{r[k]:.4f}' for k in ("rate","wh","rush_s","p95_s","p99_s","maximum_s")]]
           for p in (0,1) for i in (*CONTROLS,F) for r in [means["test",p,NAMES[i]]]])
    add("In performance comparisons, **positive gains favor Main40**. Rate gain and energy saving "
        "use ratios of date-weighted averages. The five latency columns show seconds saved. Dispatch P99 "
        "stops at robot assignment. The first four latency columns include service through exit.")
    head = ["Release","Against","Rate gain (%)","Wh saved (%)","Urgent","P95","P99","Max","Dispatch P99"]
    table(head,[shifts(j,p) for j in CONTROLS for p in (0,1)])

    add("Main40 had higher average throughput, lower energy per order and shorter urgent times than all "
        "four controls in both release patterns. Against Main39, natural releases tell a more mixed story "
        "for ordinary orders. Their average P95 and P99 fell, while the mean of the scenario maxima rose by "
        "0.90 seconds. Assignment P99 also rose under both patterns.")
    add("### Do all six outcomes agree in individual scenarios?")
    add("Dominance requires at least one strict improvement with no regression across rate, energy, "
        "urgent mean, ordinary P95, P99 and maximum. Mixed cases have both a gain and a loss. "
        "Percentages use all scenarios in each row, including ties. No timing enters these six-way tests.")
    table(["Release","Against","Cases","Main40 dominates (%)","Control dominates (%)","Mixed (%)","Ties (%)"],
          [[LABELS[p],NAMES[j],f'{r["runs"]:,}',*[f'{r[k+"_pct"]:.2f}' for k in
             ("pareto_six","dominated_six","mixed_six","tie_six")]]
           for j in CONTROLS for p in (0,1) for r in [paired["test",p,NAMES[j]]]])

    add("## Waiting for a robot")
    add("These ordinary-order times cover release to assignment. The first three times are date-weighted "
        "averages. Peak is the longest wait in the entire row. Counts pool order instances and use strict "
        "thresholds. P99 waits and P99 exit times may refer to different orders.")
    table(["Release","Policy","P95 (s)","P99 (s)","Mean max (s)","Peak (s)",">120 s",">180 s"],
          [[LABELS[p],NAMES[i],*[f'{r[k]:.3f}' for k in ("pre95_s","pre99_s","premax_s")],
            r["peak_pre_s"],f'{r["total_pre120"]:,}',f'{r["total_pre180"]:,}']
           for p in (0,1) for i in (*CONTROLS,F) for r in [means["test",p,NAMES[i]]]])

    add("## Individual exit delays")
    add("An exit delay compares the same order under two policies. The >240 s column counts increases "
        "strictly above 120 two-second ticks. Rows share order instances and must not be added across "
        "controls. See the [full counts and peak order IDs](orders40.csv).")
    table(["Release","Policy","Reference","Later","Urgent later",">24 s",">120 s",">240 s","Worst (s)"],
          [[LABELS[p],NAMES[i],NAMES[j],*[f'{r[k]:,}' for k in
           ("late","late_urgent","orders_gt_24s","orders_gt_120s","orders_gt_240s","worst_s")]]
           for i,j in ((H,G),(V,G),(C,G),(F,G),(F,H),(F,V),(F,C)) for p in (0,1)
           for r in [orders["test",p,NAMES[i],NAMES[j]]]])
    add("To compare a common event rate, both policies use Carry36 as the reference for every order. "
        "The next table measures fewer delays above 240 seconds per 100,000 order instances. Each paired "
        "month draw recomputes the pooled denominator. The [risk table](risk40.csv) includes shorter "
        "thresholds and the joint subset.")
    table(["Release","Against","Fewer / 100k","95% month interval","Omit one month"],
          [[LABELS[r["pulse"]],r["reference"],f'{r["saved_per_100k"]:+.3f}',
            f'[{r["low_025"]:+.3f}, {r["high_975"]:+.3f}]',f'[{r["omit_min"]:+.3f}, {r["omit_max"]:+.3f}]']
           for r in data["risk"] if r["scope"]=="test" and r["threshold_s"]==240])
    add("Four previously inspected orders illustrate why order-level comparisons matter. Times below "
        "are release-to-exit seconds on the same order. All four windows are excluded from evaluation.")
    table(["Window","Layout","Release","Order","Carry36","Main38","Main39","Fixed39","Main40"],
          [[s,l,LABELS[p],j,*values] for s,l,p,j,*values in examples(read_exits(originals()))])

    add("The four-minute threshold captures only the most severe delays. Against Carry36, delays over two "
        "minutes rose from 73,096 with Main39 to 100,859 with Main40. Subtracting the counts above four "
        "minutes, the number in the interval (120 s, 240 s] rose from 72,638 to 100,742. The lower count at "
        "the extreme does not establish that the same orders improved or that all delayed orders benefited.")
    add("## Ablations")
    add("NoGroup40 removes priority for backlogged pickup slots and their first pending ordinary "
        "order. NoSlack40 restores the previous sensitivity to queue length and trip distance and the "
        "earlier pickup-distance weights. NoRoute40 restores the previous urgent-overlap and vehicle "
        "return weights. NoFast40 disables the optimized scans and the 16-column vectorized matching "
        "path while retaining the same decisions. "
        "The audit requires all 65 recorded fields of NoFast40 and Main40 to agree on every scenario. "
        "Each implementation is timed separately.")
    table(head,[shifts(j,p) for j in OTHERS for p in (0,1)])
    add("The next counts provide a common reference across ablations. The first two columns are assignment "
        "waits for ordinary orders. The final two columns cover exit delays against Carry36 for all orders. "
        "Each pair of columns separates the natural and burst patterns.")
    table(["Policy","Wait >180 s natural","Wait >180 s burst","Delay >240 s natural","Delay >240 s burst"],
          [[NAMES[i],*[f'{means["test",p,NAMES[i]]["total_pre180"]:,}' for p in (0,1)],
            *[orders["test",p,NAMES[i],NAMES[G]]["orders_gt_240s"] for p in (0,1)]]
            for i in (*OTHERS,F)])

    add("Removing pickup grouping worsens throughput, energy and ordinary P95 under both patterns. The "
        "slack rule trades some of those gains for protection against extreme delays. Restoring the earlier "
        "rule in NoSlack40 raises the count above 240 seconds from 117 to 247 while improving throughput by "
        "roughly half a percent. The route adjustment saves about 0.22 to 0.25 seconds on urgent orders at "
        "a small energy cost. Each comparison changes one component at a time and leaves interactions with "
        "the other components in place.")
    add("## Layout and month checks")
    add("Each row counts improvements across the eight simulated layouts. The three-way test requires "
        "higher throughput and lower energy and urgent latency. Six-way also requires lower ordinary P95, "
        "P99 and maximum. The evaluation layouts have different date coverage. The [paired file](paired40.csv) "
        "also reports individual layouts and simulated disruption groups.")
    wins = []
    for j in CONTROLS:
        for p in (0,1):
            samples = [paired[f"test_L{i}",p,NAMES[j]] for i in range(1,9)]
            deltas = [[r["throughput_gain_pct"],r["energy_saving_pct"],r["urgent_saved_s"],
                       -r["delta_p95_s"],-r["delta_p99_s"],-r["delta_maximum_s"]] for r in samples]
            wins.append([LABELS[p],NAMES[j],*[sum(v>1e-9 for v in col) for col in zip(*deltas)],
                         sum(min(d[:3])>1e-9 for d in deltas),sum(min(d)>1e-9 for d in deltas)])
    table(["Release","Against","Rate","Energy","Urgent","P95","P99","Max","Three-way","Six-way"],wins)
    add("The joint subset requires a date ID above 120 and a layout between 6 and 8, with inspected "
        "windows removed. The following table covers its 6,783 natural and 5,478 changed burst cases.")
    table(head,[shifts(j,p,"joint") for j in DIRECT for p in (0,1)])
    add("We resample calendar months 10,000 times. Each draw selects the observed number of months "
        "uniformly with replacement and retains every represented date within each selected month. "
        "All policies and performance metrics share the same draws within each subset and release pattern. "
        "The table shows 2.5th and 97.5th percentiles by linear interpolation, then three-way wins in each "
        "month and after omitting one month at a time.")
    intervals = []
    for scope in ("test","joint"):
        for j in (CONTROLS if scope=="test" else DIRECT):
            for p in (0,1):
                stats = [stability[scope,p,NAMES[j],key] for key in
                         ("throughput_gain_pct","energy_saving_pct","urgent_saved_s")]
                r = stats[0]
                intervals.append([scope,LABELS[p],NAMES[j],
                    *[f'[{x["low_025"]:+.3f}, {x["high_975"]:+.3f}]' for x in stats],
                    f'{r["months_win3"]}/{r["months"]}',f'{r["omit_win3"]}/{r["months"]}'])
    table(["Scope","Release","Against","Rate gain (%)","Wh saved (%)","Urgent saved (s)","Month","Omit one"],
          intervals)
    add("The [intervals](stability40.csv) describe sensitivity to the mix of historical months from one "
        "retailer. They treat months as exchangeable. The intervals overlap in data and have no multiple "
        "comparison adjustment. An interval crossing zero is consistent with either sign. These checks "
        "do not account for policy selection or establish field performance at a new warehouse.")

    add("Simultaneous average gains in rate, energy and urgent latency over Main39 hold in five of eight "
        "layouts for natural releases and all eight for bursts. Under the joint restriction, the natural-"
        "release intervals for rate and energy both cross zero. Only eight of those twenty months show "
        "improvements in all three metrics. This limits the evidence for transfer under natural demand.")
    add("## Computation on the same host")
    add("In this build, older controls retain their original implementations. The "
        "[shared-kernel comparison](shared.md) gives them the same optimized scans and matching "
        "path as Main40. Use that comparison to assess scheduling cost with equal access to the optimizations.")
    add("The [timing replay](../clock40.csv.gz) starts with the first window and takes every 127th. "
        "The same exclusions leave 291 matched scenarios from 384 raw cases. A warm-up precedes four "
        "interleaved single-thread runs per policy. Timing includes model construction, decision logic "
        "and plant steps. It excludes initial data loading and final reporting. Each scenario gets one "
        "vote using the four-run mean. Positive savings mean a lower total time for Main40.")
    add("The last two columns apply the dominance rule to the original six outcomes **and** measured "
        "episode time. Both policies use the same cases and machine. Only Carry36 uses simulated review "
        "branches. Equal zero branch counts for the other eight controllers do not imply equal elapsed time.")
    table(["Against","Main40 (µs)","Reference (µs)","Time saved (%)","Faster / cases","Main40 dominates (%)",
           "Control dominates (%)"],
          [[NAMES[j],f'{r["mean_us"]:.2f}',f'{r["reference_us"]:.2f}',f'{r["total_saving_pct"]:+.2f}',
            f'{r["faster"]}/{r["runs"]}',f'{r["pareto_seven_pct"]:.2f}',f'{r["dominated_seven_pct"]:.2f}']
           for j in (*CONTROLS,*OTHERS) for r in [timings["test","active",NAMES[j]]]])
    add("Because Main40 and NoFast40 have identical service and energy results, any strict seven-way "
        "difference between them reflects timing alone. Small changes can reflect system noise. The "
        "[episode timings](time40.csv) include both release patterns separately. The [dispatch study]"
        "(../latency/README.md) measures individual ticks, with repeated timings retained.")

    add("## Scope and reproduction")
    add("Use Python 3.10+ from the project root. Run `python -B v40/analysis/verify40.py` to reproduce "
        "the six numerical tables, this report and the SVG. Add `--write` to rebuild them. "
        "Run `python -B v40/analysis/test40.py` for synthetic boundary checks.")
    add("- The [raw replay](../episodes40.csv.xz) combines 2,958 adapted windows of 192 orders, eight "
        "layouts and two release patterns for 47,328 scenarios. Burst releases move ticks 8–51 to 52. "
        "After confirming identical results, we exclude 4,536 unchanged bursts. This leaves 42,792 cases.\n"
        "- Development comprises 6,355 scenarios. It includes date IDs 1–120 on layouts 1–5 and nine "
        "previously inspected windows on every layout (974517, 974189, 973785, 974507, 972725, 974125, "
        "974833, 972788 and 972128). The `test` partition retains 20,152 natural and 16,285 burst cases. "
        "Date IDs are not chronological, and earlier versions used these transactions.\n"
        "- The [absolute table](metrics40.csv) computes rate as 19,200 divided by the final exit tick. "
        "A tick is two seconds. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 "
        "and 192 to obtain Wh per order. Paired fields beginning with `delta_` use Main40 minus reference.\n"
        "- All four controls must reproduce the 41 shared fields from the [prior replay]"
        "(../../v39/episodes39.csv.xz). The audit also checks assignment wait bins, peak IDs and delay sums. "
        "Run `python -B v40/analysis/verify_orders40.py` to reconstruct 68,688 summaries from 248,832 "
        "[selected exit ticks](../case_orders40.csv). This covers 144 raw development scenarios. Those "
        "exit times cannot reconstruct individual assignment times.")
    return "\n".join(lines)
