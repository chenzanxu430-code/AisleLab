# AisleLab 37 · An earlier intervention for urgent work

[Interactive comparison](Replay37.html) · [Paired evaluation](analysis/README.md) · [Timing and urgent orders](analysis/runtime.md) · [Month sensitivity](analysis/uncertainty.md) · [MATLAB models](matlab/README.md)

**Question.** Under the same look-ahead limits, can a 128-robot fleet improve throughput, Wh per job and mean urgent latency together? This is a controlled simulation. The dispatch rule is the intervention. Release schedule, route tables, station service, charging, outages, candidate pool size, neural parameters and review resource ceilings are shared.

## Protocol and scope

1. Load the same 2,958 windows of 192 adapted transaction lines from [the baseline](../data/source35.json). Window IDs run from 972001 to 974958. Simulate layouts 1 through 8. Use the compressed release ticks, then repeat with releases in ticks 8 through 51 moved to tick 52. Keep only one result when both inputs are identical. A tick represents two simulated seconds.
2. Restrict V37 parameter development to the intersection of date IDs 1–120 and layouts 1–5. These IDs are workbook-derived, not chronological. Development used multiple heuristic pilot sweeps, including subsamples of this region and simulations without final reviews. The small pilot option below returns a subset for inspection. It does not reconstruct the full search. The winning constants are engineering choices, with no claim of optimality. The network weights come from the baseline. No new network training is claimed.
3. Freeze [the switches and coefficients](matlab/config37.m) across layouts and dates. Evaluate separately on 20,219 natural and 16,328 changed-burst scenarios outside the development region. The joint subset restricts both date IDs and layouts to those outside development. The complete archive also includes the development region and unmodified burst controls. See [the group definitions](analysis/README.md). Earlier versions evaluated the same retailer, so this is a transfer test within the simulator.
4. Aggregate metrics across windows and layouts per trading day, then weight trading days equally in each release group. Compare actual costs on matched cases. Use [the month check](analysis/uncertainty.md) to measure the sensitivity of these averages. The selected examples below and in the video are deliberately illustrative.

## Decisions and trade-offs

[proposal37.m](matlab/proposal37.m) and [engine37.cpp](engine37.cpp) implement the controller. The original plant can expand from 8 to 16 to 24 active stations of each kind as workload rises. The same hysteresis and delay apply to all policies. Matching uses at most sixteen released orders and commits up to four idle vehicles per dispatch tick. Total episode size is known. Future jobs count toward remaining work but cannot enter a live assignment.

- **Trip length.** When over 96 jobs remain unassigned, ordinary priorities are reduced by 120 times the shortest loaded-route estimate plus 180 times the nearest pickup distance. This favors short jobs. At 41–96, add 260 times the loaded-route estimate to pull long jobs forward. At 40 or fewer, the original tail price remains. The station score also discounts early overlap and queue prices for ordinary work while more than 48 remain. It charges 125 per estimated tick of late return exposure beyond tick 206.
- **Urgent jobs.** After the assignment solver picks a batch, each urgent job can keep its vehicle or take another currently unclaimed idle one. The cost uses 1,000 times pickup distance plus a return proxy, with vehicle index resolving ties. Already assigned vehicles stay unavailable. A latest-arrival estimate for urgent work and within-batch updates penalize ordinary visits around predicted inspection and packing times. The triangular penalties use half-widths of nine and fourteen ticks with a coefficient of 600. They influence price, without modifying service discipline or reserving a physical slot.
- **Packing pressure.** When at most 88 jobs remain, stations with at least four approaching jobs receive an extra time-overlap charge. The price scales with the excess count above three, the triangular window of eighteen ticks and a coefficient of 80. These estimates are deliberately coarse. They can shift work onto a different queue.
- **Last comparison.** [gate37.m](matlab/gate37.m) checks utility and all six measures first. Only the third review adds the order-level guard. In two-second ticks, the allowed ordinary delay is the smaller of 12 and twice the positive last-exit gain plus one eighth of total advances rounded down. Total delays may not exceed total advances. No urgent order may lose time at that step. See [the exact formula](matlab/README.md). Earlier decisions can still move any individual exit in either direction.

The baseline treats paths as travel durations on layout graphs. Congestion comes from contention for shared equipment, vehicle availability and queue timing. This study does not simulate continuous collision dynamics, sensing error or safe stopping distances.

## Compute accounting

A review requires eligible disagreement after all jobs arrive, no earlier than tick 112 and at most sixteen unassigned tasks. Branches run through fleet return. Every newly simulated step counts, including an unfinished comparison. At most four new branches and 800 hypothetical steps are available. Cached continuations are valid only at matching physical states under the same deterministic decision process. This uses the [V36 checkpoint method](../upgrade/bench/README.md).

The third review requires the cached default to fit the credit saved at the previous review. It costs zero new steps. Charge the alternative up to the lower of the saved credit and the unused overall allowance. A timeout keeps the default. Tight37 adds a retrospective upper limit equal to the smaller of the two realized baseline step counts in each scenario, which can be zero. The executable checks that Main37 and Tight37 end in identical physical states whenever the tighter cap can cover the original work.

| Archive prefix | Policy | Intervention |
|---|---|---|
| f | Fixed35 | Up to two independent comparisons |
| g | Carry36 | Verified reuse and a third comparison with a five-tick cap |
| a | AdaptOnly37 | Carry36 with only the adaptive gate |
| t | FixedCap37 | V37 early dispatch with the old five-tick cap |
| h | NoRush37 | Main37 without vehicle reselection and urgent time windows |
| e | NoEnergy37 | Main37 without early short-trip preference, queue discounts and return charge |
| m | Main37 | Full intervention |
| b | Tight37 | Full intervention with a per-case offline budget, C++ only |

Neither the fixed ceiling nor Tight37 equalizes CPU time. The [runtime report](analysis/runtime.md) isolates whole-episode execution in one thread. Keep timing separate from physical simulation time and the branch ledger.

## Reproduce

Start at the extracted repository root. Python 3.10 or later and its standard library suffice for the offline checks. The first command also checks the file manifest. The archive includes the .slx files, order tables and logs of the four runs, plus a native fixed-cap comparison. These offline checks do not invoke the Simulink engine.

~~~sh
python -B tests/check_entry.py
python -B v37/check37.py
python -B v37/build_replay37.py
python -B v37/analysis/test37.py
python -B v37/analysis/verify37.py
python -B v37/analysis/time37.py
python -B v37/analysis/uncertainty37.py
~~~

For new simulations use [run_upgrade37.m](../run_upgrade37.m) in MATLAB with Simulink, or run the following separate benchmark with a C++17 compiler. The archived build used g++ 16.2.0. Use the serial flag if OpenMP is unavailable. Different toolchains may render floating-point text differently.

~~~sh
python -B v37/run37.py --seeds 972037 972073 --serial
python -B v37/run37.py --pilot
python -B v37/run37.py --full --workers 8
python -B v37/run37.py --clock --serial --output local-clock37.csv.gz
~~~

[run37.py](run37.py) generates a temporary header from [the checked baseline](../benchmark/fast35.cpp), skips a training-only input and inserts two ordinary bid adjustments that are disabled for the controls. It preserves the original file. Each untimed replay checks its records against [the full table](episodes37.csv.gz) and [urgent diagnostics](episodes37-diagnostics.csv.gz). The clock run samples every 127th window, rotates policy order and records four timed repetitions after a warmup. The output option requires a new filename and also writes a diagnostics table. The supplied [timing archive](clock37.csv.gz) is retained for the timing audit.

The HTML replay is standalone. Open it after downloading the repository. To regenerate it after a deliberate trace change, pass `--write` to the [page builder](build_replay37.py). Only the archived traces, logs and reports correspond to the included checksums.
