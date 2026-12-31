# Replaying the dispatch decision in MATLAB

Start in the AisleLab directory. This example reproduces an order which waits across 61 dispatch opportunities under Main38.

~~~matlab
addpath('v39/matlab','demo')
before = case39(128,974189,5,false,'Main38');
after = case39(128,974189,5,false,'Main39');
[z,fields,gaps] = probe39(before,93);
disp(fields)
disp(z(ismember(z(:,1),[14 124 130]),:))
disp(gaps(ismember(gaps(:,1),[14 124 130]),:))
a = trace35(after);
disp(a.jobs(93))
checks = test39;
~~~

Arguments select fleet size, order window, layout, burst flag and policy. The benchmark uses 128 robots and 192 orders per window. Windows run from 972001 to 974958 and layout IDs run from 1 to 8. A burst moves releases at ticks 8–51 to tick 52. Each tick is two seconds. Raw times count ticks. The inputs derive from retail transactions. The warehouse, vehicles, priority, faults, service and energy are simulated.

## Where order 93 waited

The [Main38 trail](traces/974189_Main38_P0_order93.csv) starts at release tick 3. Every other tick the controller can issue up to four assignments if robots are available. The candidate list contains at most 16 orders. A short assignment uses only the available positions. When all orders have arrived, a larger assignment can reserve positions for future vehicle availability. The controller issues only the current positions. A deferred position can change at the next dispatch.

| Policy | Opportunities | In pool | Selected by short assignment | Dispatched at tick | Pack wait (ticks) | Exit tick | Release to exit (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | 6 | 3 | 0 | 14 | 0 | 62 | 118 |
| Main38 | 61 | 24 | 2 | 130 | 39 | 222 | 438 |
| Fixed38 | 60 | 23 | 2 | 126 | 19 | 196 | 386 |
| Main39 | 7 | 4 | 1 | 16 | 0 | 71 | 136 |

Under Main38, order 93 is missing from the pool on all 22 opportunities from tick 16 to 58 inclusive. Even being present does not guarantee immediate service. At tick 14, forcing it into a current position gives an equally good optimum at cost 192034, yet the tie breaks in favor of other orders. At tick 124, the short assignment selects it. The full assignment costs 54382 and forcing immediate dispatch would cost 55518. Order 93 waits until tick 130. Relative to Carry36 its extra 320 seconds consist of 232 seconds waiting for dispatch, 10 seconds of additional travel and 78 seconds waiting to pack.

Main39 sends robot 12 at tick 16. Its [recorded order age](traces/974189_Main39_P0_order93.csv) is 13 ticks against an adaptive target of 15. The order already wins a seed position before receiving its own late credit. That distinction matters when attributing the 302-second improvement over Main38. The changed prices, earlier assignments and candidate set can all affect each later decision. All four V39 ablations also deliver this particular order at tick 71. Carry36 still finishes this order 18 seconds sooner than Main39.

## How the controller works

[proposal39.m](proposal39.m) starts from Fixed38. For ordinary orders, `span` is the shortest available pickup-to-QC-to-packer trip, `pending` is the visible unassigned count and `age` is time since release. The following values use integer ticks.

~~~matlab
target = 50 - floor((4*min(pending,80) + 5*span)/10);
excess = max(0,age-target);
credit = 260*excess;
~~~

* The first positions pair distinct robots and orders. Seeding and refill prices include 15% of the credit. When more than 16 orders are pending, the refill ranking additionally favors each excess tick by 4800 units. The pool capacity stays fixed.
* Current assignment rows receive the full credit as a further cost reduction. Deferred rows receive no such reduction. Matching uses the same integer assignment solver. Direct policies issue the full assignment without running simulated alternatives.
* Stage prices also change. With at least 64 visible jobs they subtract 200 times the nearest pickup and 255 times the downstream span from an ordinary bid. While more than 96 orders remain unassigned they separately subtract 150 times pickup distance. With 41–96 remaining they subtract 95 times the span, then add 250 times the span at 40 or fewer. These changes are relative to Fixed38.
* The route calculation revisits idle vehicle choices, protects urgent arrival windows, prices the return trip and penalizes ordinary arrivals that would face a large packing workload. The weights are in [config39.m](config39.m).
* [grant39.m](grant39.m) compares waiting robots at each available station. The score adds age, 20300 for urgent jobs, and 10000 plus ten times the queue wait once that wait reaches 11 ticks. At packing it also adds twice the distance home. A tie favors the smaller robot ID. The trigger changes priority without guaranteeing a maximum delay.

| Policy | Difference in the experiment |
|---|---|
| Carry36 | Original prices, service by robot ID, fixed guard on the third review |
| Main37 | Staged prices, service by robot ID, adaptive third review |
| Main38 | Adaptive dispatch and station thresholds |
| Fixed38 | Fixed dispatch and station thresholds |
| NoPool39 | Removes credit from seeding and refill, including the extra refill adjustment |
| NoMatch39 | Removes the extra credit on current assignment rows |
| Fixed39 | Keeps the new target at 50 ticks for every ordinary order |
| NoRoute39 | Reverts the new route and vehicle reassignment weights |
| Main39 | Combines all four changes |

The seven direct policies use zero simulated branches under the same ceiling of four branches and 800 steps. Ranking, matching, station selection and service control still consume CPU time. [probe39.m](probe39.m) is an offline diagnostic. It reruns the decision at every opportunity and checks the command against the original simulation. Its additional forced assignments never enter the online timing.

## Read the decision trails

The [trace folder](traces) contains five full histories and one focal order trail per history. Each trail covers every tick from release through actual dispatch. The dispatch opportunity flag distinguishes idle ticks from decisions. The deadline field is −1 outside dispatch opportunities and for Carry36. The pool fields only have meaning on opportunities.

* `seeded` identifies a position in the first group. `fillRank` is the rank among remaining candidates, starting at one. A seed has rank zero. `poolPosition` counts from one and is zero for an excluded job.
* `immediate` records the short assignment. `selected` and `robot` record the command actually applied. `bestPickup` is the nearest idle robot distance and `agentPickup` restricts that minimum to the seeded robots.
* [Cost comparisons](traces/974189_Main38_P0_gap93.csv) cover each in-pool opportunity of the direct policies. Each comparison fixes the job into each current position in turn, solves the remaining assignment and retains the lowest feasible cost. The gap is that cost minus the original optimum in model units. A zero gap can indicate a tie. Carry36 uses additional simulated reviews, so its trail omits this diagnostic.

To regenerate a native trace in a new folder, run the following command.

~~~matlab
[history,trail,gaps] = trace39(after,93,'myEvidence');
~~~

GNU Octave 11.3.0 produced the archived native histories and decision trails using the MATLAB functions. Both example windows were also replayed locally across all nine policies. Their 3456 individual exit times matched [the C++ order ledger](../case_orders39.csv).

## Run the Simulink loops

All five saved models ran in normal mode on MATLAB Online with Simulink R2026b Update 2. The reports recorded exact agreement after reopening for state, memory and control diagnostics across 1316 samples. The maximum reported action and KPI errors were both zero.

![Feedback paths in the saved Simulink model](../host/Feedback39.png)

With MATLAB and Simulink, run the following from a writable copy of AisleLab.

~~~matlab
reports = run_upgrade39;
~~~

The default run compares four policies on the natural release pattern, then repeats Main39 on the earlier packing-queue regression. Each model runs in memory, saves, closes, reloads and runs again in normal mode. New outputs are saved under `v39/matlab` with unused names. The original sample reports are kept separately under [host](../host). To run one case or inspect a saved model, use the following commands.

~~~matlab
addpath('native','upgrade/matlab','v37/matlab','v38/matlab','v39/matlab')
report = validate39(128,974189,5,false,'Main39');
open_system(fullfile('v39','host','Aisle39_Main39_L5_N128_S974189_P0.slx'))
~~~

[validate39.m](validate39.m) builds two explicit feedback paths with a fixed two-second step. The 1481-value plant state and controller memory pass through Unit Delay blocks. The 649-value action contains two capacity fields, 512 assignment fields, 128 grant flags and seven decision fields. Direct policies use 136 memory values including 128 queue clocks. Carry36 and Main37 retain the larger 4579-value forecast cache. The [shared plant](../../v38/matlab/plant38.m) rejects conflicting, idle or unavailable service grants. Service still requires eight QC ticks, eleven packing ticks and eight conveyor ticks.

| Window and layout | Policy | Samples | Last exit (s) | Wh/order | Urgent mean (s) | Ordinary P95 / P99 (s) | Rollout steps |
|---|---|---:|---:|---:|---:|---:|---:|
| 974189, L5 natural | Carry36 | 266 | 434 | 8.2251 | 147.33 | 400 / 424 | 566 |
| 974189, L5 natural | Main38 | 257 | 444 | 8.1753 | 144.22 | 394 / 416 | 0 |
| 974189, L5 natural | Fixed38 | 250 | 422 | 8.1598 | 144.22 | 386 / 412 | 0 |
| 974189, L5 natural | Main39 | 249 | 432 | 8.1702 | 145.78 | 382 / 416 | 0 |
| 974517, L5 burst | Main39 | 294 | 464 | 8.1696 | 142.82 | 320 / 360 | 0 |

Samples include the initial state and all travel until the last robot returns. In the first example Main39 reduces ordinary P95 relative to Fixed38 but finishes the full workload ten seconds later, with slightly higher energy and urgent mean. In the burst case, order 13 reaches packing station 4 at tick 38 and starts service at tick 41. Its tick-60 exit matches Main38. These examples were selected for diagnosis and should be interpreted separately from the paired benchmark.

## Verify the evidence

Run `python -B v39/check39.py` from AisleLab with Python 3.10 or newer. The read-only audit checks model structure, recorded reopening results and controller diagnostics. It reconstructs service grants, energy, pickup distances and pre-dispatch timing. It compares the 960 individual order exits and scenario summaries with the paired C++ archive. The checker also validates the timing and structure of the five decision trails and checksums of the nine diagnostic CSVs. Use `probe39` to rerun the native auction. Append `--native-only` to skip the Simulink files and host controller logs. The Python checker runs without a MATLAB installation. A fresh model execution requires MATLAB and Simulink.
