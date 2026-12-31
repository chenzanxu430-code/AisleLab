# V35 replay benchmark

**Does a lower P95 hide a worse P99?** Compare two review rules against the same default schedule, Neural35. Four35 may replace the default after checking four metrics. Fixed35 also checks ordinary P99 and the slowest ordinary delivery. Both get at most two reviews.

![Matched episode counts for all four conditions](overview.svg)

Across the two release patterns with 128 robots, Four35 lowered P95 in 3,583 runs. P99 rose in 595 of them. Fixed35 lowered P95 in 2,935 runs with zero such reversals. These are different sets of runs. Against Four35 directly, Fixed35 lost 0.019% of throughput and used 0.005% more energy per task under natural arrivals. Its mean ordinary P99 fell by 0.246 seconds. The extra checks trade some speed for protection relative to Neural35. Individual orders can still arrive later. See the [two dispatch examples](../demo/README.md).

## Reproduce from the repository root

### 1. Check the results without compiling

Use Python 3.10 or later. All Python scripts use the standard library and run offline.

```sh
python -B benchmark/verify.py
```

This checks the input hashes and task index, reads the 1,135,872 archived episodes, verifies budget and guard constraints, and reproduces the four CSV files and SVG below. The default command leaves them untouched. Use `--write` to regenerate them.

| File | What it contains |
|---|---|
| [results.csv](results.csv) | 48 combinations of fleet, release pattern and policy. Absolute, day-weighted means and raw run counts. |
| [layouts.csv](layouts.csv) | The same metrics for each of eight layouts and three historical subsets. |
| [paired.csv](paired.csv) | Fifteen matched comparisons per setting, including mean differences, daily wins and losses, and tail reversals. |
| [anchors.csv](anchors.csv) | Three windows × ten original policies extracted from the episode archive for native MATLAB checks. |
| [overview.svg](overview.svg) | The tail comparison above, rendered from paired counts. |

### 2. Check the C++ batch results in MATLAB

Run these commands with the repository root as the current folder. The first call reruns all ten original policies on window 974958 through the native controller and plant. The second also checks window 974230 and a 32-robot outage scenario. Each run compares twelve numeric fields with [the archived references](anchors.csv). No Simulink session is required for this check.

```matlab
addpath('benchmark')
report = check_native35;
report = check_native35('all');
```

To run the saved Simulink models, follow the [main instructions](../README.md). The large study used a C++ batch simulator. The [Simulink validation log](../evidence/validation35.json) covers four reloaded models in MATLAB Online R2026b Update 2. Neural35 and Fixed35 each ran on windows 974958 and 974230. All four runs matched the reference states, commands and eleven indicators.

### 3. Replay the complete simulation grid

Install a C++17 compiler with OpenMP such as GCC. A serial build is available with `--serial`. The scripts use a temporary directory and do not install anything. Each command compares the new results with the archived episodes. Use a new filename for `--output` to save all 29 original fields.

```sh
python -B benchmark/replay.py
python -B benchmark/replay.py --seeds 974230 974958 --serial --output examples.csv
python -B benchmark/replay.py --full --workers 8
```

The quick run covers windows 972001 and 974958, both fleets, all eight layouts, both release patterns and twelve policies, for 768 episodes. A full run checks 1,135,872. Keys and integer fields must match exactly. Mean urgent latency allows a difference below 1e-9 ticks for decimal formatting.

[fast35.cpp](fast35.cpp) is the original batch engine. [replay.py](replay.py) compiles temporary copies using `-O3 -std=c++17 -ffp-contract=off`. It removes the additional V32 development-file read for evaluation. For Four35 only it removes the single P99 and maximum-delay veto line. The simulator loads the same distance maps, controller weights, tasks and outage flags as the original study. It never reads the outcome archive. Python compares outcomes after each batch.

## What changed between policies

All policies consider at most four dispatches per batch, sixteen candidate orders and 24 × 24 QC/pack combinations per order. Most use a learned router and a lower network that adjusts assignment and station costs. The lower V35 network takes three geometry features and five live features, uses four tanh units and emits sixteen bounded adjustments. Dispatch costs are quantized. A change in a predicted cost may leave the winning assignment unchanged.

| Policy | Intervention | Reviews |
|---|---|---:|
| Neural34 | Previous network and late-order costs | 0 |
| Fixed34 | Neural34 with a four-metric review | ≤2 |
| Hard34 | Threshold router and no lower price adjustment, V34 tail costs | 0 |
| Neural35 | Updated price network and late-order costs | 0 |
| Fixed35 | Neural35 with a six-metric review | ≤2 |
| Bias35 | Zero all lower-network inputs. The upper router stays live. | 0 |
| Static35 | Retain only three geometry inputs in the lower network | 0 |
| NoTail35 | Restore V34 late-order costs while keeping the new price network | 0 |
| NoPrice35 | Zero all lower price adjustments | 0 |
| Hard35 | Threshold router and no lower price adjustment, V35 tail costs | 0 |
| Four35 | Remove the P99 and maximum checks from Fixed35 | ≤2 |
| ResidualConstant | Zero lower inputs with V34 parameters and zero-padded new outputs | 0 |

Four35 and ResidualConstant are exploratory controls added after the original ten-policy study. Fixed refers to a review budget. Bias35 retains the lower network's response to zero inputs. No fixed-price optimum is assumed.

A review requires a differing assignment after all releases, tick 112 or later, and at most sixteen unassigned tasks. Two nonrecursive continuations simulate the immediate and future-slot options to completion, with a cap of 1,800 ticks each. An override must improve the original utility by more than 1e-8 and preserve throughput, energy per task, mean urgent latency and ordinary P95. Fixed35 adds two further constraints. Compare Neural35 with Neural34 for equal zero-review budgets, or Fixed35 with Fixed34 and Four35 for equal review limits. Actual branch steps vary.

## Reading the comparisons

Positive throughput and negative energy or latency differences favor the first policy. Values below use the eight-layout average unless specified. Times are in simulated seconds.

| Neural35 minus Neural34 | Throughput | Wh/task | Urgent mean | Ordinary P95 | Ordinary P99 | Ordinary max |
|---|---:|---:|---:|---:|---:|---:|
| 32, natural | +0.101% | −0.008% | −0.336 | −0.583 | −5.711 | −7.457 |
| 32, burst | +0.094% | +0.002% | −0.268 | −0.245 | −3.774 | −4.755 |
| 128, natural | +0.073% | −0.016% | −0.010 | +0.065 | −1.427 | −2.081 |
| 128, burst | +0.063% | −0.003% | −0.072 | −0.167 | −0.751 | −1.154 |
| 128, burst, layout 8 alone | −0.024% | +0.064% | −0.024 | +0.350 | −0.495 | −1.040 |

Layout 8 is a counterexample to uniform improvement. Under burst releases, 128 robots finished more slowly there and consumed more energy per task. The energy advantage of dynamic prices over Bias35 also changes sign at 128 robots across the two release patterns. The two extra checks protect the default branch only. They offer no guarantee against earlier policies or on new demand.

- **Units.** Each independent window contains 192 tasks. One tick equals two simulated seconds. Throughput is 19,200 divided by the last conveyor exit tick, in exits per 100 ticks. Energy per task is `(vehicleJ / 0.9 + facilityJ) / 3600 / 192` in Wh and includes fleet return. Latency starts at the actual release and ends at belt exit. Ordinary P95 and P99 use nearest ranks within each episode. The reported means average these episode quantiles. Urgent latency is a separate mean.
- **Weights.** Average windows and layouts within each trading date, then give dates equal weight. Use `day` from [windows35.csv](../data/windows35.csv). The task table's `day` indexes windows. The tables use `pulse=0` for natural arrivals and `pulse=1` for a burst that delays releases at ticks 8–51 to tick 52. The 567 unaffected burst windows must match natural arrivals exactly and are excluded from burst estimates.
- **Paired fields.** Each `delta_` is model minus reference. Each `pct_` compares the two day-weighted means as a percentage of the reference. `day_se_` is the sample standard deviation of paired daily differences divided by the square root of the number of dates. Daily wins and losses treat differences within 1e-9 as ties. Counts of P95 improvements and P99 regressions are episode counts. These summaries are descriptive and share dates, inputs and a retailer.
- **Budget and utility.** Steps sum simulated branch ticks. They do not measure wall time. Utility uses latencies in ticks and equals `rate - 26*(wh-8.4) - 1.3*(rush-66) - 0.48*(p95-175)`. The P99 and maximum checks are separate from this score.

## Data and scope

Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, 2012. Historical prefix checks also used Chen's [Online Retail](https://doi.org/10.24432/C5BW33), 2015. The adapted transaction tables retain [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [source35.json](../data/source35.json) for the workbook digest and selection history.

- The 567,936 transaction lines become simulated tasks with tokenized products, compressed release ticks, synthetic payload and urgency. Relative seconds are rounded to the nearest 90-second interval. Layouts, outages, robots, service and energy are simulated. The model uses route lengths and station queues and does not enforce individual aisle-cell occupancy.
- The retained 2,227 windows span 303 dates. Another 731 windows come from the earlier year after skipping the first 1,152 eligible lines per date. Of these, 546 have no invoice in common with that year's historical prefix. They form the `clean` subset of `extra`. These dates may also contribute earlier development transactions. All data come from one retailer. Layouts 1–5 were used during parameter selection. Layouts 6–8 were excluded from that step.
- Natural arrivals cover 2,958 windows on 484 dates. Changed bursts cover 2,391 windows on 473 dates. The ten original methods contribute 946,560 runs before and 855,840 after the burst exclusion. The two additional controls bring these counts to 1,135,872 and 1,027,008.
- [episodes.csv.gz](episodes.csv.gz) preserves 17 fields per run, projected from the three original exports by [episodes.py](episodes.py). The [provenance file](provenance.json) records original byte hashes and input hashes with normalized text line endings. Original export files, raw invoices, development data and fitting runs are outside this package. Reproduction begins at the included evaluation tasks, distance maps and frozen parameters. The Python audit checks the archived episode summaries. The simulator recomputes them from the task inputs.
