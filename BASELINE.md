# AisleLab · Who waits longer when the fleet speeds up?

**Zanxu Chen · Xiamen University Malaysia**  
MathWorks Global Student Challenge 2026 · Robotics · [Warehouse Robotics Simulation, project 212](https://github.com/mathworks/MATLAB-Simulink-Challenge-Project-Hub/tree/main/projects/Warehouse%20Robotics%20Simulation)

![AisleLab, a warehouse simulation with 128 robots](evidence/cover.png)

A warehouse can improve its delivery dashboard while making its slowest orders even later. In one replay, the 95th percentile of ordinary delivery time fell from 376 to 368 seconds. The 99th percentile rose from 408 to 420. This project asks **when should the dispatcher reject an apparently faster schedule?**

## Follow one order

Download the repository, extract it and open [demo/Replay.html](demo/Replay.html) in a browser. The page runs offline. On GitHub, download the file first. Select **Review · 116**, then compare the two highlighted pickup times for order **#192**.

| Window 974230 | Neural35 | Fixed35 |
|---|---:|---:|
| Robot assigned to #192 | 94 | 112 |
| Dispatch tick | 116 | 120 |
| Time to reach pickup | 94 s | 16 s |
| Wait for inspection | 0 s | 10 s |
| Time from release to exit | 300 s | 240 s |

Robot 112 starts eight seconds later but takes a much shorter route to the rack. Four orders finish earlier, **two finish later** and 186 tie. Check #128 and #190 to see the losses. Both ordinary P95 and P99 improve by four seconds. Throughput stays flat. Selecting window **974958** shows the opposite outcome for the review budget. Two expensive checks leave every delivery unchanged.

## Run the project

Use a clean, writable checkout. Keep the files together, including the four SLX files. Set the MATLAB current folder to this directory. The tested host was MATLAB Online R2026b Update 2 with Simulink in normal mode. The Level-2 MATLAB S-functions in [native](native) are part of the model. No language model, API key, training service or external data download is needed at runtime.

**MATLAB with Simulink** · Run the end-to-end demonstration.

~~~matlab
report = validate_entry35;
open_system(report(4).model)
set_param(report(4).model,'ZoomFactor','FitSystem')
~~~

This reloads both archived models for 974958, runs six reference cases, then builds, closes and reopens both models for 974230. It writes new model names if occupied. Expect `Four closed-loop checks passed`. The run writes a fresh JSON report. To open the exact archived model shown in the video directly, use the following commands in a clean session.

~~~matlab
addpath('native')
mdl = 'Aisle35_Fixed35_L8_N128_S974230_D0';
open_system(mdl)
set_param(mdl,'ZoomFactor','FitSystem')
out = sim(mdl);
K = out.get('kpis261');
assert(isequal(size(K),[252 11]) && K(end,3)==192)
~~~

**MATLAB without Simulink** · Reconstruct every order and both alternatives at the first review.

~~~matlab
addpath('demo')
[cases,traces] = run_cases35;
cases(2).reviews(1)
traces(2).Fixed35.jobs(192)
~~~

**Python 3.10+** · Check the archived evidence, then recalculate the experiment tables. Both commands use the standard library. The first checks the distributed files against their hashes, so run it on an unmodified checkout.

~~~sh
python -B tests/check_entry.py
python -B benchmark/verify.py
~~~

For a fresh simulation of the benchmark, see the [C++17 replay instructions](benchmark/README.md). For the two case studies, see the [demo walkthrough](demo/README.md). If another model with the same name is open, save your work and close that model before running the test.

## How it works

Every two simulated seconds the plant advances travel, charging, inspection, packing and conveyor service. On every other tick, up to four available robots compete for at most sixteen released tasks. The assignment algorithm prices immediate departures and future robot availability. It also allocates inspection and packing stations. A small numerical network uses three layout features and five live demand and availability features to adjust sixteen costs.

**Neural35** uses the default proposal. **Fixed35** fixes the review budget at two, while retaining dynamic prices. Once all orders have arrived and at most sixteen remain unassigned, the controller can replay two candidate continuations from the same state. A switch needs a higher score and six no-loss checks covering throughput, energy, mean urgent latency, ordinary P95, P99 and maximum. The baseline **Four35** omits only the last two checks. See [the review code](native/fork28.m) and the [design notes](DESIGN.md).

![Simulink feedback model for the changed dispatch](evidence/Feedback35.png)

MATLAB computes the reference state, command and indicator histories. Simulink feeds the observed state through the policy and plant, with a unit delay storing the next state. The [saved test report](evidence/validation35.json) records **four normal-mode reloads**. Each sample includes 1,481 states, 521 actions and 11 indicators. All state comparisons matched. The maximum action and indicator errors were zero before CSV rounding.

| Case | Samples per policy | Reviews, Neural35 / Fixed35 | Extra simulated steps, Fixed35 | Last delivery | Last return |
|---|---:|---:|---:|---:|---:|
| 974230 | 252 | 0 / 2 | 536 | tick 202 | tick 251 |
| 974958 | 272 | 0 / 2 | 626 | tick 222 | tick 271 |

## What changed across the benchmark?

The compiled simulator ran 2,958 windows across eight layouts, two fleet sizes, two arrival patterns and ten main strategies. The main grid has 946,560 runs. Two further controls bring the archive to 1,135,872. After excluding duplicate burst conditions there are 1,027,008 runs across all twelve methods. Only the **four models above** were verified here in Simulink.

For 128 robots there are 42,792 eligible scenarios per policy. The question below is conditional. In the scenarios where a policy improved ordinary P95 relative to Neural35, how often did P99 get worse?

| Review rule | Natural arrivals | Burst arrivals | Combined |
|---|---:|---:|---:|
| Four checks | 376 / 2,084 | 219 / 1,499 | **595 / 3,583** |
| Six checks | 0 / 1,659 | 0 / 1,276 | **0 / 2,935** |

The six checks accept fewer improvements. Against Four35 under natural arrivals, Fixed35 gives up 0.019% throughput and uses 0.005% more energy per order, while mean P99 improves by 0.246 seconds. Against Neural35 under bursts, it gains 0.145% throughput and uses 0.031% less energy, with the added cost of review. [Paired tables and scope](benchmark/README.md) include a regression on held-out layout 8 and the comparisons against the previous generation.

These are simulated service outcomes from one retailer's demand. Robot trajectories, priorities, faults and service times were modeled. Shortest-path distances and resource queues do not establish collision-free movement. The zero count applies only to these matched comparisons. It gives no guarantee to an individual order or to an unseen warehouse.

## How generative AI was used

OpenAI Codex helped develop the scheduler, MATLAB and Simulink code, batch runner, regression tests, evidence checks, documentation, visuals and video script. The student set the warehouse problem, the performance goals and the requirement to examine tail regressions. AI assistance included substantive implementation decisions. A reproducible example is the **two-list audit fix** in [AI-USE.md](AI-USE.md), with the old file, changed lines, same-trajectory replay and two deliberate corruptions that were rejected. The English narration was synthesized with OpenAI Sound. The live dispatcher uses numerical inference and deterministic assignment.

## Repository guide

| Location | Purpose |
|---|---|
| [validate_entry35.m](validate_entry35.m) and the four root SLX files | Start the demonstration and inspect the saved models |
| [build_aisle261.m](build_aisle261.m), [native](native), [extension](extension) | Construct the model, execute control and plant logic, load frozen parameters |
| [demo](demo/README.md) | Inspect individual orders, compare branches and rebuild the offline page |
| [benchmark](benchmark/README.md) | Rerun the compiled simulator and verify the compressed episode archive |
| [data](data/source35.json) | Transformed inputs, dates and provenance |
| [evidence](evidence/README.md) and [tests](tests) | Host logs, model export, audit change, file checks and regression tests |

## Data and attribution

Adapted from Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, 2012. Historical prefix checks also used Chen's [Online Retail](https://doi.org/10.24432/C5BW33), 2015. The adapted tables retain [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transactions were filtered and divided into 192-line windows, stripped of direct customer identifiers, tokenized and assigned compressed arrival times, simulated payloads, urgency and locations. No physical robot measurements are included. See [NOTICES.md](NOTICES.md).
