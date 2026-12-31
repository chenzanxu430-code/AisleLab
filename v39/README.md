# V39 · Getting a waiting order onto the shortlist

[Open the local replay](Replay39.html) · [See the paired benchmark](analysis/README.md) · [Inspect MATLAB traces](matlab/README.md) · [Measure dispatch time](latency/README.md)

## Intervention

An order can wait for three different decisions. It must enter a pool, obtain a current robot slot and get access to stations. The earlier station rule was too late to rescue #93 in natural window 974189. Its 320-second disadvantage relative to Carry36 began with 232 seconds of extra waiting before assignment. The [native audit](matlab/probe39.m) measures opportunities only when a dispatch cycle occurs with free robots. It can force one admitted job into each current row and reoptimize the remaining assignment. A zero difference identifies a tie. A positive difference measures the opportunity cost in integer bid units. Neither predicts the final exit time.

The new policy uses Fixed38 as the starting point. Inspection and packing retain the 11-tick escalation trigger. The new adaptive target applies **before dispatch** to ordinary orders. At a two-second tick, let n be the number of released, unassigned orders and s the shortest remaining trip from pickup through inspection to packing for the active stations.

~~~text
target = 50 - floor((4 min(n,80) + 5 s) / 10)
excess = max(0, elapsed ticks since release - target)
credit = 260 × excess
~~~

A nonpositive target is possible. It gives earlier priority to orders with a long path ahead. All values are computed from the current state. No actual future exit or baseline result is available to the dispatcher.

1. **Select.** Every other tick, seed the shortlist with distinct robot-order pairs. Include 15% of the credit in the initial and refill ranking. With more than 16 orders visible, favor each excess tick by another 4,800 score units in the refill. Pool size stays at most 16.
2. **Match.** Give current rows the additional full credit. The deferred rows keep their previous costs. Solve the same integer assignment, issue up to four current jobs and reconsider the rest next time. Extra credit influences the optimum without imposing a deadline.
3. **Choose a route.** Adjust pickup and downstream distances by dispatch stage. Account for occupied vehicles, urgent windows, return travel and packing workload when selecting the vehicle and stations. Service grants consider age, urgency and time in line. Packing also prices return distance. Capacity rules, job durations, outage inputs and nonpreemption stay common.

The [MATLAB explanation](matlab/README.md) lists the weights. [proposal39.m](matlab/proposal39.m), [grant39.m](matlab/grant39.m) and [config39.m](matlab/config39.m) implement them. [run39.py](run39.py) stages a checked copy of earlier sources for C++17 and applies the [same constants](protection39.hpp) before compiling [engine39.cpp](engine39.cpp). Earlier policy trees remain intact. The numerical prices from V35 remain frozen. This release tunes engineering parameters, without retraining the network.

## What the comparisons establish

Each simulation uses 128 robots and 192 orders. The four older policies and all five V39 variants see identical inputs and the same allowance of four simulated branches and 800 branch steps. Carry36 and Main37 use reviews. The other seven run directly. There is no enforced wall-clock deadline. Both [whole-shift](analysis/time39.csv) and [active-tick](latency/latency39.csv) measurements include plant work. The native model contains additional diagnostics, so the time measurements describe the C++ implementation only.

| Policy | Question |
|---|---|
| Carry36 | What would the common historical reference deliver? |
| Main37 | What changes relative to the urgent-route controller with simulated reviews? |
| Main38 and Fixed38 | How does the release compare with the two earlier station and dispatch rules? |
| NoPool39 | What if seeding and refill lose their lateness credits but stage prices remain? |
| NoMatch39 | What if immediate slots lose their additional credit? |
| Fixed39 | What if the new pre-dispatch trigger stays at 50 ticks? |
| NoRoute39 | What if V38 vehicle and station route prices return after matching? |
| Main39 | What happens when all changes operate together? |

Pilot sweeps on development cases and known regressions guided the engineering choices. The [archived replay](episodes39.csv.xz) includes development cases. Five previously inspected windows are excluded everywhere from the reported evaluation along with the earlier development partition. The two arrival patterns share underlying orders. Only bursts changing at least one arrival count. Earlier releases used this retailer and these layouts. This comparison tests a frozen revision on repeated inputs. It is not an untouched external trial.

**Shortlist contribution.** Relative to NoPool39, throughput increases by 0.738% for natural releases and 0.497% for bursts. Ordinary end-to-end P99 drops 3.75 and 2.76 seconds. Natural pre-dispatch P99 actually increases by 0.74 seconds. Compared with NoMatch39, the added immediate assignment credit costs 0.029% and 0.052% in energy. Removing components one at a time cannot isolate interactions or assign every improvement to the adaptive threshold.

**Adaptive versus fixed.** Relative to Fixed39, average throughput improves 0.596% and 0.451%, and end-to-end ordinary P99 falls 3.10 and 2.40 seconds. In contrast, assignment P99 rises 1.48 and 0.24 seconds, and burst energy increases 0.020%. Fixed39 has 247 extra delays above four minutes relative to Carry36, compared with 463 for Main39. For a workload that prioritizes this measure, the 100-second fixed trigger merits consideration. Neither provides a worst-case guarantee.

### Additional cutoff sweep

We took every fifth window in file order, starting with the first, and applied the same exclusion rules. [Ten treatments](analysis/cutoffs39.csv.gz) ran across 4,046 natural and 3,234 burst scenarios. Only the new trigger varies. Fixed values are 0, 20, 40, 60, 80, 100, 120, 160 and 200 seconds. The adaptive and 100-second runs must agree with both original columns. This post hoc sensitivity check reuses evaluation cases and does not select a replacement policy.

| Measure | Natural adaptive | Best fixed value (trigger) | Burst adaptive | Best fixed value (trigger) |
|---|---:|---:|---:|---:|
| Orders per 100 ticks | 95.4633 | 95.2049 (60 s) | 89.8209 | 89.4924 (0 s) |
| Wh/order | 7.87884 | 7.87582 (60 s) | 7.85379 | 7.85114 (0 s) |
| Urgent mean (s) | 134.361 | 134.401 (40 s) | 131.310 | 131.333 (20 s) |
| Ordinary P95 (s) | 317.570 | 318.627 (0 s) | 299.760 | 301.195 (40 s) |
| Ordinary P99 (s) | 339.866 | 341.293 (0 s) | 324.535 | 326.124 (0 s) |
| Ordinary assignment P99 (s) | 187.573 | 186.092 (80 s) | 164.095 | 163.604 (40 s) |

The best fixed column selects each measure separately. In both patterns every fixed setting loses on mean throughput and end-to-end ordinary P95 and P99. Some fixed settings still beat the adaptive approach on energy and time to assignment. The small urgent differences do not establish a dependable advantage. [All values](analysis/cutoffs39.csv) are date-weighted.

## Where the rule still fails

For #93 and #171, comparing Main39 with Main38 gives changes of −302 and +308 seconds. The two items are separate orders. Even when the [identity sensitivity analysis](analysis/swaps39.md) ranks exits within physically comparable groups, the increase in extreme delays against Carry36 remains. All main results keep original order IDs.

After freezing the evaluation, we selected the largest Main39 exit delay against each of the four prior policies under each arrival pattern. Eight comparisons identify five orders, all on layout 8. We replayed the four affected scenarios under all nine policies with the native MATLAB code in GNU Octave and checked the individual exits against a separate C++ replay. No parameters changed after selection. Times below are extra seconds relative to each reference. The last column includes travel, handling and any remaining queues after assignment.

| Window | Pattern | Order | Reference | Extra time to exit | Before dispatch | After dispatch |
|---|---|---:|---|---:|---:|---:|
| 974125 | Natural | 111 | Carry36, Main38, Fixed38 | 312 | 232 | 80 |
| 974125 | Natural | 136 | Main37 | 318 | 232 | 86 |
| 974833 | Burst | 132 | Carry36 | 280 | 196 | 84 |
| 972788 | Burst | 38 | Main37 | 278 | 184 | 94 |
| 972128 | Burst | 157 | Main38, Fixed38 | 290 | 176 | 114 |

Order #111 had 60 dispatch opportunities, made the shortlist 12 times and appeared in the short assignment three times. It first received a credit at 32 seconds but departed at 256 seconds. It then spent 106 seconds reaching pickup, against 20 in Main38. Both controllers started inspection and packing immediately on arrival. Fixed39 and NoPool39 each delivered this order at 126 seconds, against 438 with Main39. This failure implicates candidate competition and deferred assignment even after the priority increase.

The [trace table](analysis/extremes39.csv) uses two-second ticks. Minus one means the event did not occur. firstCredit marks the first eligible opportunity exceeding the V39 threshold, independent of which feature is removed. firstShortMatch records selection before the final assignment. The [native collector](matlab/extremes39.m) uses the [opportunity audit](matlab/probe39.m). These diagnostic runs are separate from the [five reopened Simulink models](host).

## Reproduce from the repository root

Use Python 3.10 or newer with the standard library, assertions enabled and support for gzip and xz. The checks read the supplied archives without running MATLAB.

~~~sh
python -B tests/check_entry.py
python -B v39/check39.py
python -B v39/build_replay39.py
python -B v39/analysis/test39.py
python -B v39/analysis/verify39.py
python -B v39/analysis/verify_orders39.py
python -B v39/analysis/cutoffs39.py
python -B v39/analysis/swaps39.py
python -B v39/analysis/check_extremes39.py
python -B v39/latency/check_cycles39.py
~~~

With g++ supporting C++17 and OpenMP, the first command below checks the five selected windows across all eight layouts and both releases. The second recompiles and checks all 425,952 policy episodes against the archive. The remaining commands require fresh output filenames. Use [separate instructions](latency/README.md) to time active dispatch cycles.

~~~sh
python -B v39/run39.py
python -B v39/run39.py --full --workers 8
python -B v39/run39.py --clock --output local-clock39.csv.gz
python -B v39/analysis/cutoffs39.py --run local-cuts39.csv.gz --workers 8
python -B v39/analysis/swaps39.py --replay
python -B v39/run39.py --seeds 974125 974833 972788 972128 --orders local-orders39.csv
~~~

For native checks and model rebuilds see the [MATLAB guide](matlab/README.md). To recreate the post-evaluation trace table, run the following in MATLAB.

~~~matlab
addpath('v39/matlab')
extremes39('local-extremes39.csv')
~~~

Then run the independent comparison against the four-window C++ ledger.

~~~sh
python -B v39/analysis/check_extremes39.py local-extremes39.csv local-orders39.csv
~~~
