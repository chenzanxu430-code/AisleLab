# Auditing a third review under a fixed simulation budget

[The V36 engine](../bench/engine36.cpp) runs four policies on each of the same 94,656 scenarios. The analysis pairs outcomes by window ID, fleet size, layout and release pattern. The reference is Fixed35 on that exact scenario.

![Cached simulation savings and the effect of limiting individual delays](overview36.svg)

## What the replay showed

**Cache36** reused a continuation in 77,393 of 85,584 scored scenarios. It preserved the Fixed35 delivery times and energy totals in every scenario. Pooled simulation work fell from 42,474,021 to 32,361,992 branch steps, a 23.81% reduction.

**Carry36** spent part of those savings on 70,004 additional trials. Of those, 18,017 ran out of steps and 2,529 passed all checks. Across the entire replay it used 41,352,713 branch steps. It never exceeded the matched Fixed35 budget. In 2,485 of the accepted cases delivery times changed. The other 44 improved energy alone. Across layouts 6–8, 944 of 32,094 scenarios strictly improved on at least one protected metric while preserving the others.

The following values compare Carry36 with Fixed35, with equal weight for each date. Urgent mean latency was unchanged in all four settings. The average service gains were small.

| Fleet and release | Throughput | Wh/task | P95 (s) | P99 (s) | Max (s) | Steps saved |
|---|---:|---:|---:|---:|---:|---:|
| 32 natural | +0.00081% | −0.00038% | −0.0132 | −0.0084 | −0.0084 | 0.90% |
| 32 burst | +0.00092% | −0.00042% | −0.0153 | −0.0112 | −0.0108 | 1.07% |
| 128 natural | +0.00964% | −0.00312% | −0.0202 | −0.0330 | −0.0287 | 4.68% |
| 128 burst | +0.01530% | −0.00366% | −0.0251 | −0.0333 | −0.0469 | 4.57% |

**The cost of limiting delays.** Free36 and Carry36 spent exactly the same steps. Free36 accepted 10,505 third proposals. The ten-second limit ruled out 7,976 of them. Neither policy delayed an urgent order in this sample, so the separate urgent-order rule had no observed effect. Summing across order instances, the limit cut cumulative delay from 386,940 to 18,598 seconds. It also reduced net time gained across orders from 125,346 to 32,796 seconds.

**An example selected after evaluation.** Window 973674 had the largest individual loss under Free36, with 32 robots, layout 8 and natural arrivals. Its third proposal saved 0.000670 Wh per task. Five other metrics tied, including ordinary maximum latency. One order exited 132 seconds earlier, but two exited 126 and 2 seconds later. Carry36 rejected the proposal. Both variants used 732 branch steps against a budget of 736.

## Reproduce the analysis

Use Python 3.10 or later from the repository root. The analysis runs offline with the Python standard library. It does not require MATLAB or a C++ compiler.

```sh
python -B upgrade/analysis/test36.py
python -B upgrade/analysis/verify36.py
```

The first command exercises small synthetic examples, including the exact ten-second boundary, an urgent delay, a timed-out review, deliberate accounting errors and unequal numbers of windows per date. The second reads [the V36 replay](../bench/episodes36.csv.gz), the archived [V35 episodes](../../benchmark/episodes.csv.gz) and the task inputs. It checks the data and reproduces all five outputs. It compares existing files with the new results. Use `--write` to regenerate them.

| Output | Use |
|---|---|
| [metrics36.csv](metrics36.csv) | Absolute means per policy, with equal weight for each trading date |
| [paired36.csv](paired36.csv) | Signed differences in means, daily and scenario wins, six-metric outcomes and branch step savings |
| [review36.csv](review36.csv) | Raw budget totals, attempts, accepted reviews, delayed order counts and cumulative delays |
| [changes36.csv](changes36.csv) | Every active scenario where Free36 accepted a third proposal, its effect and the Carry36 decision |
| [overview36.svg](overview36.svg) | Chart of day-weighted savings with raw order counts for the additional review |

## The matched comparisons

- **Fixed35** checks at most two batches. It simulates the immediate assignment A and the default B through completion at each review.
- **Cache36** reuses the earlier winning continuation for B at the second review when the predicted physical state and B assignment match. Only A requires another simulation. Its final service outcomes, vehicle and facility energy and 192 delivery times must match Fixed35.
- **Free36** can use the saved steps to simulate one more A at a third eligible batch. The candidate must improve utility and preserve the six protected metrics. It has no per-order delay cap.
- **Carry36** has the same trial and budget as Free36. It also requires every urgent order to exit no later and each ordinary order to lose at most five two-second ticks. The comparison is with that scenario's Fixed35 continuation. Earlier decisions inherited from Fixed35 remain in place.

The six protected metrics are throughput, energy per task, mean urgent latency, and ordinary P95, P99 and maximum latency. A passing candidate can still delay individual orders. The limits constrain the extra change relative to Fixed35. They do not cap total time in the warehouse or guarantee improvement over another policy.

### Where the simulation work goes

An attempted review has two potential continuations. Each hit reuses one of them, so the number of physically simulated branches is `2 × reviews − hits`. A second-review hit saves the remainder of the cached B simulation. At the third review another hit supplies the comparison for A. Only the second review creates a credit. A timed-out attempt spends its allocated credit and keeps the default assignment.

For every scenario the audit checks `steps = Fixed35 steps − saved + spent`, `0 ≤ spent ≤ saved` and at most four simulated branches. The variable `branch_jobs` counts unassigned jobs at the start of each simulated branch, including a truncated attempt. `hits` counts reuse events, while `runs_with_hits` counts scenarios. The step budget measures simulated branch ticks. Wall-clock time also depends on copying, comparison and machine load.

### Sample and weighting

The input contains 2,958 windows of 192 simulated tasks drawn from transaction lines. The two fleet sizes, eight layouts and two release schedules give 94,656 paired scenarios. Natural arrivals use `pulse=0`. For `pulse=1`, releases at ticks 8–51 move to tick 52. A total of 567 windows are unchanged. Their 9,072 duplicate burst scenarios must reproduce every recorded field and are then excluded.

The remaining 85,584 scenarios represent 342,336 policy runs. For each fleet there are 23,664 natural scenarios on 484 dates and 19,128 changed bursts on 473 dates. Several scenarios can share an input order. Counts refer to simulated order instances. The study covers one retailer, and the service model uses synthetic priorities, travel and equipment states. See [V35 data provenance](../../benchmark/README.md#data-and-scope).

1. Compute each metric within the individual scenario. Throughput is 19,200 divided by the last delivery tick, in exits per 100 simulation ticks. Energy in Wh per task is `(vehicleJ / 0.9 + facilityJ) / (3600 × 192)`. It includes the return trip.
2. Convert ticks to seconds for latency columns. The engine uses nearest ranks among ordinary orders in each episode. Each reported P95, P99 or maximum is a mean of the corresponding scenario metric. Utility retains ticks and equals `rate − 26(wh − 8.4) − 1.3(rush − 66) − 0.48(p95 − 175)`.
3. Average the windows and layouts within each trading date, then weight each represented date equally. Use the `day` field of [the window index](../../data/windows35.csv) for this step. The task table uses a separate window counter.
4. Read `delta_` as model minus reference. Throughput increases and energy or latency decreases favor the model. A positive `steps_saved_pct` means fewer steps. It is the relative reduction in the day-weighted means. In the raw review table, `total_steps_saved_pct` compares the totals across runs with Fixed35. These percentages have different weights.

The `all` scope pools the eight layouts within each fleet and release pattern. The `fit_1_5` and `heldout_6_8` scopes distinguish layouts included in or excluded from **V35 parameter selection**. The held-out label describes layouts only. The `retained`, `extra` and `clean` subsets follow the V35 historical split. Clean windows are part of extra. Further rows isolate a single layout or outage condition. These views overlap.

### Interpreting ties, gains and order delays

- `no_regression` includes complete ties. `strict_pareto` requires no regression and at least one strict gain among the six metrics. These counts exclude compute cost. The columns `fewer_steps` and `more_steps` provide a separate budget comparison.
- Scenario comparisons use integer finish ticks, weighted energy numerators, total urgent ticks and exact ordinary ranks. Daily wins treat differences within 1e−9 as ties. `day_se_` is the sample standard deviation of paired daily differences divided by the square root of the number of dates. These are descriptive summaries, with no claim of independent orders or new-retailer validation.
- The raw review table counts third proposals accepted and scenarios where a delivery time actually changed separately. An improvement in energy can leave all exit times intact. `total_delay_s` sums positive delays, `total_advance_s` sums earlier deliveries and `worst_delay_s` is the largest individual increase. These refer to the matched Fixed35 run. The worst individual increase differs from the change in maximum ordinary latency.
- [The Python audit](audit36.py) checks the original Fixed35 columns, the grouping inputs, guard decisions, cost identities and consistency of recorded order counts. It also compares all 48 available Fixed35 group summaries. Full per-order exit arrays are held by the C++ engine during execution. Python uses the resulting counts and equality flags. To reconstruct the order comparisons from the task inputs, rerun `python -B upgrade/bench/run36.py --full`.

## What if one order cannot give up ten seconds?

The [order explorer](../Replay36.html) includes a slider for all 64 even-second thresholds from 0 to 126. Run `python -B upgrade/analysis/limits36.py` to regenerate the totals in memory and compare with [limits36.csv](limits36.csv). To rebuild the table, pass `--build` to that script and then to `upgrade/build_replay36.py`.

The third review is the final intervention in a deterministic continuation. The controller has already simulated the full candidate and knows its default. For each accepted Free36 plan in [changes36.csv](changes36.csv), the ceiling can only select its recorded outcome or that of Fixed35. An urgent delay always disqualifies the plan. Unaccepted trials cannot be recovered by loosening the ceiling. The first two reviews, proposals and simulation work are unchanged. This calculation would fail if another adaptive intervention or unmodeled event followed the decision.

| Limit (s) | Accepted | Earlier final exit | Later order instances | Total added wait (s) | Net time saved (s) |
|---:|---:|---:|---:|---:|---:|
| 0 | 487 | 83 | 0 | 0 | 7,764 |
| 4 | 1,132 | 149 | 817 | 2,412 | 16,008 |
| 10 | 2,529 | 336 | 3,271 | 18,598 | 32,796 |
| 20 | 5,067 | 714 | 8,608 | 79,554 | 61,064 |
| 126 | 10,505 | 1,711 | 22,675 | 386,940 | 125,346 |

These are unweighted counts and seconds over the scored replays. A larger limit can admit more plans, but net seconds need not improve. For example, raising the limit from 76 to 78 seconds reduces net time saved by 80 seconds. The study does not identify an optimal service commitment. Ten seconds remains the design setting used by the running controller.
