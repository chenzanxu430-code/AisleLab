# MATLAB and Simulink • 128 robots

## Inspect one scenario

Use a writable checkout with the MATLAB current folder at the repository root. The examples use the saved transaction inputs, layout definitions and neural parameters from the baseline package. All seven variants start from the same physical initial state for a given window.

~~~matlab
addpath('v37/matlab')
r = case37(128,972222,3,true,'Main37');
r.stats
r.events(3)
checks = test37;
~~~

The arguments are fleet size, window ID, layout (1–8), burst flag and policy name. The 2,958 available windows run from 972001 to 974958. All intervals in native outputs are in ticks of two seconds. The burst option delays releases at ticks 8 through 51 until tick 52. The scheduled outages, when enabled for that window, interrupt loaded travel and packing. Priority, travel and failure behavior are simulated.

| Policy | Before the late reviews | Extra decision |
|---|---|---|
| Fixed35 | Original neural dispatch | Two independent reviews only |
| Carry36 | Original neural dispatch | Up to five ticks of extra ordinary delay |
| AdaptOnly37 | Original neural dispatch | Adaptive limit |
| FixedCap37 | New dispatch | Five ticks |
| Main37 | New dispatch | Adaptive limit |
| NoRush37 | Omit the new urgent vehicle selection and service-window penalties | Adaptive limit |
| NoEnergy37 | Omit the early short-route preference, two congestion adjustments and return-time charge | Adaptive limit |

## What the new dispatcher sees

[proposal37.m](proposal37.m) keeps the original wave, crowd, geometry and neural price inputs. The fleet can commit up to four orders every two ticks, using a pool of at most 16 candidate orders and the same assignment solver. The plant controls service locks and the physical sequence of events.

- With over 96 unassigned orders, ordinary bids favor shorter pickup and loaded routes. From 96 down to 41, the dispatcher brings longer loaded trips forward. Remaining counts include orders yet to be released. Only released orders may be assigned.
- For each urgent pickup the controller rechecks idle vehicles. Pickup distance dominates the choice. A return-distance estimate resolves close calls. An agent already committed to another job in the batch stays unavailable. The immediate and deferred plans can choose different robots. Each accepted command carries its own full set of robot identifiers.
- Predicted arrival times of existing urgent jobs and the urgent reservations made in this batch raise the cost of ordinary work near those service windows. Packing equipment with four or more incoming jobs receives an additional penalty near the end. An estimate of the return leg discourages long trips that can keep equipment powered after shipping.
- The same frozen coefficients apply to every map and input. [config37.m](config37.m) identifies which coefficients are removed by each ablation. These are deterministic additions to the pre-existing numerical bidder.

## The third decision

The controller compares immediate assignment A with default B only at an eligible disagreement after the scheduled disruptions, with at most 16 unassigned orders. It can simulate at most four branches and spend at most 800 hypothetical plant steps per episode. Calculations include the first action and end on fleet return. The step cap does not imply a wall-clock deadline.

A second comparison may reuse the winning branch's forecast if the pre-dispatch state matches. The comparison includes accumulated facility energy and excludes the review count and branch-step counter. All scenarios, parameters and future events are fixed for that episode. For a miss, recompute the default first. An incomplete simulation consumes its actual steps and keeps the default. A third comparison is available only after a hit and while the retained default continuation fits the saved credit. Reusing B costs zero new steps. Simulating A can spend at most the lesser of unused credit and the remaining episode budget.

For a completed third comparison, let each signed difference be A's exit tick minus B's for one order. Add the magnitudes of advances to obtain **early**, and all positive differences to obtain **late**. Let **gain** be the reduction in last exit tick. [gate37.m](gate37.m) sets the following limit in ticks.

~~~matlab
limit = min(12, max(0, 2*gain) + floor(early/8));
~~~

All three comparisons require an increase in utility above 1e-8 and no loss in throughput, Wh per task, urgent mean or ordinary P95, P99 and maximum. At the third comparison the adaptive guard also requires no urgent delay, every ordinary delay at or below the limit and total losses no larger than total advances. The resulting 0–24 second limit applies only to that proposal relative to its own default. Changing earlier dispatches can still make orders later than under Fixed35 or Carry36.

## Compare the demonstration windows

The [recorded native trajectories](traces) contain one entry per order and per tick. They are separate from saved Simulink exports. These examples illustrate the decision logic and are not a sample estimate of its average benefit.

- **972037, layout 3 with a burst.** Fixed35 and Carry36 had identical exits. Compared with Carry36, Main37 shipped 97 orders earlier, 69 later and 26 at the same time. Urgent order #164 reached its packing station two seconds later, yet its wait there fell from 70 seconds to 8. Its exit advanced 60 seconds. Ordinary order #187 lost 122 seconds. Main37 made just one review and stayed with its default. The extra-decision guard had no part in this result.
- **972073, layout 5 with natural arrivals.** Compare [FixedCap37](contrast/972073_FixedCap37.json) with [Main37](traces/972073_Main37.json) at tick 128. The two states agree before this review and both policies spend 497 branch steps. The candidate moves the last exit ahead by 4 ticks. Its advances sum to 43 ticks and its delays to 28 ticks. Main37 allows 12 ticks of delay per ordinary order. The largest individual loss is 11 ticks for #145. The fixed five-tick check rejects the same proposal. No urgent exit changes. All of these differences concern the same frozen set of proposals.

To recreate the latter comparison, use the following commands.

~~~matlab
f = case37(128,972073,5,false,'FixedCap37');
m = case37(128,972073,5,false,'Main37');
assert(isequal(f.X(:,1:129),m.X(:,1:129)))
disp([f.events(3).limitTicks m.events(3).limitTicks])
~~~

## Run the feedback models

~~~matlab
reports = run_upgrade37;
open_system(reports(3).host.model)
set_param(reports(3).host.model,'ZoomFactor','FitSystem')
~~~

The first three runs compare Fixed35, Carry36 and Main37 on one input. Subsequent rows run Main37. Pass your own rows of [window, layout, burst flag] or call an individual case.

~~~matlab
addpath('v37/matlab')
entry = validate37(128,972222,3,true,'AdaptOnly37');
~~~

[validate37.m](validate37.m) creates a fresh model name in this folder, runs it in normal mode, saves it, closes it, reopens the SLX and repeats the comparison. The active model uses two explicit Unit Delays for the fleet and the forecast memory. The model receives the immutable scenario and initial state. The expected trajectory is held separately in the checker. The native final tick sets the model's stop time.

For each sample, the checker compares 1,481 plant entries, 521 action entries, 11 performance indicators, 4,451 memory values and 26 diagnostics. The model reuses the baseline plant, so matching logs demonstrate implementation agreement only. Closed-loop execution requires MATLAB and Simulink. Native test runs alone do not create model evidence.

## Read the outputs

- Native arrays use columns for samples in `r.X`, `r.U`, `r.memory` and `r.diagnostics`. Each row of `r.K` is one pre-dispatch sample. `r.events` extracts eligible disagreements and may include decisions after the comparison budget has been spent.
- `export37(r,'my-results')` writes a JSON summary and separate orders, indicator and diagnostic CSVs. The exporter protects existing files. Simulink validation writes the same files from its verified reopening. For physical event reconstruction use `addpath('demo'); trace35(r,'my-trace.json')`.
- Diagnostic columns 6 and 7 count actual A and B steps. Columns 8–10 track saved, spent and remaining credit. Read columns 12–16 and 19–23 for completed comparisons only. A limit of −1 denotes an inapplicable or unfinished third decision. Columns 24–26 give cumulative simulated branches, remaining step budget and a stop flag. The credit and the overall step budget are separate limits.
- [test37.m](test37.m) probes the guard with artificial lags and tests stale forecasts, partial comparisons, exact completion at the cap and reduced credit. It also compares the two ablations and the new dispatcher with numerical reference cases. The artificial probes have no role in the scored results.
