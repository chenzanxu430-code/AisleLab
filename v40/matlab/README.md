# Dispatch at shared pickup locations

Two orders released at tick zero share the pickup point (3, 7) in window 974125. Under Main39 both wait until tick 128. Main40 sends them at ticks 12 and 18. The logs show **neither order received a group price increase**. Both departed before that rule became active.

## Reproduce the decision

Run from the AisleLab directory. These calls use the native MATLAB functions.

~~~matlab
addpath('v40/matlab','demo')
before = case40(128,974125,8,false,'Main39');
after = case40(128,974125,8,false,'Main40');
[z,names,gaps] = probe40(before,111);
disp(names)
disp(z(ismember(z(:,1),[120 126 128]),:))
disp(gaps(ismember(gaps(:,1),[120 126 128]),:))
a = trace35(after);
disp(a.jobs(111))
disp(a.jobs(136))
checks = test40;
~~~

The five arguments select fleet size, order window, layout, burst flag and policy. The benchmark uses 128 robots and 192 orders per window. Use windows 972001 through 974958 and layouts 1 through 8. A burst moves releases at ticks 8 through 51 to tick 52. One tick is two seconds. The raw CSVs and MATLAB structures use ticks. Demand comes from retail transaction lines. The pickup mapping, priorities, vehicles, service, outages and energy are simulated.

### Why the pair waited

Both jobs are ordinary orders. They carry 30 and 16 kg. The matcher can issue at most four assignments every other tick from a pool of at most 16 orders. A short assignment considers only the current positions. Once all orders have arrived, a larger assignment can include deferred positions. The controller executes only the current positions. All remaining assignments can change later.

| Policy | Order | Opportunities | In pool | Current-only selections | Dispatch tick | To pickup (ticks) | Exit tick |
|---|---:|---:|---:|---:|---:|---:|---:|
| Main38 | 111 | 7 | 3 | 0 | 12 | 10 | 63 |
| Main38 | 136 | 61 | 23 | 1 | 132 | 13 | 187 |
| Main39 | 111 | 60 | 12 | 3 | 128 | 53 | 219 |
| Main39 | 136 | 60 | 9 | 1 | 128 | 56 | 222 |
| Fixed39 | 111 | 7 | 3 | 0 | 12 | 10 | 63 |
| Fixed39 | 136 | 61 | 24 | 1 | 130 | 10 | 179 |
| Main40 | 111 | 7 | 4 | 1 | 12 | 10 | 63 |
| Main40 | 136 | 10 | 6 | 3 | 18 | 16 | 82 |

The [Main39 cost audit for order 111](traces/974125_Main39_P0_gap111.csv) and [the one for order 136](traces/974125_Main39_P0_gap136.csv) show the same forced-dispatch penalty at three important decisions. At tick 120 the nearest idle vehicle is ten travel ticks away. Assigning either job immediately would add 9676 cost units. At tick 126 the nearest travel time is eleven ticks and the penalty falls to 1384. At tick 128 the penalty reaches zero, but the closest vehicle now needs 30 ticks. Joint assignment and vehicle selection give these orders robots 22 and 106 with pickup times of 53 and 56 ticks.

Neither job waits at QC or packing under Main39. For order 111, dispatch accounts for 232 of the 312 extra seconds relative to Main38. The remaining 80 seconds are additional travel before conveyor entry. Under Main40 the fleet still has 168 and 156 orders to dispatch when these two jobs leave the queue. The shared-pickup rule starts at 108. The direct bid changes at the two dispatches are +3900 and +6123 cost units, respectively.

### Check a case where the group rule is active

Order 157 in [the burst case](traces/972128_Main40_P1_order157.csv) is released at tick 52. Its group adjustment is positive at 18 dispatch opportunities, starting at tick 84. At tick 126 two ordinary jobs share its pickup. Order 157 is first, so it receives 15500 additional units. It enters pool position nine. The short assignment skips it, while the full assignment issues the job to robot 18. It exits at tick 184, or 264 seconds after release.

| Window | Order | Main39 | NoGroup40 | NoSlack40 | NoRoute40 | Main40 |
|---|---:|---:|---:|---:|---:|---:|
| 974125, L8 natural | 111 | 438 | 126 | 318 | 126 | 126 |
| 974125, L8 natural | 136 | 444 | 164 | 390 | 164 | 164 |
| 974189, L5 natural | 93 | 136 | 136 | 136 | 136 | 136 |
| 974189, L5 natural | 171 | 426 | 212 | 390 | 224 | 212 |
| 972128, L8 burst | 157 | 430 | 216 | 360 | 312 | 264 |

The table gives **release-to-exit latency in seconds** from the [order ledger](../case_orders40.csv). Order 157 improves by 166 seconds compared with Main39, yet removing the group rule shortens it by another 48 seconds. Orders 111 and 136 both retain their Main40 exit times in NoGroup40. Each ablation reruns the entire window, so assignments and queues can diverge before the tracked order is dispatched.

## Pricing rules

[config40.m](config40.m) defines the policy switches and [proposal40.m](proposal40.m) calculates bids. Let `pending` count released, unassigned orders. Let `remaining` count all unassigned orders in the window. The group census uses only visible, unassigned ordinary orders. No future pickup locations enter the census.

* **Shared pickup.** With at most 108 assignments left, a location containing two or more eligible orders contributes 2000 units per additional order, capped at five increments. The lowest original line number still waiting there receives 13500 more. The original capacities, order identities and separate loads remain intact.
* **Dispatch target.** For ordinary orders, `span` is the shortest available route from the pickup through QC to packing. Main40 uses `50 − floor((min(80,pending) + span)/10)` ticks. Main39 scales those two terms by four and five, respectively. Each excess tick contributes 260 to the current assignment credit and 39 to the direct bid. On an oversubscribed pool the refill score also favors an excess tick by 4800 units.
* **Pickup price.** With more than 96 orders unassigned, the Main39 ordinary stage coefficient on nearest pickup distance changes from −150 to +240. At 48 or fewer pending orders another term subtracts 200 times that distance. Both conditions use the live state and can overlap before all orders arrive.
* **Route price.** The ordinary cost of overlapping an urgent arrival window increases from 250 to 570. The additional weight on the urgent robot's trip home decreases from 135 to 15. The [existing service controller](../../v39/matlab/grant39.m) still arbitrates station grants with queue clocks, urgency, age and return distance.

NoGroup40 removes the shared-pickup adjustment. NoSlack40 restores the previous target and pickup prices together. NoRoute40 restores the two route weights. The benchmark's NoFast40 disables CPU optimizations in the C++ solver. Main40 and NoFast40 share one MATLAB policy. They should agree on every decision. Carry36 retains its simulated reviews. The other eight labels use zero simulated branches under the same ceiling of four branches and 800 steps. Actual matching and route selection still require CPU time.

## Inspect individual decisions

[trace40.m](trace40.m) writes a full history and separate decision files into an unused directory. The archived [native traces](traces) were produced by GNU Octave 11.3.0 using these MATLAB functions. Across the three inputs and nine policy labels, the native comparison matched all 5184 individual exit times and 459 summary values against the C++ records.

~~~matlab
[history,trails,costs] = trace40(after,[111 136],'myEvidence');
~~~

Each order trail starts at release and includes the applied dispatch. Only rows with `opportunity=1` contain a bid. The first 18 columns follow the [V39 decision trail](../../v39/matlab/README.md). In particular, `seeded` identifies a first-pass candidate, `immediate` means the short assignment selects it, and `selected` means the issued command contains it. A zero pool position indicates exclusion. The Main40 files add six columns.

| Column | Meaning |
|---|---|
| samePickup | Count of ordinary pending jobs at this pickup, including the focal order |
| remaining | Whole-window count still unassigned at the start of this decision |
| firstInGroup | Smallest pending ordinary line ID at the pickup, including a lone job |
| groupBid | Added direct bid from the shared-pickup rule |
| slackBid | Direct bid change from the target and pickup prices relative to Main39 on this state |
| pickupRoom | Diagnostic distance margin `max(0,18 − bestPickup)`, excluded from the objective |

The direct bid change excludes separate matching credit and the extra refill score. [probe40.m](probe40.m) recomputes each decision against its recorded command. For each in-pool opportunity it forces the focal job into each current position in turn and solves the remaining assignment. The gap file subtracts the original optimum from the best forced cost in model units. Zero can indicate a tie. This offline probe does not enter the timed scheduler.

## Run the closed loops

All six models ran in normal mode on MATLAB Online with Simulink R2026b Update 2. After reopening, the host reports recorded exact state, memory and diagnostic agreement at 1614 samples, including six initial states and 1608 two-second advances. The maximum recorded action and KPI errors were both zero. An independent audit matched all 1152 order exits to the C++ archive and checked all 2304 service grants.

![Main40 closed-loop model in Simulink](../host/Feedback40.png)

Use MATLAB and Simulink with a writable copy of AisleLab.

~~~matlab
reports = run_upgrade40;
~~~

The first window runs Main38, Main39, Fixed39 and Main40. Each later window runs Main40. [validate40.m](validate40.m) builds, simulates, saves, closes, reloads and reruns each model in normal mode. It verifies every sample against the native MATLAB simulation. New runs use fresh output names under `v40/matlab`. To inspect the archived model or run one example, use the following commands.

~~~matlab
addpath('native','upgrade/matlab','v37/matlab','v38/matlab','v39/matlab','v40/matlab')
open_system(fullfile('v40','host','Aisle40_Main40_L8_N128_S974125_P0.slx'))
one = validate40(128,974125,8,false,'Main40');
~~~

Two Unit Delay blocks store the 1481-component plant state and 136 controller values including 128 queue clocks. The 649-value command holds two capacity fields, 512 assignment fields, 128 grant flags and seven decision fields. The [plant](../../v38/matlab/plant38.m) rejects conflicting grants, grants to unavailable stations and avoidable station idling. All six examples retain the loaded-travel interruption at ticks 42–49 and packing outages at stations 1–6 during ticks 72–111.

| Window | Policy | Samples | Last exit (s) | Wh/order | Urgent mean (s) | Ordinary P95 / P99 (s) |
|---|---|---:|---:|---:|---:|---:|
| 974125, L8 natural | Main38 | 260 | 424 | 8.2013 | 139.84 | 402 / 418 |
| 974125, L8 natural | Main39 | 276 | 452 | 8.2530 | 143.04 | 398 / 444 |
| 974125, L8 natural | Fixed39 | 280 | 456 | 8.2633 | 143.04 | 408 / 450 |
| 974125, L8 natural | Main40 | 250 | 432 | 8.1394 | 139.12 | 394 / 420 |
| 974189, L5 natural | Main40 | 248 | 416 | 8.1391 | 143.41 | 388 / 410 |
| 972128, L8 burst | Main40 | 300 | 494 | 8.2931 | 139.43 | 364 / 390 |

Samples include the initial state and continue until all vehicles return. In the first window Main40 improves all five reported metrics against Main39. Against Main38 it finishes eight seconds later and has a two-second higher ordinary P99. These selected windows diagnose behavior. Consult the full paired replay for overall comparisons.

## Run the checks

* `test40` exercises the two earlier order delays, both sides of the group threshold, all five focal orders, repeated decisions, and restoration of Main39 on identical inputs.
* `summary = compare40;` runs nine policy labels on the three selected inputs using the full package. It compares all 5184 individual exits with the C++ ledger and checks the two computationally equivalent policies sample by sample.
* `python -B v40/check40.py` uses Python 3.10 or newer. It reads the [saved models and reports](../host), checks solver and block connections, reconstructs energy and service, and verifies the dispatch trails, ablation examples and paired results. It checks the archived forced costs for consistency and file integrity. Use the native probe to solve the forced assignments again. Append `--native-only` to skip Simulink files and host diagnostics. Neither command runs Simulink.
