# Dispatch, service and review

## What does the plant represent?

Each independent run contains 192 transaction lines mapped to 192 jobs. Every job requires a pickup, an inspection station, a packing station and a conveyor exit. The robot returns home after the handoff. The order can still be moving on the belt when the vehicle becomes available. The state tracks energy and resource occupancy through return. A completion is credited at the belt exit.

Each step spans two seconds. The Simulink [model builder](build_aisle261.m) creates a discrete feedback loop. [block261.m](native/block261.m) exposes four Level-2 MATLAB S-function roles. One measures dock inputs, one dispatches, one advances the warehouse and one reads the fleet indicators. A Unit Delay carries the state across ticks. Action logs describe what happens **after** the corresponding state sample. Verification counters appear in the next sample. The final command has no successor.

| Stage | Implementation | Decision |
|---|---|---|
| Observe | [observe261](native/observe261.m) | Update charging information available at this tick |
| Control | [control261](native/control261.m) and [dispatch31](native/dispatch31.m) | Admit stations, price tasks and allocate robots |
| Review | [fork28](native/fork28.m) | Compare alternative first batches through the end of service |
| Transition | [plant261](native/plant261.m) | Move work through queues, equipment, belts, return and charging |
| Audit | [audit261](native/audit261.m) | Recount events, service transitions, energy and branch spending independently |

Historical filenames identify the first revision of a shared component. The V35 parameters in [policy35.json](native/policy35.json) and the selected policy name determine the current experiment.

## Why consider a later robot?

An idle robot can be far from the next pickup. Reserving the order for a nearer robot sometimes saves enough travel time to offset the wait. Every four seconds, the dispatcher considers up to four available robots and up to sixteen released orders. It evaluates two assignments. A uses the current robots. B can also price deferred slots. It then scores feasible inspection and packing combinations under capacity levels of 8, 16 or 24. Staging uses shortest-path distances and service resource occupancy.

The [upper selector](native/select33.m) chooses a pricing table. The [lower network](native/select35.m) reads three summaries of layout distances plus pending jobs, available robots, urgent demand, remaining assignments and head-of-queue age. Four tanh units produce sixteen scaled, clipped, integer price adjustments. They affect candidate selection, immediate and deferred assignments, waiting, congestion and return costs. Delayed rows near the end of a run also receive an explicit estimate of tail risk.

Parameter selection used simulation search on layouts 1–5, including mirrored perturbations and energy calibration. Across five stages the development budget was 542,180 simulated episodes including controls, with repeated demand. That count is separate from evaluation. The repository supports inference and benchmark reproduction from frozen parameters. It does not reproduce the historical fitting runs.

## When does a review earn its cost?

Fixed35 keeps the neural prices and adds a budget of at most two reviews per episode. If proposals disagree, all orders are known, the clock is at least 112 and at most 16 jobs remain unassigned, the policy may spend a review. Each branch applies its first action, then rolls forward with Neural35 without nested reviews or future outage information. A branch has a safety limit of 1,800 ticks. Its cost is measured in simulated steps. Equal review limits do not imply equal wall time.

The legacy score uses latencies in **ticks**.

~~~text
utility = rate - 26 × (Wh/order − 8.4) - 1.3 × (urgent mean − 66) - 0.48 × (ordinary P95 − 175)
~~~

To replace B with A, the score must improve by more than 1e-8. Throughput must hold or improve, and five quantities must hold or fall. Those are energy, mean urgent latency, ordinary P95, ordinary P99 and maximum ordinary latency. Four35 deletes precisely the final two conditions. It preserves the same score, matching logic, weights, plant and budget. This comparison isolates the review rule. Neural35 versus Fixed35 instead measures the change from **adding** look-ahead.

## What does the evidence support?

- **Opening example in the video.** For seed 972222, layout 8, 128 robots and natural arrivals, Neural35 records ordinary P95 / P99 of 376 / 408 seconds. Four35 gives 368 / 420, while Fixed35 preserves 376 / 408. The example illustrates a failure mode and was chosen after examining the archive.
- **Less delay for one order can create extra waiting elsewhere.** In the [changed example](demo/README.md), order 192 gains a minute, but order 128 loses 18 seconds and order 190 loses 10. The safeguards apply to episode summaries.
- **Dynamic prices have a small, inconsistent energy effect.** Against Bias35 with 128 robots the mean change is −0.098 mWh per order for natural arrivals and +0.374 mWh for bursts. Bias35 zeros the normalized lower-layer inputs and retains its biases and the upper selector.
- **An unseen layout can regress.** For 128 robots under bursts on layout 8, Neural35 loses 0.024% throughput and uses 0.064% more energy per task than Neural34. [Full comparisons](benchmark/README.md) use day-weighted means. The reversal counts instead count matched scenarios.

Validation on another retailer and measured robot motion are open questions. The service model does not enforce cell-by-cell collision avoidance. It cannot certify deployment safety.
