# AisleLab 38 · Service priority throughout a shift

[Replay](Replay38.html) · [Results](analysis/README.md) · [MATLAB and Simulink](matlab/README.md) · [Version history](../V37.md)

## What went wrong?

In the earlier controller the third review constrained the effect of a single proposed change relative to continuing with its current plan. Two policies could already have different queues. In the 366-second example the third proposal was never accepted. To diagnose this, line up the same order using release, dispatch, pickup, queue entry, service start and conveyor exit. A station can stay busy even when it is serving jobs in a poor order.

| Order #13 · seconds from shift start | Dispatch | Pickup | QC entry | QC start | Pack entry | Pack start | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Carry36](host/Aisle38_Carry36_L5_N128_S974517_P1_orders.csv) | 4 | 22 | 44 | 54 | 76 | 82 | 120 |
| [Main37](host/Aisle38_Main37_L5_N128_S974517_P1_orders.csv) | 4 | 22 | 44 | 54 | 76 | 448 | 486 |
| [Main38](host/Aisle38_Main38_L5_N128_S974517_P1_orders.csv) | 4 | 22 | 44 | 54 | 76 | 82 | 120 |

Order #13 was released at 2 s. Its release-to-exit latency fell from 484 to 118 s. At 82 s, both #13 and #43 had waited three ticks at packer 4. A lower robot ID let #43 start first in Main37. Other orders also overtook #13. A packing outage from 144 to 224 s made recovery harder. Under Main38, #13 starts first on age alone. Order #43 then finishes at 142 s, 22 s later than under Main37. The long delay disappears in this example while shorter regressions remain.

The [four worst residual delays](analysis/extremes38.md) show a different failure. Between 196 and 232 seconds of the extra wait accumulated before dispatch. This diagnosis was made after the evaluation.

## Control decisions

1. **Before dispatch.** Every four seconds up to four idle robots receive work from at most sixteen released candidates using the existing neural prices and assignment solver. The [bid adjustment](admission38.hpp) applies to eligible pending orders before pruning. In two-second ticks, start with a target of 64 for an urgent job or 128 otherwise. Subtract the shortest idle pickup trip, the estimated loaded journey and one tick per four visible jobs up to 16 ticks. A job gains 160 price units per tick beyond this target in addition to its age term. That term adds 75 units per tick when 64 or more jobs are visible and 420 otherwise. The target estimates risk using current observations.
2. **Selecting a route.** [The proposal](matlab/proposal38.m) gives short pickups a stronger preference when many future jobs remain but few are visible. It brings long downstream journeys forward as the backlog clears. The dispatcher also reconsiders idle vehicles for ordinary jobs using a return-distance estimate. It retains the urgent-arrival forecast and reduces the cost of overlap for ordinary work. Dispatched jobs stay locked.
3. **At the stations.** Every two seconds a [service decision](matlab/grant38.m) ranks robots already waiting at each free inspection or packing station. An order starts with its age in ticks plus 300 if urgent. Once its queue wait reaches `11 − min(floor(age / 16), 8)` ticks it gains `10000 + 10 × wait`. A tie favors the lower vehicle ID. These **6–22 seconds** mark escalation eligibility. A longer wait remains possible. Existing service continues and unavailable stations stay locked. A robot cannot skip service.
4. **After each tick.** The [plant](matlab/plant38.m) enforces legal grants. The controller receives updated fleet and queue information through explicit feedback. The direct path never rolls out another shift. It has no access to the baseline's eventual completion times. These are used for offline evaluation only.

The controller operates at actual decision points. It does not override committed travel, preempt a busy machine or interrupt conveyor motion. Service order is a new control input. Capacity rules, service durations, charging, release traces, distances, breakdowns, neural weights and branch limits are shared.

## Eight policies

| Prefix | Name | Change under test |
|---|---|---|
| g | Carry36 | Reuse a forecast and enforce the fixed final guard |
| m | Main37 | Earlier urgent routing and an adaptive final guard |
| a | NoReview38 | Main37 without simulated reviews |
| d | NoGuard38 | Direct route changes, legacy robot-ID service and no new age term |
| r | NoRoute38 | Direct age protection and queue grants with the previous routing |
| p | Fixed38 | Direct age protection with fixed dispatch targets and an 11-tick queue trigger |
| f | FullReview38 | Restore up to three simulated reviews on top of Main38, in C++ |
| h | Main38 | Direct adaptive dispatch, route selection and station grants |

The common allowance is four simulated branches and 800 simulated branch steps per episode. Each policy may leave capacity unused. All direct variants spend zero simulated steps. This does not equalize actual time. The [timing sample](clock38.csv.gz) uses warm-up and four measured runs in rotating and mirrored order. The mean reduction against Main37 includes the removal of its review. Main38 was **4.94% slower than NoReview38**. The new protection and routing have a cost.

[Timing active dispatch ticks](latency/README.md) isolates the long tail. Main37 spent simulated steps in 625 of 17,010 distinct dispatch ticks. Its P99 without such work was 109.4 µs, slightly faster than Main38 at 112.7 µs. Including all dispatch ticks raises Main37 to 371.1 µs. The measured cycle includes the current plant update. The two policies need different numbers of dispatches. Only ticks that issue at least one order enter this timing distribution.

## Study design

- Parameters were chosen through engineering trials on subsamples of date IDs 1–120 with layouts 1–5 and diagnosis of the known failure. The pilot command below returns a small subset. It does not recreate the entire tuning process. Coefficients were frozen across the final grid. No new neural training was performed.
- All 2,958 windows of [adapted transaction records](../data/source35.json) run with 128 robots, eight layouts, natural compressed arrivals and a burst that moves releases at ticks 8–51 to tick 52. Of 47,328 scenario keys, 4,536 duplicate bursts are excluded. The development region includes the date/layout intersection above and **all** layouts and release modes for window 974517. This leaves 20,211 natural and 16,320 burst cases outside development. Prior versions used these dates. Layouts and service behavior are simulated.
- [The paired report](analysis/README.md) defines the date weighting, monthly resampling, layout transfer, energy conversion and per-order comparisons. The main thresholds use a common reference for each order. The two policies can delay different orders. The absolute worst latency and the worst extra delay are distinct outcomes.
- The two demonstration windows include [a 49,152-exit ledger](case_orders38.csv) across eight methods, eight layouts and two arrival patterns. Four model runs have separate [Simulink evidence](host). Larger comparisons use [C++ results](episodes38.csv.gz). Do not interpret these as hardware observations.

## Reproduce from the repository root

Use [run_upgrade38.m](../run_upgrade38.m) for the four Simulink runs. For offline checks, use Python 3.10 or later with its standard library.

~~~sh
python -B v38/check38.py
python -B v38/build_replay38.py
python -B v38/analysis/test38.py
python -B v38/analysis/verify38.py
python -B v38/analysis/verify_orders38.py
python -B v38/latency/check_cycles38.py
~~~

The first two commands verify saved evidence and the offline replay. The remaining commands test the calculations, reproduce the published tables and check the order and timing records. To rerun the numerical study, use a C++17 compiler with OpenMP or add `--serial`. The recorded build used g++ 16.2.0.

~~~sh
python -B v38/run38.py
python -B v38/run38.py --pilot
python -B v38/run38.py --full --workers 8
python -B v38/run38.py --clock --output local-clock38.csv.gz
python -B v38/run38.py --seeds 974517 972037 --orders local-orders38.csv
~~~

[run38.py](run38.py) checks insertion points before staging the inherited V35 plant and V37 controller in a temporary directory. [engine38.cpp](engine38.cpp) executes the eight variants on each input and records matched order delays. The first three commands compare their rows against the saved archive. Timing varies with machine load. Output filenames must be new. Rebuilding every result takes longer than inspecting the saved tables.
