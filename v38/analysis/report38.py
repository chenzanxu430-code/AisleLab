"""Produce the compact English evidence report from unrounded audit tables."""
from audit38 import NAMES, G, M, A, D, R, P, F, H

RELEASE = ("Natural", "Burst")


def report(tables):
    absolute = {(r["scope"],r["pulse"],r["model"]):r for r in tables["metrics"]}
    def index(name):
        return {(r["scope"],r["pulse"],r["model"],r["reference"]):r for r in tables[name]}
    pairs, ledger = index("paired"), index("orders")
    clock = {(r["scope"],r["sample"],r["model"],r["reference"]):r for r in tables["time"]}
    intervals = {(r["scope"],r["pulse"],r["model"],r["reference"],r["measure"]):r
                 for r in tables["stability"]}
    lines = []
    def add(*items):
        lines.extend(items)
        lines.append("")
    def table(header,content):
        lines.append("| "+" | ".join(header)+" |")
        lines.append("|---|"+"---:|"*(len(header)-1))
        for row in content:
            lines.append("| "+" | ".join(map(str,row))+" |")
        lines.append("")

    def shifts(src,ref,model=H,scope="test"):
        return [src[scope,p,NAMES[model],NAMES[ref]] for p in (0,1)]

    def saved(x):
        return f"{x:+.3f}" if abs(x)>=.0005 else f"{x:+.6f}"

    def performance(i,j,p,scope="test"):
        v = pairs[scope,p,NAMES[i],NAMES[j]]
        return [RELEASE[p],NAMES[i],NAMES[j],f'{v["throughput_gain_pct"]:+.3f}',
                f'{v["energy_saving_pct"]:+.3f}',saved(v["urgent_saved_s"]),
                *[f'{-v["delta_"+m+"_s"]:+.3f}' for m in ("p95","p99","maximum")]]

    def total(rows,column):
        return sum(r[column] for r in rows)

    prior = shifts(ledger,G,M)
    current = shifts(ledger,G)
    direct = shifts(ledger,M)
    cases = total(direct,"runs")
    orders = total(direct,"orders")
    urgent = total(direct,"urgent")
    paired = shifts(pairs,M)
    v = clock["test","active",NAMES[H],NAMES[M]]
    add("# What changed for 128 robots?",
        "",
        f'The replay compares eight policies on **{cases:,} evaluation scenarios** outside the development '
        f'region. Main38 used no simulated review branches. Relative to Main37, it improved throughput, '
        f'energy per order and urgent mean together in {total(paired,"win_three"):,} scenarios. '
        f'At least one of six outcomes worsened in {total(paired,"any_loss"):,}. The two counts can overlap '
        f'when an ordinary tail measure worsens.',
        "",
        f'Calling an order late here means that it exited after the same order under the indicated control. '
        f'Against Carry36, the number of exit delays above four minutes was **{total(prior,"orders_gt_240s"):,} '
        f'for Main37 and {total(current,"orders_gt_240s"):,} for Main38**. In a direct comparison with '
        f'Main37, Main38 delayed {total(direct,"late"):,} of {orders:,} order instances, '
        f'including {total(direct,"late_urgent"):,} of {urgent:,} urgent instances. '
        f'An improving mean does not guarantee an earlier exit for each order.',
        "",
        f'The paired single-thread timing sample has {v["runs"]} evaluation scenarios. Main38 took '
        f'{v["mean_us"]:.1f} µs per simulated episode on average, compared with {v["reference_us"]:.1f} µs '
        f'for Main37. These timings include the plant and controller.')
    add("![Paired intervals, extreme delays and elapsed time](overview38.svg)")
    add("Main38 improved all six date-weighted means against Carry36 under both release patterns "
        "on all eight layouts. Against Main37, the main weakness was burst throughput. Its small "
        "positive average hides declines on layouts 1, 2, 3 and 5, and the paired monthly interval "
        "includes zero. Urgent mean, P95, P99 and ordinary maximum improved on every layout under "
        "both release patterns.")
    add("## Service and energy",
        "",
        "Each mean gives equal weight to each represented trading date. The rate counts exits per 100 "
        "two-second ticks. Latencies run from release to conveyor exit. Urgent time is the mean within a "
        "scenario. P95, P99 and maximum use ordinary orders within the same scenario.")
    table(["Release","Policy","Rate","Wh / order","Urgent (s)","P95 (s)","P99 (s)","Max (s)","Review steps"],
          [[RELEASE[p],NAMES[i],*[f'{v[k]:.4f}' for k in ("rate","wh","rush_s","p95_s","p99_s","maximum_s")],
            f'{v["steps"]:.2f}'] for p in (0,1) for i in (G,M,F,H)
           for v in [absolute["test",p,NAMES[i]]]])
    add("The next tables report improvements. Positive values favor the policy on the left. Rate gain and "
        "Wh saved use ratios of day-weighted means. The four latency columns give seconds saved.")
    head = ["Release","Policy","Control","Rate gain (%)","Wh saved (%)","Urgent (s)","P95 (s)","P99 (s)","Max (s)"]
    table(head,[performance(H,j,p) for j in (G,M) for p in (0,1)])
    add("## Individual orders and extreme delays",
        "",
        "All thresholds are strict. An order delayed by exactly 240 seconds is excluded from the >240 s "
        "column. Counts pool scenario instances, so dates with more windows contribute more. The largest "
        "single-order delay differs from a change in the ordinary maximum latency. The two maximum "
        "latencies may belong to different orders.")
    table(["Release","Policy","Control","Later","Urgent later",">10 s",">24 s",">60 s",">120 s",">240 s","Worst (s)"],
          [[RELEASE[p],NAMES[i],NAMES[j],*[f'{r[k]:,}' for k in
           ("late","late_urgent","orders_gt_10s","orders_gt_24s","orders_gt_60s",
            "orders_gt_120s","orders_gt_240s","worst_s")]]
           for i,j in ((M,G),(H,G),(H,M)) for p,r in enumerate(shifts(ledger,j,i))])
    add(f'The extreme improvement came with more short delays. Against Carry36, the count above '
        f'24 seconds rose from {total(prior,"orders_gt_24s"):,} to {total(current,"orders_gt_24s"):,}. '
        f'The number of later urgent exits also rose from {total(prior,"late_urgent"):,} '
        f'to {total(current,"late_urgent"):,}. Against Main37 directly, '
        f'{total(direct,"orders_gt_240s"):,} orders waited more than four additional minutes.')
    add("A common reference permits a direct risk comparison. Both dispatchers use the same Carry36 exit "
        "time for each order. An improvement equals the Main37 count minus the Main38 count per 100,000 "
        "order instances. Shift counts classify which dispatcher had fewer delays above 240 seconds in that "
        "scenario. They cannot establish whether the two policies delayed the same individual orders.")
    table(["Scope","Release","Main37","Main38","Fewer in shift","More in shift","Saved / 100k",
           "95% interval","Omit one month"],
          [[r["scope"],RELEASE[r["pulse"]],r["Main37_orders"],r["Main38_orders"],
            r["fewer_in_shift"],r["more_in_shift"],f'{r["saved_per_100k"]:+.3f}',
            f'[{r["low_025"]:+.3f}, {r["high_975"]:+.3f}]',f'[{r["omit_min"]:+.3f}, {r["omit_max"]:+.3f}]']
           for r in tables["risk"] if r["threshold_s"]==240])
    add("The [risk table](risk38.csv) uses the paired month draws described below. Every draw recomputes "
        "the pooled denominator from its selected months. An interval spanning zero is consistent with "
        "either direction of change. Rare counts are sensitive to the sampled months.")
    add("These are the most delayed orders for Main38 against each control in each release pattern. "
        "An inspected development window is listed separately. A tie selects the first scenario in archive "
        "order and the simulator's first matching order ID within it.")
    table(["Scope","Release","Control","Window","Layout","Order","Urgent","Extra seconds"],
          [[scope,RELEASE[p],NAMES[j],r["peak_seed"],r["peak_layout"],r["peak_line"],
            "yes" if r["peak_urgent"] else "no",r["worst_s"]]
           for scope in ("test","inspected") for j in (G,M)
           for p,r in enumerate(shifts(ledger,j,scope=scope))])
    from verify_orders38 import read_exits, originals, examples
    selected = examples(read_exits(originals()))
    add("The [selected order file](../case_orders38.csv) also lets us follow the **same** order across "
        "policies. In development window 974517, Main37's largest delay relative to Carry36 came from "
        "a different order than Main38's. These two examples were already inspected during design and "
        "are excluded from all evaluation averages.")
    table(["Release","Peak under","Layout","Order","Carry36 (s)","Main37 (s)","Main38 (s)"],
          [[RELEASE[p],policy,layout,line,g,m,h] for seed,p,policy,_,layout,line,_,g,m,h in selected
           if seed==974517])
    add("## Which change mattered?",
        "",
        "NoReview38 disables Main37's simulated review. Comparing Main38 with NoReview38 holds this cost "
        "choice fixed. NoGuard38 drops age-based bid increases and the new station admission rule while retaining "
        "robot and station routing changes. NoRoute38 retains the older pricing and robot selection with "
        "the new age and station protections. Fixed38 uses fixed dispatch deadlines and station triggers. "
        "FullReview38 adds up to three previous-generation reviews to Main38. Effects can interact.")
    table(head,[performance(i,j,p) for i,j in ((A,M),(H,A),(H,D),(H,R),(H,P),(H,F)) for p in (0,1)])
    fixed = shifts(ledger,G,P)
    guard = shifts(ledger,G,D)
    add(f'Age-based dispatch and station admission together reduced delays over 240 seconds from '
        f'{total(guard,"orders_gt_240s"):,} for NoGuard38 to {total(current,"orders_gt_240s"):,} '
        f'for Main38, using Carry36 as the common reference. The adaptive thresholds alone show '
        f'no clear advantage. Fixed38 had {total(fixed,"orders_gt_240s"):,} such delays and slightly '
        f'better mean throughput, energy and urgent latency under both patterns. The routing change '
        f'increased throughput and saved energy at the expense of urgent latency.')
    # Distinct order histories can have identical aggregate scores.
    reviews = shifts(pairs,F)
    activity = [absolute["test",p,NAMES[F]] for p in (0,1)]
    add(f'FullReview38 used its review mechanism in {total(activity,"active_reviews"):,} of '
        f'{cases:,} scenarios, spending {total(activity,"total_steps"):,} simulated steps. Main38 and '
        f'FullReview38 tied on all six outcomes in {total(reviews,"tie_six"):,} scenarios. '
        f'Without review, Main38 improved at least one outcome and lost none in '
        f'{total(reviews,"pareto_six"):,}, while at least one outcome worsened in '
        f'{total(reviews,"any_loss"):,}. A tie on summaries can still conceal different order histories.')
    add("## Stability across layouts and months",
        "",
        "The joint subset requires both a date ID above 120 and a layout from 6 to 8, with the inspected "
        "window removed. Each individual layout uses that layout's evaluation rows. Layouts 1–5 therefore "
        "omit the early date IDs, unlike layouts 6–8. The layouts are simulated variants on one transaction "
        "source. These checks cannot establish transfer to a new retailer or physical warehouse.")
    table(head,[performance(H,j,p,"joint") for j in (G,M) for p in (0,1)])
    add("The next table counts layout-level improvements out of eight. The three-way criterion requires "
        "simultaneously higher rate, lower energy and lower urgent mean. Six-way also requires lower "
        "ordinary P95, P99 and maximum. The [paired table](paired38.csv) includes the signed changes for "
        "each layout and for cases with and without disruptions.")
    layout_rows = []
    for j in (G,M):
        for p in (0,1):
            def changes(k):
                r = pairs[f"test_L{k}",p,NAMES[H],NAMES[j]]
                return [r["throughput_gain_pct"],r["energy_saving_pct"],r["urgent_saved_s"],
                        -r["delta_p95_s"],-r["delta_p99_s"],-r["delta_maximum_s"]]
            effects = [changes(k) for k in range(1,9)]
            layout_rows.append([RELEASE[p],NAMES[j],*[sum(x>1e-9 for x in group) for group in zip(*effects)],
                                sum(min(e[:3])>1e-9 for e in effects),sum(min(e)>1e-9 for e in effects)])
    table(["Release","Control","Rate","Energy","Urgent","P95","P99","Max","Three-way","Six-way"],layout_rows)
    add("For each evaluation group and release pattern we resample whole calendar months 10,000 times. "
        "Each draw samples as many months as observed, uniformly with replacement. Every selected month "
        "retains all its represented daily means, so a month with more dates contributes more. Each draw "
        "uses the same months for both policies and every metric. Intervals use the 2.5th and 97.5th "
        "percentiles with linear interpolation. The last columns count three-way wins in individual months "
        "and after omitting one month at a time.")
    interval_rows = []
    for scope in ("test","joint"):
        for j in (G,M):
            for p in (0,1):
                rows = [intervals[scope,p,NAMES[H],NAMES[j],metric]
                        for metric in ("throughput_gain_pct","energy_saving_pct","urgent_saved_s")]
                x = rows[0]
                interval_rows.append([scope,RELEASE[p],NAMES[j],
                      *[f'[{r["low_025"]:+.3f}, {r["high_975"]:+.3f}]' for r in rows],
                      f'{x["months_win3"]}/{x["months"]}',f'{x["omit_win3"]}/{x["months"]}'])
    table(["Scope","Release","Control","Rate gain (%)","Wh saved (%)","Urgent saved (s)","Month","Omit one"],
          interval_rows)
    add("Calendar months are treated as exchangeable blocks. Serial dependence between months and policy "
        "selection on previously seen data are outside this calculation. The intervals describe sensitivity "
        "to the mix of historical months. They are marginal, overlap across comparisons and have no "
        "adjustment for multiple comparisons.")
    add("## Measured runtime",
        "",
        "The [timing replay](../clock38.csv.gz) starts at the first window and takes every 127th window, "
        "giving 24 windows and 384 scenario keys. Its outcomes and delay counters must match the main grid. "
        "After warm-up, each policy runs four times in interleaved order per scenario. We divide "
        "their combined elapsed nanoseconds by 4,000 to obtain average microseconds per episode. "
        "The table uses only evaluation cases after removing unchanged bursts. Each retained scenario "
        "has equal weight for timing. Total savings use the ratio of summed durations.")
    table(["Release","Policy","Control","Mean (µs)","Control (µs)","P95 (µs)","Time saved (%)","Faster / runs"],
          [[sample,NAMES[i],NAMES[j],f'{r["mean_us"]:.2f}',f'{r["reference_us"]:.2f}',f'{r["p95_us"]:.2f}',
            f'{r["total_saving_pct"]:+.2f}',f'{r["faster"]}/{r["runs"]}']
           for sample in ("active","natural","burst") for i,j in ((H,G),(H,M),(H,A),(H,F))
           for r in [clock["test",sample,NAMES[i],NAMES[j]]]])
    add("Active combines both release patterns. The runtime P95 is a percentile of per-scenario "
        "four-run averages. Timing depends on this host, build and background load. Top-level plant "
        "execution, assignment and controller construction still cost time even with zero simulated "
        "branches. The timer excludes input loading, map preparation, final scoring and reporting. It cannot establish a per-decision "
        "deadline or MATLAB, Simulink or hardware speed.")
    add("## Reproduction and scope",
        "",
        "Run `python -B v38/analysis/verify38.py` from the repository root with Python 3.10+ and its standard "
        "library. It compares every generated table, the figure and this file with the archived versions. Add "
        "`--write` to rebuild them. Use `--no-clock` to check the five performance tables alone. Run "
        "`python -B v38/analysis/test38.py` for small synthetic checks. "
        "The separate `python -B v38/analysis/verify_orders38.py` reconstructs release and urgency from "
        "the task file and checks 49,152 exit times across the two selected windows against 7,424 "
        "summary values. It checks the first order ID tied at every maximum.",
        "",
        "- The [grid](../episodes38.csv.gz) pairs 2,958 adapted transaction windows, eight layouts, "
        "128 robots and two release patterns. In the burst case, releases from ticks 8 to 51 move to tick 52. "
        "The audit checks 47,328 keys against the scenario index and the [prior controls](../../v37/episodes37.csv.gz). "
        "It requires unchanged cases to match before dropping 4,536 duplicate bursts.",
        "- Of the 42,792 retained scenarios, 6,261 are development. This includes date IDs 1–120 with "
        "layouts 1–5 plus all 16 scenarios from previously inspected window 974517. The remainder comprises "
        "20,211 natural releases and 16,320 changed bursts. The joint subset has 6,804 and 5,490 respectively. "
        "Earlier versions used these transaction windows and date IDs are not chronological. The label "
        "`test` identifies a layout and date-ID partition of existing replays. No new field data was collected.",
        "- [Absolute means](metrics38.csv) first average over all retained scenarios on the same date within "
        "a group and release pattern. Rates equal 19,200 divided by the last exit tick. Energy divides vehicle "
        "joules by 0.9, adds facility joules, then divides by 3,600 and 192. Waiting sums robot-seconds. "
        "Clearance includes travel after the last exit.",
        "- In [paired results](paired38.csv), `delta_` means policy minus reference. Wins require a strict "
        "improvement and ties use exact integer numerators within each scenario. A Pareto win improves "
        "at least one of the six service and energy outcomes without worsening any of them. Daily and monthly "
        "direction tests use a numerical tolerance of 1e−9.",
        "- [Order counts](orders38.csv) are totals. The audit checks the threshold bins against the maximum "
        "and total delay, checks the indicated peak order against its release and urgency and reconciles "
        "net time with both baselines. These summaries cannot recover every exit timestamp. For a trace, add "
        "`--orders PATH` to an [engine replay](../run38.py) and use a new output path.",
        "- [Monthly sensitivity](stability38.csv) includes the bootstrap seed, weakest calendar month and "
        "range after each single-month omission. [Host timings](time38.csv) include median paired changes "
        "and the raw sample before duplicate removal.")
    return "\n".join(lines)
