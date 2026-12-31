# A 128-robot test of early dispatch and adaptive review

Which changes help when, and which orders pay for them? The [V37 replay](../episodes37.csv.gz) pairs eight policies on the same scenarios. The response of a late review is tested separately from changes to earlier dispatch decisions.

![Paired day-weighted results outside development, followed by each layout](overview37.svg)

## Findings

Across **36,547 scenarios outside development**, Main37 improved day-weighted throughput, energy and urgent latency relative to both controls. Here are the absolute values against Carry36. Lower energy and latency are better.

| Release | Policy | Exits / 100 ticks | Wh / order | Urgent mean (s) | P95 (s) | P99 (s) | Branch steps |
|---|---|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 93.688 | 7.9017 | 136.636 | 323.522 | 348.794 | 406.84 |
| Natural | Main37 | 94.361 | 7.8911 | 135.807 | 321.586 | 347.215 | 385.94 |
| Burst | Carry36 | 87.986 | 7.8777 | 133.444 | 307.599 | 334.769 | 459.00 |
| Burst | Main37 | 88.755 | 7.8574 | 132.834 | 304.293 | 331.911 | 452.72 |

**How stable was the result?** All three improved together in 24 of 25 calendar months under each release pattern. Removing any one month left all three mean gains intact. The tighter, retrospective budget experiment also passed these two checks against each control. In the joint subset, covering both date IDs and layouts outside development, Main37 improved throughput by 0.833% and 0.935%, cut Wh per task by 0.162% and 0.317%, and shortened urgent time by 0.722 and 0.752 seconds relative to Carry36, for natural and burst releases respectively.

**Individual shifts varied.** Main37 improved all three priorities at once in 9,298 of the 36,547 scenarios against Carry36. At least one of the six measures worsened in 29,424. The two categories overlap when an ordinary tail measure regresses despite a gain on the first three. Actual branch steps exceeded Carry36 in 14,716 scenarios and Fixed35 in 12,104. Tight37 never exceeded either control. It retained throughput gains of 0.692% and 0.850% against Carry36.

**The urgency change mattered earlier in the shift.** Against NoRush37, Main37 cut urgent mean by 1.179 and 0.963 seconds at an energy cost of 0.081% and 0.099%. Against NoEnergy37, it used 0.285% and 0.402% less energy at a cost of 0.176 and 0.265 seconds of urgent latency.

**The adaptive rule mostly changed which plans were accepted.** With identical proposals to FixedCap37, Main37 accepted 173 plans the fixed rule declined. Of those, 172 advanced the final exit. The fixed rule alone accepted 919 plans, with only 17 earlier final exits. Across the evaluation region the adaptive rule cut total extra wait introduced at the third review by 2,464 seconds and increased net time saved by 858 seconds. Relative to FixedCap37, its separate contribution to throughput was about +0.010% under each release pattern. The changes in Wh per order and urgent mean were below 0.001% and 0.001 s respectively.

## Separate the interventions

| Comparison | Question |
|---|---|
| Main37 vs Fixed35 and Carry36 | How does the complete dispatcher compare with each prior policy? |
| AdaptOnly37 vs Carry36 | What happens if only the rule for accepting the third proposal changes? |
| FixedCap37 vs Carry36 | What do earlier dispatch changes do under the same ten-second rule? |
| Main37 vs FixedCap37 | How much does the new acceptance rule add to those earlier changes? |
| Main37 vs NoRush37 | What changes when the new urgency component is removed? |
| Main37 vs NoEnergy37 | What changes when the new energy component is removed? |
| Tight37 vs both controls | What survives if the new policy is capped retrospectively at the smaller actual step count of the two controls in each scenario? |

Fixed35 checks at most two dispatch decisions. Carry36 can spend cached branch steps on a third. In the two comparisons isolating the acceptance rule, the audit requires identical candidates and search work. NoRush37 removes urgent robot reselection and the overlap penalty on ordinary arrivals near an urgent one. NoEnergy37 removes the extra initial preference for shorter ordinary routes, the reduction in early queue penalties and the late-return cost. Both retain the mid-shift bid change and the check for a crowded packing station. Effects can interact. Adding up isolated gains does not recover the full policy change.

### What the limit protects

An eligible third trial must finish inside the budget. Its candidate must improve utility by more than 1e−8 and preserve all six protected measures relative to its own default continuation. The reference is the same policy with the extra change declined. The fixed rule forbids any urgent delay and permits ordinary delays up to five ticks. The adaptive policy also forbids any urgent delay and requires total delay no greater than total advance. Its ordinary limit in two-second ticks is

~~~text
limit = min(12, max(0, 2 × (default last exit − candidate last exit))
                + floor(total advance / 8))
~~~

An earlier final exit or more time gained across orders can justify a larger limit, up to 24 seconds. The limit applies only to the completed third proposal. A change made earlier in the shift can still leave an ordinary order over 24 seconds later or an urgent order later than under a different policy. The [order comparison](orders37.csv) records these costs against both controls.

[Gate counts](gates37.csv) assign each completed trial to its first failing check in this order. First come the six measures and utility, then urgent protection, then the ordinary cap and finally the net time check. The [threshold distribution](limits37.csv) uses only completed third trials. A timeout incurs work and grants no decision. Limits in these tables are converted from ticks to seconds.

[Matched gate decisions](gate_pairs37.csv) break the two gate comparisons into both accepting, neither accepting and each accepting alone. The last two columns measure the difference in cumulative delay introduced by the third intervention alone and the difference in total net advance, in seconds. A fixed-only decision can fail both the stricter adaptive limit and the net time check, so those two annotations can overlap. The script independently cross-checks net time against the complete episode ledgers.

### What a fair budget means here

All policies share a ceiling of four simulated branches and 800 simulated branch steps per episode. Realized work can differ. The [paired comparisons](paired37.csv) count strictly lower and higher actual steps against each reference. Tight37 uses the smaller observed budget from both references. This stress test requires prior knowledge of their realized costs. It is excluded from online deployment claims. Neither a fixed step ceiling nor an observed reduction in simulated steps implies a wall-clock speedup.

## Scenario coverage and date weights

- The underlying inputs are adapted transaction lines from one retailer. They map to 2,958 windows of 192 tasks, with eight layouts and two release patterns. The resulting 47,328 scenarios yield 378,624 policy records. When moving releases from ticks 8–51 to tick 52 has no effect, every recorded field must agree with the natural case. These 567 windows contribute 4,536 duplicate burst scenarios. Excluding them leaves 42,792 scenarios, or 342,336 policy records.
- Natural releases cover 23,664 scenarios on 484 trading dates. Changed bursts cover 19,128 scenarios on 473 dates. The absolute table averages each metric over windows and layouts in the same date, then weights dates equally within each scope and release pattern. Counts and total seconds in the order and gate tables are pooled. Some transaction lines are repeated across configurations.
- The V37 development region is the intersection of date IDs 1–120 and layouts 1–5. The rest of the grid forms the evaluation region. Entire regions are kept separate, including development cases that were never used to adjust a parameter. The date IDs span two workbook sections and are not chronological. V35 and V36 previously used these historical windows for evaluation. Transfer here means a new combination for V37 development, within one simulator and one retailer.
- The [scenario index](../../data/windows35.csv) supplies the trading date, release-change count and outage indicator. The task file's day counter refers to the window number. [Source history](../../data/source35.json) maps date IDs to calendar dates. Travel, faults, service and priority tags are simulated. See [attribution and limits](../../NOTICES.md).

| Scope | Definition | Natural | Burst |
|---|---|---:|---:|
| all | All scored scenarios | 23,664 | 19,128 |
| dev | Date ID ≤120 and layout ≤5 | 3,445 | 2,800 |
| test | Everything outside dev | 20,219 | 16,328 |
| date_only | Date ID >120 and layout ≤5 | 11,345 | 9,155 |
| layout_only | Date ID ≤120 and layout ≥6 | 2,067 | 1,680 |
| joint | Date ID >120 and layout ≥6 | 6,807 | 5,493 |

The last three rows partition test. Additional overlapping views are test_dates (date_only plus joint), test_layouts (layout_only plus joint), outage, clear and layout_1 through layout_8. All-layout summaries can mask losses in a single layout.

## Read the tables

- [Metrics](metrics37.csv) list throughput as 19,200 divided by the last exit tick, in tasks per 100 simulated ticks. Wh per task equals (vehicle joules / 0.9 + facility joules) / (3,600 × 192), including fleet return. Urgent time is the mean of urgent release-to-exit latencies. Ordinary P95 and P99 use nearest ranks within each scenario. Reported percentiles average these scenario percentiles. Times are seconds. Utility uses ticks and equals throughput − 26 × (Wh/task − 8.4) − 1.3 × (urgent mean − 66) − 0.48 × (ordinary P95 − 175).
- [Paired results](paired37.csv) use model minus reference. Positive throughput and negative energy or latency deltas favor the model. Percentages divide differences in date-weighted means by the reference mean. Wins, losses and ties are counted per scenario using integer finish ticks, energy numerators, summed urgent ticks and ordinary ranks. Day wins and utility wins ignore differences within 1e−9.
- All three refers to throughput, energy and urgent mean. All three won requires strict improvement in each. All three held permits ties. A strict Pareto gain requires improvement in at least one of the six measures and no loss on any of them. The remaining three are ordinary P95, P99 and maximum. Step counts are assessed separately.
- [Robustness](robust37.csv) groups the paired daily differences by calendar month. Each monthly result weights its dates equally. Omitting each month in turn leaves a range of day-weighted deltas. These checks show whether one month determines the sign. They do not imply independent trials, statistical significance or field performance.

### Why some orders can still lose

[Case index](cases37.csv) contains examples from outside the development region, selected after the full run. Within each release pattern, the first matching key by seed and layout illustrates each direction of disagreement between the gates, an improvement on all three priorities within both actual budgets, and a P95 improvement paired with a P99 loss. The index also includes the largest individual delay and largest increase in urgent mean relative to Carry36, with ties broken by key. Absent cases are omitted. Candidate fields are in seconds and meaningful only when the third trial completes. The examples belong to the evaluation data. Use the paired tables to judge how often each effect occurs.

In burst window 972230, layout 8, both V37 rules spent 584 branch steps. Moving the last exit from 448 to 446 seconds and advancing individual orders by 88 seconds in total produced a limit of 14 seconds. The largest loss was exactly 14 seconds, and total delay was 22 seconds. The fixed ten-second check rejected that change. Main37 still had a higher P95 than Carry36 in the same scenario, 322 seconds versus 318.

The largest additional delay against Carry36 was 366 seconds for one order in burst window 974517, layout 5. Main37 declined its third proposal there. The earlier dispatch choices already differed. Across all scored scenarios, natural arrivals in layouts 1 and 2 increased day-weighted P99 by 0.862 and 0.269 seconds respectively against Carry36.

## Reproduce offline

Run with Python 3.10 or later and its standard library, from the extracted repository root.

~~~sh
python -B v37/analysis/test37.py
python -B v37/analysis/verify37.py
~~~

The [six tests](test37.py) cover synthetic gate boundaries, cumulative loss, unfinished trials, altered budgets, invalid order counts, date weighting and a percentile reversal. The [audit](audit37.py) checks the input hashes, complete paired grid, exact frozen controls, budgets, per-order summary identities and gate decisions. It also checks the old third proposal against Free36 before applying the new rule. The [analysis](verify37.py) reproduces the tables and [figure](figure37.py), including 48 prior group checks. The default command compares outputs without modifying them. Pass `--write` to regenerate the tables and SVG.

The audit checks the aggregate order differences and candidate summaries recorded during simulation. It cannot recover every shipment or independently rescore a rejected branch from those summaries. Re-running the simulator is necessary to reconstruct the underlying decisions.
