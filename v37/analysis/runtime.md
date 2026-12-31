# Runtime and urgent orders at the first review

## How late in the shift is the first review?

Outside development, just **88 of 762,134 urgent order instances** (0.0115%) were still awaiting assignment when Carry36 first compared two plans. Another 125,467 had already been assigned but had yet to exit. The late intervention could still affect their queues. It had very few chances to change which robot picked up an urgent job. The [ablation results](README.md) measure the larger effect of earlier dispatch changes.

| Scope | Policy | No review | At least one | Urgent instances in reviewed shifts | Unassigned (shifts) | Unfinished (shifts) |
|---|---|---:|---:|---:|---:|---:|
| All | Carry36 | 4,112 | 38,680 | 888,617 | 89 (65) | 149,506 (29,404) |
| All | Main37 | 5,073 | 37,719 | 866,939 | 86 (58) | 150,213 (29,386) |
| Outside development | Carry36 | 3,422 | 33,125 | 762,134 | 88 (64) | 125,555 (24,888) |
| Outside development | Main37 | 4,304 | 32,243 | 742,112 | 86 (58) | 126,306 (24,906) |

The last two columns give order counts, then the number of shifts with at least one such order. Unfinished includes unassigned orders. A newly assigned order counts as unfinished until its conveyor exit. The two policies can reach their first eligible decision at different times and sometimes only one policy reaches it. There is no first-review snapshot in a shift with no review. Such shifts are excluded from the urgent-order denominators in this table.

The [controller](../engine37.cpp) records the snapshot before applying the first eligible dispatch. All orders have arrived, at most 16 remain unassigned and the clock has reached tick 112. Urgency is synthetic. Counts refer to simulated instances, including repeated inputs across layouts and release patterns.

## Did waiting fall?

| Scope | Release | Carry36 total | Main37 total | Carry36 mean | Main37 mean | Mean change |
|---|---|---:|---:|---:|---:|---:|
| All | Natural | 54,163,162 | 53,989,262 | 2,279.74 | 2,278.89 | -0.85 |
| All | Burst | 35,093,586 | 35,096,704 | 1,797.27 | 1,804.81 | +7.54 |
| Outside development | Natural | 46,616,582 | 46,358,184 | 2,309.19 | 2,300.22 | -8.97 |
| Outside development | Burst | 30,423,678 | 30,258,762 | 1,827.67 | 1,820.53 | -7.14 |

Each waiting robot contributes two robot-seconds per simulation tick. The [plant counter](../../benchmark/fast35.cpp) adds waiting for inspection or packing and time frozen by modeled disruptions, including blocked motion. It does not count time spent awaiting initial assignment. Totals pool all robot-seconds, so dates with more windows contribute more. Means average robot-seconds per shift within a date and give dates equal weight. Including development changes the sign of the burst result. A short final exit time can coincide with more waiting elsewhere.

## Simulated branch steps

| Scope | Shifts | Carry36 total | Main37 total | Tight37 total | Main37 above Carry36 | Main37 above Fixed35 |
|---|---:|---:|---:|---:|---:|---:|
| All | 42,792 | 17,900,536 | 17,221,254 | 15,858,976 | 17,216 | 14,143 |
| Outside development | 36,547 | 15,394,154 | 14,798,997 | 13,620,827 | 14,716 | 12,104 |

The last two columns count shifts. Main37 can spend more than the matched control in individual shifts while respecting the same four-branch, 800-step ceiling. Tight37 is a retrospective test with the smaller realized step budget of the two controls. The checker verifies that its charged steps equal the minimum of the Main37, Fixed35 and Carry36 counts on every shift. Inputs for this tighter budget would require both controls to run first.

## Whole-episode C++ timing

The full timing sample gives **+2.82%** for Main37 against Carry36 and **+1.26%** against Fixed35. On the subset outside development these changes are **+2.69%** and **+1.06%**. Negative differences save time. Fewer branch steps do not establish a reduction in elapsed time. Main37 also evaluates bids and station costs earlier in the episode.

| Scope | Policy | Mean µs | Median µs | Mean change µs | Time change | Faster shifts | Step change |
|---|---|---:|---:|---:|---:|---:|---:|
| All | Fixed35 | 2,385.01 | 2,288.28 | +36.35 | +1.55% | 161 / 352 | +5.62% |
| All | Carry36 | 2,348.65 | 2,299.96 | +0.00 | +0.00% | 0 / 352 | +0.00% |
| All | Main37 | 2,414.99 | 2,375.25 | +66.33 | +2.82% | 149 / 352 | -6.66% |
| All | Tight37 | 2,412.65 | 2,349.68 | +63.99 | +2.72% | 159 / 352 | -13.38% |
| Outside development | Fixed35 | 2,370.21 | 2,274.00 | +37.82 | +1.62% | 136 / 297 | +5.75% |
| Outside development | Carry36 | 2,332.39 | 2,268.43 | +0.00 | +0.00% | 0 / 297 | +0.00% |
| Outside development | Main37 | 2,395.22 | 2,334.45 | +62.83 | +2.69% | 128 / 297 | -7.65% |
| Outside development | Tight37 | 2,389.09 | 2,323.10 | +56.70 | +2.43% | 135 / 297 | -14.57% |

The reference for the comparison columns is Carry36, including its own zero difference. Each observation is the mean over four repetitions of one 192-order episode. Relative to Carry36, Main37 changed measured time by +1.69% under natural releases and +4.17% in changed bursts. Outside development the corresponding differences were +2.31% and +3.16%.

### What the clock covers

1. [run37.py](../run37.py) samples every 127th window starting at the first, sets one worker and requests four repetitions. The 24 windows represent 24 trading dates and cover all eight layouts and both release patterns. The 384 raw scenarios include 32 duplicate bursts, leaving 352 scored scenarios (192 natural, 160 burst). Outside development 297 remain (162 natural, 135 burst). These two samples overlap. The [timing CSV](time37.csv) reports all eight policies against both controls and includes each release pattern and the raw sample.
2. [engine37.cpp](../engine37.cpp) first runs each policy once to obtain the reference outcome for that scenario and the Tight37 allowance. This initial round is excluded from accumulated times. Each of four subsequent rounds rotates the policy order by scenario index, reversing it on even rounds and changing its starting offset for rounds three and four. That produces 12,288 timed executions on the raw grid. The simulator checks physical outcome and step count against the initial run.
3. The steady clock brackets policy construction and execution through fleet return, including dispatch, plant updates and reviews. Shared table setup, input files, cross-policy checks and result writing are outside the interval. The Tight37 figure excludes the cost of obtaining its allowance. This benchmark covers whole C++ shifts. It cannot establish a dispatch deadline or determine MATLAB and Simulink times.
4. Each nanosecond sum is divided by 4,000 to get one mean duration in microseconds. The median summarizes those scenario means. Percent changes compare sums over matched scenarios with equal scenario weight. The median of within-scenario changes can differ from the difference between policy medians. A single local sample and the aggregate duration of four runs cannot establish hardware-independent performance, individual execution tails or between-session uncertainty.

## Verify the evidence

From the repository root, run `python -B v37/analysis/time37.py` using Python 3.10+ and its standard library. Use `--write` to regenerate the CSV and this report from the existing logs.

The [checker](time37.py) compares all 260 common columns of each [timed replay](../clock37.csv.gz) with the [study archive](../episodes37.csv.gz), and all 13 fields of its [diagnostics](../clock37-diagnostics.csv.gz) with the [full diagnostic table](../episodes37-diagnostics.csv.gz). It checks the exact sample, full scenario keys, duplicate bursts, urgent counts against task inputs, review eligibility against logged reviews and the matched step allowances. The diagnostic counts are aggregate simulator outputs. The check does not reconstruct unlogged event histories.
