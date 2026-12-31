# AisleLab 36 | Budgeted review

Both controllers reuse the frozen Neural35 proposals, prices, service model and demand. No new model fitting is required. All paths below start at the repository root.

## Native experiment

```matlab
addpath('upgrade/matlab')
r = case36(128,972222,3,true,'Carry36');
r.stats
r.events(3)
results = test36;
```

Use `Fixed35`, `Cache36` or `Carry36` in the final argument. `case36` starts from the scenario alone. It does not load replay logs, benchmark outcomes or other controllers’ states. The reported `steps` count hypothetical two-second plant updates, a measure of simulation work. Actual execution time also depends on the host and cost of memory management.

For standalone native exports, run `export36(r,'fresh-results')`. It writes a summary with the review log, a per-tick KPI table and all order assignments and exits. These outputs require unused names. To recreate a full map and event trace, use the shared exporter.

```matlab
addpath('demo')
trace35(r,'972222_Carry36.json');
```

## Simulink

Run in MATLAB with Simulink from a writable copy of the package.

```matlab
addpath('upgrade/matlab')
main = validate36(128,972222,3,true);
control = validate36(128,974230,8,true);
open_system(main(2).host.model)
```

The optional fifth argument selects a single controller. By default the builder runs Cache36 followed by Carry36. It writes fresh SLX files and checked JSON and CSV exports beside this README. The two explicit Unit Delay blocks store the plant and review memory. The controller reads both at every sample, sends commands to the original plant and writes the next memory. A separate output exposes branch costs and review decisions. Each model is simulated, saved, closed, reopened and simulated again in normal mode. The checker compares every state, action, KPI, memory entry and diagnostic channel against the native run. Only the scenario, initial conditions and stop time are used by the diagram. The native trajectory remains outside the model.

## Why the budget holds

A assigns available robots immediately. B accounts for deferred work. A review evaluates the current action, then runs Neural35 to final fleet return. Eligibility requires differing assignments, tick 112 or later, at most 16 unassigned orders and all orders released. The scheduled disruptions are over by this point. Both branches include the decision tick. A can replace B only if utility improves by more than 1e-8 and throughput, Wh/order, urgent mean, ordinary P95, P99 and maximum all stay equal or improve.

1. **Fixed35** independently simulates A and B at the first two eligible decisions.
2. **Cache36** performs both simulations at the first decision. During each charged simulation it records the next two eligible pre-dispatch states and the terminal state, which includes the individual delivery times and final energy. Only the chosen branch survives. At the second decision the entire checkpoint must match the live state except for two counters, the number of reviews and simulated steps. The same deterministic policy is used throughout the episode. On a match, B’s terminal outcome is reused. A mismatch runs both branches again and grants no credit.
3. **Carry36** can spend the saved B steps once. At the third eligible decision the checkpoint must still match and the known B suffix must fit in the balance. Otherwise the review is skipped. Simulating A stops at the final permitted step. An incomplete simulation is charged and rejected. A completed alternative must pass the six checks and preserve every urgent delivery time or improve it. No ordinary order may be delayed by more than five ticks relative to B.

An early second override changes the reference suffix. The next checkpoint and terminal state then come from the newly accepted A simulation. If B stays in place, the controller promotes the second saved checkpoint. There is no recursive review. Repeated reads of a block in the same tick produce the same outputs.

## Examples and checks

All three rows use 128 robots, burst release and 192 orders. They illustrate mechanics selected after analysis. Full-study claims require the benchmark.

| Seed | Layout | Fixed35 steps | Cache36 | Carry36 | Additional decision |
|---|---:|---:|---:|---:|---|
| 972222 | 3 | 449 | 340 | 441 | Switch at tick 126, with 8 steps left |
| 974230 | 8 | 536 | 403 | 403 | Only two eligible decisions |
| 974958 | 8 | 626 | 477 | 626 | A exhausts the balance and is rejected |

In 972222 the third review changes the assignment of robot 4. Order 184 later moves from packing station 1 to 10. Order 107 can start packing 11 ticks earlier. Four ordinary orders ship earlier, and order 124 ships five ticks later. The last exit moves from tick 208 to 201. Energy falls from 8.04710 to 8.03593 Wh/order. Urgent mean and ordinary P99 remain unchanged. Simulated travel uses shortest-path lengths. These data describe a service model with synthetic priorities and outages.

`test36` compares every Fixed35 state and command against the original implementation, checks Cache36 equivalence apart from branch costs, and verifies the known Carry36 order changes. It also tests stale and ledger-only checkpoints, inadequate credit, exact-cap completion and timeout using isolated memory copies. These synthetic probes are outside the performance runs.

## Reading the output

- `r.X`, `r.U` and `r.memory` store one column per sample. `r.K` has one row per tick. State is sampled before dispatch.
- The first six memory fields count eligible decisions, used hits, saved steps, spent credit, misses and skipped third reviews. The remaining columns, reshaped with `reshape(r.memory(7:end,k),r.c.nx,3)`, are two checkpoints followed by the chosen terminal state.
- `r.c.fields36` names the rows of `r.diagnostics`. `r.events` selects eligible ticks, including those after the review limit. Interpret pass flags and delays only for completed reviews. The extra per-order gate applies to review three.
- `stats.saved` is the credit from the second review. `stats.spent` covers the optional third simulation. The remaining balance equals Fixed35 steps minus actual steps on the same window. All native times are in two-second ticks.
