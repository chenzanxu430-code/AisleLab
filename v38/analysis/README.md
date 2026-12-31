# What changed for 128 robots?

The replay compares eight policies on **36,531 evaluation scenarios** outside the development region. Main38 used no simulated review branches. Relative to Main37, it improved throughput, energy per order and urgent mean together in 6,370 scenarios. At least one of six outcomes worsened in 30,275. The two counts can overlap when an ordinary tail measure worsens.

Calling an order late here means that it exited after the same order under the indicated control. Against Carry36, the number of exit delays above four minutes was **827 for Main37 and 454 for Main38**. In a direct comparison with Main37, Main38 delayed 2,888,387 of 7,013,952 order instances, including 182,095 of 840,702 urgent instances. An improving mean does not guarantee an earlier exit for each order.

The paired single-thread timing sample has 297 evaluation scenarios. Main38 took 2138.0 µs per simulated episode on average, compared with 2528.1 µs for Main37. These timings include the plant and controller.

![Paired intervals, extreme delays and elapsed time](overview38.svg)

Main38 improved all six date-weighted means against Carry36 under both release patterns on all eight layouts. Against Main37, the main weakness was burst throughput. Its small positive average hides declines on layouts 1, 2, 3 and 5, and the paired monthly interval includes zero. Urgent mean, P95, P99 and ordinary maximum improved on every layout under both release patterns.

## Service and energy

Each mean gives equal weight to each represented trading date. The rate counts exits per 100 two-second ticks. Latencies run from release to conveyor exit. Urgent time is the mean within a scenario. P95, P99 and maximum use ordinary orders within the same scenario.

| Release | Policy | Rate | Wh / order | Urgent (s) | P95 (s) | P99 (s) | Max (s) | Review steps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 93.6898 | 7.9016 | 136.6223 | 323.5007 | 348.7719 | 359.9814 | 406.76 |
| Natural | Main37 | 94.3633 | 7.8910 | 135.7940 | 321.5640 | 347.1907 | 358.7569 | 385.83 |
| Natural | FullReview38 | 94.7432 | 7.8826 | 135.0784 | 316.4804 | 339.3598 | 347.9275 | 386.00 |
| Natural | Main38 | 94.5993 | 7.8846 | 135.0784 | 316.6738 | 339.6930 | 348.3693 | 0.00 |
| Burst | Carry36 | 87.9873 | 7.8776 | 133.4391 | 307.6009 | 334.7768 | 347.0261 | 458.91 |
| Burst | Main37 | 88.7577 | 7.8574 | 132.8291 | 304.2974 | 331.9107 | 344.7833 | 452.61 |
| Burst | FullReview38 | 88.9465 | 7.8531 | 131.9414 | 301.2870 | 326.0009 | 335.1087 | 450.85 |
| Burst | Main38 | 88.7986 | 7.8553 | 131.9416 | 301.5049 | 326.4070 | 335.6307 | 0.00 |

The next tables report improvements. Positive values favor the policy on the left. Rate gain and Wh saved use ratios of day-weighted means. The four latency columns give seconds saved.

| Release | Policy | Control | Rate gain (%) | Wh saved (%) | Urgent (s) | P95 (s) | P99 (s) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | Carry36 | +0.971 | +0.216 | +1.544 | +6.827 | +9.079 | +11.612 |
| Burst | Main38 | Carry36 | +0.922 | +0.283 | +1.498 | +6.096 | +8.370 | +11.395 |
| Natural | Main38 | Main37 | +0.250 | +0.081 | +0.716 | +4.890 | +7.498 | +10.388 |
| Burst | Main38 | Main37 | +0.046 | +0.026 | +0.888 | +2.793 | +5.504 | +9.153 |

## Individual orders and extreme delays

All thresholds are strict. An order delayed by exactly 240 seconds is excluded from the >240 s column. Counts pool scenario instances, so dates with more windows contribute more. The largest single-order delay differs from a change in the ordinary maximum latency. The two maximum latencies may belong to different orders.

| Release | Policy | Control | Later | Urgent later | >10 s | >24 s | >60 s | >120 s | >240 s | Worst (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main37 | Carry36 | 1,573,466 | 89,201 | 1,061,605 | 658,572 | 260,622 | 51,456 | 605 | 328 |
| Burst | Main37 | Carry36 | 1,258,018 | 71,678 | 825,243 | 494,779 | 185,002 | 33,325 | 222 | 344 |
| Natural | Main38 | Carry36 | 1,607,855 | 102,925 | 1,093,655 | 671,783 | 259,562 | 38,910 | 384 | 320 |
| Burst | Main38 | Carry36 | 1,285,268 | 83,349 | 862,883 | 520,818 | 188,071 | 29,291 | 70 | 306 |
| Natural | Main38 | Main37 | 1,602,254 | 99,347 | 1,013,811 | 572,993 | 207,338 | 32,660 | 596 | 312 |
| Burst | Main38 | Main37 | 1,286,133 | 82,748 | 760,989 | 402,560 | 128,853 | 20,163 | 89 | 294 |

The extreme improvement came with more short delays. Against Carry36, the count above 24 seconds rose from 1,153,351 to 1,192,601. The number of later urgent exits also rose from 160,879 to 186,274. Against Main37 directly, 685 orders waited more than four additional minutes.

A common reference permits a direct risk comparison. Both dispatchers use the same Carry36 exit time for each order. An improvement equals the Main37 count minus the Main38 count per 100,000 order instances. Shift counts classify which dispatcher had fewer delays above 240 seconds in that scenario. They cannot establish whether the two policies delayed the same individual orders.

| Scope | Release | Main37 | Main38 | Fewer in shift | More in shift | Saved / 100k | 95% interval | Omit one month |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| test | Natural | 605 | 384 | 477 | 269 | +5.695 | [+4.556, +6.721] | [+5.412, +5.966] |
| test | Burst | 222 | 70 | 206 | 55 | +4.851 | [+3.668, +5.819] | [+4.545, +5.069] |
| joint | Natural | 130 | 108 | 111 | 90 | +1.684 | [+0.461, +2.846] | [+1.397, +2.012] |
| joint | Burst | 60 | 17 | 56 | 13 | +4.079 | [+3.168, +5.120] | [+3.858, +4.276] |

The [risk table](risk38.csv) uses the paired month draws described below. Every draw recomputes the pooled denominator from its selected months. An interval spanning zero is consistent with either direction of change. Rare counts are sensitive to the sampled months.

These are the most delayed orders for Main38 against each control in each release pattern. An inspected development window is listed separately. A tie selects the first scenario in archive order and the simulator's first matching order ID within it.

| Scope | Release | Control | Window | Layout | Order | Urgent | Extra seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | Natural | Carry36 | 974189 | 5 | 93 | no | 320 |
| test | Burst | Carry36 | 974507 | 5 | 42 | no | 306 |
| test | Natural | Main37 | 973785 | 5 | 133 | no | 312 |
| test | Burst | Main37 | 972725 | 1 | 139 | no | 294 |
| inspected | Natural | Carry36 | 974517 | 4 | 139 | no | 218 |
| inspected | Burst | Carry36 | 974517 | 4 | 95 | no | 232 |
| inspected | Natural | Main37 | 974517 | 4 | 139 | no | 220 |
| inspected | Burst | Main37 | 974517 | 4 | 95 | no | 236 |

The [selected order file](../case_orders38.csv) also lets us follow the **same** order across policies. In development window 974517, Main37's largest delay relative to Carry36 came from a different order than Main38's. These two examples were already inspected during design and are excluded from all evaluation averages.

| Release | Peak under | Layout | Order | Carry36 (s) | Main37 (s) | Main38 (s) |
|---|---:|---:|---:|---:|---:|---:|
| Natural | Main37 | 5 | 13 | 118 | 462 | 118 |
| Natural | Main38 | 4 | 139 | 130 | 128 | 348 |
| Burst | Main37 | 5 | 13 | 118 | 484 | 118 |
| Burst | Main38 | 4 | 95 | 116 | 112 | 348 |

## Which change mattered?

NoReview38 disables Main37's simulated review. Comparing Main38 with NoReview38 holds this cost choice fixed. NoGuard38 drops age-based bid increases and the new station admission rule while retaining robot and station routing changes. NoRoute38 retains the older pricing and robot selection with the new age and station protections. Fixed38 uses fixed dispatch deadlines and station triggers. FullReview38 adds up to three previous-generation reviews to Main38. Effects can interact.

| Release | Policy | Control | Rate gain (%) | Wh saved (%) | Urgent (s) | P95 (s) | P99 (s) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | NoReview38 | Main37 | -0.148 | -0.028 | -0.001 | -0.217 | -0.395 | -0.472 |
| Burst | NoReview38 | Main37 | -0.147 | -0.029 | -0.002 | -0.223 | -0.382 | -0.494 |
| Natural | Main38 | NoReview38 | +0.398 | +0.109 | +0.716 | +5.107 | +7.893 | +10.859 |
| Burst | Main38 | NoReview38 | +0.193 | +0.055 | +0.889 | +3.016 | +5.886 | +9.647 |
| Natural | Main38 | NoGuard38 | +0.208 | +0.052 | +1.572 | +4.527 | +7.396 | +10.563 |
| Burst | Main38 | NoGuard38 | +0.120 | +0.004 | +1.519 | +2.366 | +5.358 | +9.076 |
| Natural | Main38 | NoRoute38 | +0.198 | +0.073 | -0.477 | +0.688 | +0.767 | +0.733 |
| Burst | Main38 | NoRoute38 | +0.072 | +0.044 | -0.362 | +0.466 | +0.560 | +0.438 |
| Natural | Main38 | Fixed38 | -0.013 | -0.015 | -0.114 | +0.052 | -0.109 | -0.220 |
| Burst | Main38 | Fixed38 | -0.002 | -0.005 | -0.010 | -0.029 | -0.143 | -0.182 |
| Natural | Main38 | FullReview38 | -0.152 | -0.026 | -0.000045 | -0.193 | -0.333 | -0.442 |
| Burst | Main38 | FullReview38 | -0.166 | -0.028 | -0.000201 | -0.218 | -0.406 | -0.522 |

Age-based dispatch and station admission together reduced delays over 240 seconds from 990 for NoGuard38 to 454 for Main38, using Carry36 as the common reference. The adaptive thresholds alone show no clear advantage. Fixed38 had 445 such delays and slightly better mean throughput, energy and urgent latency under both patterns. The routing change increased throughput and saved energy at the expense of urgent latency.

FullReview38 used its review mechanism in 32,530 of 36,531 scenarios, spending 14,791,259 simulated steps. Main38 and FullReview38 tied on all six outcomes in 26,061 scenarios. Without review, Main38 improved at least one outcome and lost none in 0, while at least one outcome worsened in 10,470. A tie on summaries can still conceal different order histories.

## Stability across layouts and months

The joint subset requires both a date ID above 120 and a layout from 6 to 8, with the inspected window removed. Each individual layout uses that layout's evaluation rows. Layouts 1–5 therefore omit the early date IDs, unlike layouts 6–8. The layouts are simulated variants on one transaction source. These checks cannot establish transfer to a new retailer or physical warehouse.

| Release | Policy | Control | Rate gain (%) | Wh saved (%) | Urgent (s) | P95 (s) | P99 (s) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | Carry36 | +1.201 | +0.262 | +1.523 | +7.212 | +9.239 | +11.626 |
| Burst | Main38 | Carry36 | +1.070 | +0.345 | +1.518 | +7.258 | +8.849 | +11.270 |
| Natural | Main38 | Main37 | +0.363 | +0.100 | +0.801 | +4.752 | +6.947 | +9.184 |
| Burst | Main38 | Main37 | +0.132 | +0.028 | +0.762 | +3.186 | +5.253 | +8.139 |

The next table counts layout-level improvements out of eight. The three-way criterion requires simultaneously higher rate, lower energy and lower urgent mean. Six-way also requires lower ordinary P95, P99 and maximum. The [paired table](paired38.csv) includes the signed changes for each layout and for cases with and without disruptions.

| Release | Control | Rate | Energy | Urgent | P95 | P99 | Max | Three-way | Six-way |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Natural | Main37 | 7 | 8 | 8 | 8 | 8 | 8 | 7 | 7 |
| Burst | Main37 | 4 | 6 | 8 | 8 | 8 | 8 | 3 | 3 |

For each evaluation group and release pattern we resample whole calendar months 10,000 times. Each draw samples as many months as observed, uniformly with replacement. Every selected month retains all its represented daily means, so a month with more dates contributes more. Each draw uses the same months for both policies and every metric. Intervals use the 2.5th and 97.5th percentiles with linear interpolation. The last columns count three-way wins in individual months and after omitting one month at a time.

| Scope | Release | Control | Rate gain (%) | Wh saved (%) | Urgent saved (s) | Month | Omit one |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | Natural | Carry36 | [+0.901, +1.038] | [+0.197, +0.234] | [+1.382, +1.716] | 25/25 | 25/25 |
| test | Burst | Carry36 | [+0.850, +0.989] | [+0.259, +0.307] | [+1.377, +1.604] | 25/25 | 25/25 |
| test | Natural | Main37 | [+0.196, +0.301] | [+0.062, +0.097] | [+0.625, +0.808] | 22/25 | 25/25 |
| test | Burst | Main37 | [-0.024, +0.117] | [+0.011, +0.042] | [+0.811, +0.959] | 12/25 | 25/25 |
| joint | Natural | Carry36 | [+1.085, +1.317] | [+0.222, +0.302] | [+1.362, +1.686] | 20/20 | 20/20 |
| joint | Burst | Carry36 | [+0.938, +1.198] | [+0.316, +0.378] | [+1.359, +1.648] | 19/20 | 20/20 |
| joint | Natural | Main37 | [+0.276, +0.461] | [+0.073, +0.121] | [+0.680, +0.938] | 17/20 | 20/20 |
| joint | Burst | Main37 | [-0.004, +0.280] | [-0.002, +0.061] | [+0.649, +0.874] | 12/20 | 20/20 |

Calendar months are treated as exchangeable blocks. Serial dependence between months and policy selection on previously seen data are outside this calculation. The intervals describe sensitivity to the mix of historical months. They are marginal, overlap across comparisons and have no adjustment for multiple comparisons.

## Measured runtime

The [timing replay](../clock38.csv.gz) starts at the first window and takes every 127th window, giving 24 windows and 384 scenario keys. Its outcomes and delay counters must match the main grid. After warm-up, each policy runs four times in interleaved order per scenario. We divide their combined elapsed nanoseconds by 4,000 to obtain average microseconds per episode. The table uses only evaluation cases after removing unchanged bursts. Each retained scenario has equal weight for timing. Total savings use the ratio of summed durations.

| Release | Policy | Control | Mean (µs) | Control (µs) | P95 (µs) | Time saved (%) | Faster / runs |
|---|---:|---:|---:|---:|---:|---:|---:|
| active | Main38 | Carry36 | 2138.01 | 2455.96 | 2901.74 | +12.95 | 235/297 |
| active | Main38 | Main37 | 2138.01 | 2528.08 | 2901.74 | +15.43 | 237/297 |
| active | Main38 | NoReview38 | 2138.01 | 2037.43 | 2901.74 | -4.94 | 108/297 |
| active | Main38 | FullReview38 | 2138.01 | 2640.44 | 2901.74 | +19.03 | 258/297 |
| natural | Main38 | Carry36 | 2200.56 | 2475.15 | 2875.63 | +11.09 | 122/162 |
| natural | Main38 | Main37 | 2200.56 | 2495.53 | 2875.63 | +11.82 | 120/162 |
| natural | Main38 | NoReview38 | 2200.56 | 2103.40 | 2875.63 | -4.62 | 61/162 |
| natural | Main38 | FullReview38 | 2200.56 | 2596.49 | 2875.63 | +15.25 | 130/162 |
| burst | Main38 | Carry36 | 2062.96 | 2432.93 | 2937.25 | +15.21 | 113/135 |
| burst | Main38 | Main37 | 2062.96 | 2567.14 | 2937.25 | +19.64 | 117/135 |
| burst | Main38 | NoReview38 | 2062.96 | 1958.27 | 2937.25 | -5.35 | 47/135 |
| burst | Main38 | FullReview38 | 2062.96 | 2693.19 | 2937.25 | +23.40 | 128/135 |

Active combines both release patterns. The runtime P95 is a percentile of per-scenario four-run averages. Timing depends on this host, build and background load. Top-level plant execution, assignment and controller construction still cost time even with zero simulated branches. The timer excludes input loading, map preparation, final scoring and reporting. It cannot establish a per-decision deadline or MATLAB, Simulink or hardware speed.

## Reproduction and scope

Run `python -B v38/analysis/verify38.py` from the repository root with Python 3.10+ and its standard library. It compares every generated table, the figure and this file with the archived versions. Add `--write` to rebuild them. Use `--no-clock` to check the five performance tables alone. Run `python -B v38/analysis/test38.py` for small synthetic checks. The separate `python -B v38/analysis/verify_orders38.py` reconstructs release and urgency from the task file and checks 49,152 exit times across the two selected windows against 7,424 summary values. It checks the first order ID tied at every maximum.

- The [grid](../episodes38.csv.gz) pairs 2,958 adapted transaction windows, eight layouts, 128 robots and two release patterns. In the burst case, releases from ticks 8 to 51 move to tick 52. The audit checks 47,328 keys against the scenario index and the [prior controls](../../v37/episodes37.csv.gz). It requires unchanged cases to match before dropping 4,536 duplicate bursts.
- Of the 42,792 retained scenarios, 6,261 are development. This includes date IDs 1–120 with layouts 1–5 plus all 16 scenarios from previously inspected window 974517. The remainder comprises 20,211 natural releases and 16,320 changed bursts. The joint subset has 6,804 and 5,490 respectively. Earlier versions used these transaction windows and date IDs are not chronological. The label `test` identifies a layout and date-ID partition of existing replays. No new field data was collected.
- [Absolute means](metrics38.csv) first average over all retained scenarios on the same date within a group and release pattern. Rates equal 19,200 divided by the last exit tick. Energy divides vehicle joules by 0.9, adds facility joules, then divides by 3,600 and 192. Waiting sums robot-seconds. Clearance includes travel after the last exit.
- In [paired results](paired38.csv), `delta_` means policy minus reference. Wins require a strict improvement and ties use exact integer numerators within each scenario. A Pareto win improves at least one of the six service and energy outcomes without worsening any of them. Daily and monthly direction tests use a numerical tolerance of 1e−9.
- [Order counts](orders38.csv) are totals. The audit checks the threshold bins against the maximum and total delay, checks the indicated peak order against its release and urgency and reconciles net time with both baselines. These summaries cannot recover every exit timestamp. For a trace, add `--orders PATH` to an [engine replay](../run38.py) and use a new output path.
- [Monthly sensitivity](stability38.csv) includes the bootstrap seed, weakest calendar month and range after each single-month omission. [Host timings](time38.csv) include median paired changes and the raw sample before duplicate removal.
