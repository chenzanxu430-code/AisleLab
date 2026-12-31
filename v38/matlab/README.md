# Direct dispatch and station control in MATLAB

The first example reproduces a blocked packing queue. Run these commands with the AisleLab directory as the MATLAB current folder.

~~~matlab
addpath('v38/matlab','demo')
r = case38(128,974517,5,true,'Main38');
a = trace35(r);
disp(a.jobs(13))
disp(a.jobs(43))
disp(r.stats)
checks = test38;
~~~

The arguments select fleet size, order window, layout, burst flag and method. This version uses 128 robots. Windows run from 972001 to 974958, with layouts 1–8. The burst option moves releases at ticks 8 through 51 to tick 52. One tick is two seconds. All timing fields in the raw files are ticks. Demand is derived from retail transactions. Travel, service, priority, faults and energy are simulated.

## Reproduce the saved loops

All four saved models were closed, reopened and run in Simulink R2026b Update 2 on MATLAB Online. The host reports show exact agreement in state, controller memory and control diagnostics across 1,067 samples. The maximum recorded action and KPI errors were both zero. The independent audit matched all 768 conveyor exits to the corresponding C++ records and recomputed all 1,536 station grants from the native traces.

![Main38 feedback paths in Simulink](../host/Feedback38.png)

With MATLAB and Simulink available, run the following in a writable checkout.

~~~matlab
reports = run_upgrade38;
~~~

The first window runs Carry36, Main37 and Main38. The second runs Main38. Each model runs once in memory, then saves, closes, reloads and runs again in normal mode. The acceptance checks compare every sample to the native synchronous simulation. A repeated run uses new names under `v38/matlab`. The submission records are kept separately under [host](../host).

To run one model or inspect a previously saved one, use the following commands from the same directory.

~~~matlab
addpath('native','upgrade/matlab','v37/matlab','v38/matlab')
report = validate38(128,974517,5,true,'Main38');
open_system(fullfile('v38','host','Aisle38_Main38_L5_N128_S974517_P1.slx'))
~~~

[validate38.m](validate38.m) sets a fixed two-second step. The 1,481-component state and controller memory each feed back through a Unit Delay. The controller emits 649 values, consisting of two capacity fields, 512 robot assignment fields, 128 service grants and seven original decision fields. Main38 uses 136 memory values including 128 queue clocks. Carry36 and Main37 retain their forecast cache for a total of 4,579 values. All state resides in explicit signals. Calling a block twice at one sample leaves the next result unchanged.

| Window and layout | Policy | Samples | Last exit (s) | Wh/order | Urgent mean (s) | Ordinary P95 / P99 (s) | Rollout steps |
|---|---|---:|---:|---:|---:|---:|---:|
| 974517, L5 burst | Carry36 | 284 | 478 | 8.2400 | 154.59 | 342 / 374 | 586 |
| 974517, L5 burst | Main37 | 278 | 486 | 8.1611 | 141.06 | 326 / 406 | 574 |
| 974517, L5 burst | Main38 | 274 | 468 | 8.1443 | 148.35 | 320 / 360 | 0 |
| 972037, L3 burst | Main38 | 231 | 388 | 7.9241 | 137.08 | 284 / 310 | 0 |

GNU Octave 11.3.0 ran the MATLAB functions to produce the four native trace JSON files. The run continues after the final conveyor exit until the last robot returns. The table contains selected demonstrations. It includes an urgent-order regression against Main37 in the first window. Use the paired replay for general conclusions.

## Trace a station decision

In the first example, orders 13 and 43 reach packer 4 at tick 38 in both Main37 and Main38. The packer becomes free at tick 41. Both have waited three ticks. Main37 chooses robot 62 on order 43 ahead of robot 124 on order 13. Later arrivals keep overtaking order 13. The interruption at packers 1–6 occupies ticks 72 through 111. Order 13 finally starts service at tick 224 and exits at tick 243.

[grant38.m](grant38.m) compares the ready jobs at each free station. Both jobs in this example are ordinary. Their ages at tick 41 are 40 and 34 ticks. The age term alone reverses their order before the waiting bonus applies. Order 13 exits at tick 60, **366 seconds earlier**. Order 43 exits at tick 71, **22 seconds later**. These changes describe the same two jobs across two policies. The example does not isolate the adaptive threshold. Fixed38 also produces the same order exits as Main38 in this scenario.

For each job, age counts time since release. Wait counts completed ticks in its current queue. The waiting bonus starts at `11 − min(floor(age/16),8)` ticks. Scores add age, 300 for urgent orders, and a bonus of `10000 + 10 × wait` once the threshold is reached. Higher scores win, with lower robot IDs breaking ties. This threshold changes priority without guaranteeing a maximum delay. The longest Main38 packing queue wait in this example is 71 ticks.

[plant38.m](plant38.m) rejects grants that leave an available station idle despite waiting work, start two services on one station, use a busy or unavailable station, or address a robot outside a queue. The physical update in [plant261.m](../../native/plant261.m) preserves eight QC ticks, eleven packing ticks and eight conveyor ticks. An outage on loaded travel freezes movement at ticks 42 through 49. Packing outages pause active service and keep unserved robots waiting. Queue clocks reset on a grant and do not count interruptions to active service.

## Trace a dispatch decision

[proposal38.m](proposal38.m) builds the current assignment and the deferred-slot assignment, retaining at most 16 candidate orders and dispatching at most four every other tick. When assignments differ, direct policies use the deferred-slot result without simulating either future. The solver and price calculations still consume CPU time.

* Dispatch starts from a target of 64 ticks for urgent orders and 128 for ordinary orders. Main38 subtracts the shortest available pickup distance, the shortest downstream route and one tick per four visible orders up to 64. Each tick above this adjusted target adds 160 to the bid. Each elapsed tick adds 75 with at least 64 visible orders, otherwise 420.
* While more than 96 orders remain unassigned, the ordinary route adjustment adds 65 times pickup distance under high backlog and subtracts 280 times that distance otherwise. With 41–96 remaining it adds 110 times downstream length. Later it adds 100 times the sum of both lengths. These are increments to the archived Main37 bids.
* The route variant can reconsider the idle robot for an ordinary order using a return-distance proxy with weight 100. Urgent pickup choices keep weight 1. Earlier assignments remain locked. The urgent arrival-window charge on ordinary jobs drops from 600 to 70.

| Policy | Dispatch | Station priority | Simulated reviews |
|---|---|---|---|
| Carry36 | Original bids | Robot ID | Up to three, fixed late guard |
| Main37 | Staged bids | Robot ID | Up to three, adaptive late guard |
| NoReview38 | Main37 direct | Robot ID | None |
| NoGuard38 | Route changes only | Robot ID | None |
| NoRoute38 | Age and deadline changes only | Adaptive | None |
| Fixed38 | Route and fixed deadline | Fixed waiting trigger | None |
| Main38 | Route and adaptive deadline | Adaptive | None |

FullReview38 is an additional C++ comparison. The fixed variant uses the same age and urgency terms while keeping the dispatch target and 11-tick waiting trigger fixed. All direct variants keep the same maximum simulation allowance of four branches and 800 steps while using zero steps.

## Inspect the evidence

[export38.m](export38.m) writes the JSON report, 11 KPI columns, 34 control diagnostics and a 17-column order table. Columns 27–34 in the diagnostic file give pre-service queue sizes, grants, longest current waits and the number of grants differing from a lowest-ID choice on the same live queues. Order tables provide independent queue arrival and service start times. The two queue waits do not include in-service faults or travel pauses. Legacy forecast diagnostics occupy columns 1–26.

Run `python -B v38/check38.py` from AisleLab with Python 3.10 or newer. It checks saved model connections, recorded reopening results, the controller ledger and all 1,536 service grants. It reconstructs timing, energy and order priorities from the [native traces](traces) and checks all 768 host exits against the C++ ledger. This read-only audit uses the shared geometry and physics checks in [check37.py](../../v37/check37.py). Append `--native-only` to verify the native traces and C++ ledger independently of the host files. This option skips the saved model, solver, host log and controller diagnostic checks. A fresh Simulink execution requires the MATLAB entry above.

[test38.m](test38.m) exercises outage recovery, ties, invalid grants, repeated decisions and exact agreement with the archived baseline trajectories. Native-only tests can also run in GNU Octave.
