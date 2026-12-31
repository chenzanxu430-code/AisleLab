# Main39 dispatch results for 128 robots

The [paired replay](../episodes39.csv.xz) compares nine policies on the same historical input. After removing unchanged bursts and development cases, 36,483 scenarios remain. Natural releases retain the simulated timetable. Bursts move releases from ticks 8–51 to tick 52.

Against Main38, Main39 achieved higher throughput, lower energy and lower mean urgent latency together in 8,595 scenarios. At least one of six service or energy measures worsened in 29,322. Those counts can overlap if ordinary tails worsen. Against Fixed38 the corresponding counts were 8,434 and 29,459.

![Paired monthly intervals, ordinary assignment delay and host cost](overview39.svg)

Main39 improved all six average outcomes against Main38 and Fixed38 in both release patterns. The three principal gains held together in 23 of 25 months in each comparison. Layout 5 was the exception among burst releases. Energy per order rose by 0.044% against Main38 and 0.043% against Fixed38.

## End-to-end performance

Each scenario contributes a completion rate in orders per 100 ticks, energy per order and service times in seconds. Average them within a trading date, then give dates equal weight. Urgent latency is the mean from release to conveyor exit. P95, P99 and maximum cover ordinary orders in each scenario, also from release to exit.

| Release | Policy | Rate | Wh / order | Urgent (s) | P95 (s) | P99 (s) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 93.7005 | 7.9015 | 136.6087 | 323.4671 | 348.7407 | 359.9499 |
| Natural | Main37 | 94.3740 | 7.8908 | 135.7842 | 321.5314 | 347.1548 | 358.7270 |
| Natural | Main38 | 94.6100 | 7.8844 | 135.0703 | 316.6381 | 339.6550 | 348.3317 |
| Natural | Fixed38 | 94.6235 | 7.8832 | 134.9568 | 316.6902 | 339.5436 | 348.1082 |
| Natural | Main39 | 95.4285 | 7.8771 | 134.4340 | 313.5362 | 336.1546 | 344.9329 |
| Burst | Carry36 | 87.9999 | 7.8775 | 133.4327 | 307.5314 | 334.7113 | 346.9639 |
| Burst | Main37 | 88.7709 | 7.8572 | 132.8215 | 304.2279 | 331.8422 | 344.7164 |
| Burst | Main38 | 88.8112 | 7.8552 | 131.9351 | 301.4355 | 326.3398 | 335.5653 |
| Burst | Fixed38 | 88.8128 | 7.8548 | 131.9256 | 301.4058 | 326.1946 | 335.3836 |
| Burst | Main39 | 89.2629 | 7.8498 | 131.3612 | 300.2113 | 324.8723 | 334.0228 |

The next comparisons show **improvements for Main39**. Positive values favor Main39. Percentage changes use ratios of date-weighted means. The last five columns show seconds saved. Dispatch P99 stops at assignment, before the robot begins serving that order.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | +1.844 | +0.309 | +2.175 | +9.931 | +12.586 | +15.017 | +5.701 |
| Burst | Carry36 | +1.435 | +0.351 | +2.072 | +7.320 | +9.839 | +12.941 | +7.513 |
| Natural | Main37 | +1.117 | +0.174 | +1.350 | +7.995 | +11.000 | +13.794 | +5.239 |
| Burst | Main37 | +0.554 | +0.095 | +1.460 | +4.017 | +6.970 | +10.694 | +5.099 |
| Natural | Main38 | +0.865 | +0.093 | +0.636 | +3.102 | +3.500 | +3.399 | +1.161 |
| Burst | Main38 | +0.509 | +0.069 | +0.574 | +1.224 | +1.467 | +1.542 | +1.943 |
| Natural | Fixed38 | +0.851 | +0.078 | +0.523 | +3.154 | +3.389 | +3.175 | +1.221 |
| Burst | Fixed38 | +0.507 | +0.064 | +0.564 | +1.194 | +1.322 | +1.361 | +2.000 |

## How long did orders wait for assignment?

Assignment delay runs from release until dispatch to a robot. These are ordinary orders only. The first three columns of times are date-weighted averages. Peak is the single longest wait. The last two counts pool order instances, so dates with many scenarios have more weight. Thresholds are strict and nested.

| Release | Policy | P95 (s) | P99 (s) | Mean max (s) | Peak (s) | >120 s | >180 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 175.949 | 188.569 | 192.386 | 280 | 994,897 | 354,145 |
| Natural | Main37 | 174.676 | 188.107 | 192.229 | 272 | 997,451 | 326,602 |
| Natural | Main38 | 172.173 | 184.028 | 187.212 | 272 | 995,178 | 312,129 |
| Natural | Fixed38 | 172.245 | 184.088 | 187.353 | 272 | 995,267 | 312,272 |
| Natural | Main39 | 171.222 | 182.867 | 185.945 | 272 | 963,667 | 296,438 |
| Burst | Carry36 | 159.547 | 172.009 | 174.758 | 276 | 516,558 | 110,756 |
| Burst | Main37 | 156.765 | 169.595 | 172.307 | 268 | 505,333 | 88,315 |
| Burst | Main38 | 154.889 | 166.439 | 168.726 | 268 | 499,659 | 81,630 |
| Burst | Fixed38 | 154.912 | 166.496 | 168.833 | 268 | 499,688 | 81,766 |
| Burst | Main39 | 153.437 | 164.496 | 166.700 | 268 | 491,275 | 74,960 |

Across 6,165,106 ordinary order instances, the number waiting more than 180 seconds was 393,759 under Main38, 394,038 under Fixed38 and 371,398 under Main39. Assignment and exit percentiles can refer to different orders. Subtracting them does not recover travel time.

## Individual exit delays

An exit delay is the extra time for the same order relative to the indicated control. It can differ from the change in maximum latency. The [order table](orders39.csv) includes the first order ID tied at each largest delay and the number of affected scenarios.

| Release | Policy | Control | Later | Urgent later | >24 s | >120 s | >240 s | Worst (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | Carry36 | 1,605,334 | 102,825 | 670,464 | 38,823 | 381 | 316 |
| Burst | Main38 | Carry36 | 1,284,022 | 83,320 | 520,191 | 29,261 | 69 | 280 |
| Natural | Fixed38 | Carry36 | 1,602,195 | 101,408 | 672,482 | 38,559 | 377 | 302 |
| Burst | Fixed38 | Carry36 | 1,281,946 | 82,875 | 522,180 | 29,219 | 64 | 280 |
| Natural | Main39 | Carry36 | 1,630,078 | 113,495 | 743,074 | 43,746 | 391 | 312 |
| Burst | Main39 | Carry36 | 1,318,852 | 89,243 | 560,058 | 29,496 | 72 | 280 |
| Natural | Main39 | Main37 | 1,629,126 | 108,398 | 644,989 | 38,089 | 482 | 318 |
| Burst | Main39 | Main37 | 1,336,747 | 87,609 | 447,306 | 20,709 | 93 | 278 |
| Natural | Main39 | Main38 | 1,559,218 | 87,994 | 555,978 | 25,800 | 499 | 312 |
| Burst | Main39 | Main38 | 1,272,848 | 70,248 | 400,698 | 17,683 | 129 | 290 |
| Natural | Main39 | Fixed38 | 1,561,242 | 88,803 | 557,655 | 25,790 | 498 | 312 |
| Burst | Main39 | Fixed38 | 1,275,558 | 70,517 | 402,175 | 17,643 | 129 | 290 |

Using Carry36 as a common reference, delays above four minutes affected 450 Main38, 441 Fixed38 and 463 Main39 orders. In direct comparisons, Main39 still delayed 628 orders by more than four minutes versus Main38 and 627 versus Fixed38. Each comparison uses a different reference clock. These counts cannot be added.

The common-reference comparison below counts fewer delays above 240 seconds per 100,000 instances. Each month draw recomputes the pooled rate. Positive values favor Main39. The [risk table](risk39.csv) includes shorter thresholds and the joint subset.

| Release | Against | Saved / 100k | 95% month interval | Omit one month |
|---|---:|---:|---:|---:|
| Natural | Main38 | -0.258 | [-1.496, +1.132] | [-0.709, +0.152] |
| Natural | Fixed38 | -0.361 | [-1.743, +1.132] | [-0.794, +0.061] |
| Burst | Main38 | -0.096 | [-0.835, +0.709] | [-0.260, +0.070] |
| Burst | Fixed38 | -0.256 | [-0.877, +0.438] | [-0.423, -0.136] |

These six ordinary orders generated extreme exit delays in earlier versions. Follow each order on the same window, layout and release pattern. All times run from release to exit in seconds. The five inspected windows are development cases and have no weight in the evaluation results.

| Window | Layout | Release | Order | Carry36 | Main37 | Main38 | Fixed38 | Main39 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 974517 | 5 | Natural | 13 | 118 | 462 | 118 | 118 | 118 |
| 974517 | 5 | Burst | 13 | 118 | 484 | 118 | 118 | 118 |
| 974189 | 5 | Natural | 93 | 118 | 272 | 438 | 386 | 136 |
| 973785 | 5 | Natural | 133 | 134 | 130 | 442 | 442 | 130 |
| 974507 | 5 | Burst | 42 | 116 | 368 | 422 | 428 | 180 |
| 972725 | 1 | Burst | 139 | 372 | 114 | 408 | 378 | 144 |

The observed four-minute count rose against the common reference, and all four monthly intervals above include zero. The replay does not establish a reduction in these rare delays. The longest assignment wait also stayed at 272 seconds for natural and 268 seconds for burst releases.

## What the ablations change

Main39 extends Fixed38. NoPool39 removes credits at initial selection and refill while retaining the distance adjustments for each dispatch stage. NoMatch39 removes the credit for serving an order immediately in the assignment matrix. Fixed39 fixes the new assignment threshold at 50 ticks (100 seconds). NoRoute39 restores V38 robot selection and station prices after matching. It keeps the new queue priorities. Effects can interact.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | NoPool39 | +0.738 | +0.069 | +0.063 | +3.260 | +3.748 | +4.251 | -0.742 |
| Burst | NoPool39 | +0.497 | +0.031 | +0.039 | +2.028 | +2.760 | +2.903 | +0.078 |
| Natural | NoMatch39 | +0.052 | -0.029 | +0.015 | +0.693 | +0.647 | +0.760 | +0.138 |
| Burst | NoMatch39 | +0.002 | -0.052 | +0.010 | +0.220 | +0.018 | -0.033 | +0.278 |
| Natural | Fixed39 | +0.596 | +0.020 | +0.054 | +2.700 | +3.100 | +3.718 | -1.480 |
| Burst | Fixed39 | +0.451 | -0.020 | +0.043 | +2.011 | +2.402 | +2.478 | -0.244 |
| Natural | NoRoute39 | +0.389 | +0.017 | +0.129 | +0.753 | +1.041 | +1.420 | +0.069 |
| Burst | NoRoute39 | +0.269 | -0.002 | +0.078 | +0.488 | +0.810 | +1.006 | -0.035 |

A fixed trigger reduced the count of exits more than four minutes behind Carry36 to 247, compared with 463 for Main39. The adaptive trigger improved rate and end-to-end P99 in both release patterns, with higher assignment P99 than Fixed39. Removing the added match credit saved energy but cost throughput.

## Layout and calendar sensitivity

The next table counts wins across eight simulated layouts. Each layout contributes only its evaluation cases. This means layouts 1–5 and 6–8 have different date coverage. A three-way win requires higher throughput, lower energy and lower mean urgent latency. A six-way win also requires lower ordinary P95, P99 and maximum. The [paired file](paired39.csv) identifies individual losses.

| Release | Against | Rate | Energy | Urgent | P95 | P99 | Max | Three-way | Six-way |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Natural | Main37 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Main37 | 8 | 7 | 8 | 8 | 8 | 8 | 7 | 7 |
| Natural | Main38 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Main38 | 8 | 7 | 8 | 8 | 8 | 8 | 7 | 7 |
| Natural | Fixed38 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Fixed38 | 8 | 7 | 8 | 8 | 8 | 8 | 7 | 7 |

The joint subset requires date IDs above 120 **and** layouts 6–8, with inspected windows removed. It retains 6,792 natural and 5,484 changed burst scenarios. The following comparisons cover these 12,276 scenarios only.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | +0.647 | +0.123 | +0.560 | +3.300 | +3.217 | +2.375 | +1.609 |
| Burst | Main38 | +0.421 | +0.125 | +0.622 | +1.557 | +1.682 | +1.378 | +2.903 |
| Natural | Fixed38 | +0.675 | +0.112 | +0.447 | +3.366 | +3.348 | +2.469 | +1.676 |
| Burst | Fixed38 | +0.398 | +0.119 | +0.601 | +1.530 | +1.398 | +1.035 | +2.984 |

We resampled whole calendar months 10,000 times, drawing the observed number of months uniformly with replacement. Each selected month contributes all its represented daily means. All policies and outcomes use the same draws within each release pattern and subset. The intervals are the 2.5th and 97.5th percentiles by linear interpolation. The last columns count three-way wins within individual months and after dropping one month at a time.

| Scope | Release | Against | Rate gain (%) | Wh saved (%) | Urgent saved (s) | Month | Omit one |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | Natural | Carry36 | [+1.717, +1.976] | [+0.272, +0.347] | [+1.955, +2.407] | 25/25 | 25/25 |
| test | Burst | Carry36 | [+1.355, +1.517] | [+0.318, +0.387] | [+1.917, +2.194] | 25/25 | 25/25 |
| test | Natural | Main37 | [+1.026, +1.209] | [+0.141, +0.208] | [+1.221, +1.480] | 25/25 | 25/25 |
| test | Burst | Main37 | [+0.471, +0.637] | [+0.077, +0.113] | [+1.356, +1.554] | 24/25 | 25/25 |
| test | Natural | Main38 | [+0.781, +0.950] | [+0.069, +0.118] | [+0.551, +0.720] | 23/25 | 25/25 |
| test | Burst | Main38 | [+0.446, +0.574] | [+0.053, +0.087] | [+0.516, +0.631] | 23/25 | 25/25 |
| test | Natural | Fixed38 | [+0.753, +0.949] | [+0.054, +0.102] | [+0.440, +0.605] | 23/25 | 25/25 |
| test | Burst | Fixed38 | [+0.450, +0.564] | [+0.049, +0.079] | [+0.503, +0.625] | 23/25 | 25/25 |
| joint | Natural | Main38 | [+0.510, +0.761] | [+0.089, +0.158] | [+0.471, +0.651] | 17/20 | 20/20 |
| joint | Burst | Main38 | [+0.288, +0.544] | [+0.100, +0.151] | [+0.519, +0.713] | 16/20 | 20/20 |
| joint | Natural | Fixed38 | [+0.522, +0.811] | [+0.077, +0.148] | [+0.355, +0.544] | 16/20 | 20/20 |
| joint | Burst | Fixed38 | [+0.262, +0.519] | [+0.096, +0.144] | [+0.502, +0.690] | 15/20 | 20/20 |

The [intervals](stability39.csv) measure sensitivity to the mix of months from one retailer. Months are treated as exchangeable. Dependence across months, parameter selection, and deployment at a new site are outside this calculation. Intervals are marginal and unadjusted for multiple comparisons. Overlap with zero is consistent with changes in either direction.

## Host cost

The [host sample](../clock39.csv.gz) takes every 127th window starting with the first. Of its 384 scenarios, 297 remain after the evaluation and duplicate filters. A warm-up precedes four interleaved single-thread runs per policy. Divide the summed nanoseconds by 4,000 for average microseconds per episode. The [timing table](time39.csv) uses equal scenario weights. Savings compare summed durations. The full episode includes simulated plant motion and controller setup.

| Against | Main39 (µs) | Control (µs) | Time saved (%) | Faster / cases |
|---|---:|---:|---:|---:|
| Carry36 | 1770.24 | 2033.54 | +12.95 | 257/297 |
| Main37 | 1770.24 | 2108.29 | +16.03 | 250/297 |
| Main38 | 1770.24 | 1772.56 | +0.13 | 148/297 |
| Fixed38 | 1770.24 | 1773.92 | +0.21 | 151/297 |

Only Carry36 and Main37 spend branch simulation steps. Zero branch steps still leaves ranking, matching and station admission work. Host times depend on the machine, build and load. The [dispatch tick benchmark](../latency/README.md) measures individual cycles separately.

Measured episode times were similar to both V38 controls. Main39 was faster in 148 of 297 cases against Main38 and 151 against Fixed38. Its measured P99 dispatch cycle was slower than both, so there is no clear decision-speed advantage.

## Verification and limits

Run `python -B v39/analysis/verify39.py` from the repository root with Python 3.10+ and the standard library. It checks all six CSV files, this report and the figure. Add `--write` to rebuild them. Run `python -B v39/analysis/test39.py` for synthetic boundary tests.

- The raw 47,328 scenarios pair 2,958 windows of 192 tasks with eight layouts and two release patterns. Four previous controllers must match the [V38 archive](../../v38/episodes38.csv.gz) on all 36 previously recorded fields. The audit checks exact agreement before dropping 4,536 unchanged burst duplicates.
- Of 42,792 remaining cases, 6,309 are development. These cover date IDs 1–120 with layouts 1–5 and all layouts of five previously inspected windows (974517, 974189, 973785, 974507, 972725). The `test` partition comprises 20,179 natural and 16,304 burst cases. Date IDs are not chronological and previous versions used these inputs. Layout changes do not constitute independent field trials.
- [Absolute results](metrics39.csv) compute rate as 19,200 divided by the final exit tick. A tick is two seconds. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 and 192 for Wh per order. Fields beginning with `delta_` in the paired file use Main39 minus the control.
- Assignment counts are cross-checked with nearest-rank percentiles. Exit delay bins are checked against total and maximum delay and the identified order. Run `python -B v39/analysis/verify_orders39.py` to recompute 38,160 summary values from the [five-window exit ledger](../case_orders39.csv). It contains 138,240 exit timestamps across all 80 raw scenarios, including unchanged bursts. Those timestamps cannot independently establish assignment times.
