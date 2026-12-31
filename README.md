# AisleLab · Who waits longer when the fleet speeds up?

**Zanxu Chen · Xiamen University Malaysia**  
MathWorks Global Student Challenge 2026 · Robotics · [Warehouse Robotics Simulation, project 212](https://github.com/mathworks/MATLAB-Simulink-Challenge-Project-Hub/tree/main/projects/Warehouse%20Robotics%20Simulation)

![AisleLab, a warehouse simulation with 128 robots](v40/cover.png)

**One order leaves 312 seconds earlier. What happens to the others?** In one simulation, two orders at the same pickup point save 592 seconds together. The other 190 orders lose 946 seconds in total. The last parcel still leaves 20 seconds earlier. A faster shift can hide longer waits.

## Follow the decision

Open [the interactive replay](v40/Replay40.html) from a local copy. Start with window 974125, layout 8, natural arrivals. Compare Main39 and Main40 for orders 111 and 136, then inspect the rest of the shift. The recorded replay works offline.

| Seconds from shift start | Main38 | Main39 | Fixed39 | Main40 |
|---|---:|---:|---:|---:|
| Dispatch of order 111 | 24 | 256 | 24 | 24 |
| Exit of order 111 | 126 | 438 | 126 | 126 |
| Dispatch of order 136 | 264 | 256 | 260 | 36 |
| Exit of order 136 | 374 | 444 | 358 | 164 |

Order 111 waited an extra 232 seconds before dispatch in Main39 relative to Main38. Reaching the pickup point took 86 seconds longer and the remaining trip was six seconds shorter. Neither service station caused the loss. The [native cost probe](v40/matlab/README.md) measures the cost of forcing the job into the assignment at earlier decisions.

Every four seconds, up to four robots can take work from at most 16 shortlisted orders. A frozen neural network contributes to assignment prices. V40 changes how visible demand and route length influence priority, adjusts pickup costs as the queue drains, and gives the first ordinary job at a busy pickup point a bonus late in dispatch. **Both illustrated orders get a robot before the bonus becomes active.** The [ablations](v40/analysis/README.md) test that mechanism on the larger sample.

## Run the closed loop

From the extracted repository root in MATLAB with Simulink, run

~~~matlab
reports = run_upgrade40;
open_system(reports(4).host.model)
set_param(reports(4).host.model,'ZoomFactor','FitSystem')
~~~

[Six saved models and their logs](v40/host) were reopened and simulated in MATLAB Online R2026b Update 2. The 1,614 samples include the initial states and vehicle returns. Replayed actions and monitored indicators matched the native implementation. The [model diagram](v40/host/Feedback40.png), [MATLAB test notes](v40/matlab/README.md) and [full reproduction guide](v40/README.md) document the comparison. In a separate C++ runner, nine controllers replayed the same 47,328 scenarios each. The large sweep is a simulator benchmark.

## What the larger comparison shows

The evaluation retains **36,437 matched scenarios** after removing duplicate bursts and development cases. Each contains 128 robots and 192 orders. The table shows Main40 minus Main39. We average within dates and give each date equal weight.

| Arrivals | Throughput | Wh per order | Mean urgent | Ordinary P95 | Ordinary P99 |
|---|---:|---:|---:|---:|---:|
| Natural | +0.303% | −0.114% | −0.234 s | −0.555 s | −0.878 s |
| Burst | +0.665% | −0.340% | −0.295 s | −2.168 s | −2.921 s |

All five average measures also improve against Fixed39 and Main38. The gains vary. Rate, energy and urgent latency all improve over Main39 on five of eight layouts under natural releases. In a restricted layout and date comparison, natural-release intervals include zero for throughput and energy. Average ordinary maximum latency rises 0.902 seconds under natural releases.

- **Which orders suffer?** Using Carry36 as a common reference, the count more than four minutes later falls from 458 to 117. There are 439 resolutions, 19 persistent cases and 98 new cases. The two-minute count rises from 73,096 to 100,859. In a direct comparison with Main39, 277 orders are more than four minutes slower under Main40. [See the identity audit](v40/transfer/README.md).
- **What does a decision cost?** The [updated implementation](v40/latency/README.md) takes 106.30 microseconds at P99 versus 118.82 for Main39. With [the same optimizations for both](v40/latency/shared.md), Main40 takes 104.30 versus 102.50. The [shared whole-shift comparison](v40/analysis/shared.md) likewise shows a small overhead. We cannot claim a consistent speed advantage.
- **Where is the tradeoff?** Removing the group bonus reduces moderate delays at the cost of throughput and ordinary P99. Restoring the old urgency and distance weights increases throughput but raises the four-minute count to 247. The [benchmark](v40/analysis/README.md) includes negative results.

This study uses simulated vehicle travel, outages, energy and service with transactions from one retailer. No physical robot or independent warehouse was tested. The simulator cannot certify collision avoidance or safety.

## Repository guide

| Start here | What to look for |
|---|---|
| [run_upgrade40.m](run_upgrade40.m) and [v40/matlab](v40/matlab) | Run the controller and simulated plant in feedback. Rebuild the six Simulink cases and compare individual dispatch decisions. |
| [v40/host](v40/host) | Saved Simulink models, time series, diagnostic outputs and order histories from MATLAB Online. |
| [v40/Replay40.html](v40/Replay40.html) | Open the downloaded file in a browser to follow one order and compare policies without MATLAB. |
| [v40](v40/README.md) and [v40/analysis](v40/analysis/README.md) | C++ replay, ablations, timing studies, experimental protocol and evaluation results. |
| [data](data), [benchmark](benchmark) and [NOTICES.md](NOTICES.md) | Adapted retail transaction inputs, provenance, attribution and benchmark reconstruction. |
| [tests](tests), [demo](demo), [native](native), [evidence](evidence), [extension](extension) and [upgrade](upgrade) | Earlier implementations, verification and demonstrations used in the video. The numbered folders v37 through v40 preserve each successive study. |
| [AI-USE.md](AI-USE.md) | How Codex and Sound contributed, how the outputs were checked and which claims remain unverified. |

## Previous experiments

[Neural pricing and review limits](BASELINE.md) · [V36](V36.md) · [V37](V37.md) · [V38](V38.md) · [V39](V39.md). Earlier evaluations use different exclusion lists. All current comparisons rerun the controls on the V40 split.

## Generative AI and data

OpenAI Codex contributed to controller design, MATLAB and Simulink implementation, C++ replay, trace debugging, statistical checks, documentation and video production. One suspected fix was the group bonus. We logged activation at dispatch and removed that bonus in a paired rerun. Both checks showed it was inactive for the focal orders. OpenAI Sound generated the English narration. [AI use and verification](AI-USE.md) includes the engineering checks. Dispatch itself uses numerical code and requires no external AI service.

Adapted from Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, 2012, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The input is filtered and tokenized, grouped into windows of 192 transaction lines and mapped to compressed arrivals, synthetic job attributes and locations. See [sources and reuse](NOTICES.md) and [data provenance](data/source35.json).
