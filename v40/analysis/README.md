# What changes when 128 robots use Main40?

This study compares nine controllers over **36,437 evaluation scenarios**. Main40 improved throughput, energy per order and mean urgent latency together in 8,786 scenarios relative to Main39. It improved at least one of six outcomes without hurting any in 6,879 cases. These groups overlap.

Using Carry36 exit times as a common reference, delays above four minutes affected 448 order instances for Main38, 458 for Main39, 247 for Fixed39 and 117 for Main40. These counts preserve the original order IDs. A separate direct comparison finds 277 Main40 orders more than four minutes later than Main39.

For runtime, the chart shows the original Main39 implementation. With [the same optimizations for all controls](shared.md), Main40 takes longer per episode than Main38, Main39 and Fixed39. The speed comparison depends on which code the controls use.

![Mean performance, individual exit delays and runtime](overview40.svg)

## End-to-end performance

Each scenario contributes a completion rate in orders per 100 ticks, energy per order in Wh and seconds of latency. We average over the scenarios of one date first and then give all dates equal weight. Urgent time is the mean from release to conveyor exit. Ordinary P95, P99 and maximum also run from release to exit. They are within-scenario statistics, averaged over dates.

| Release | Policy | Rate | Wh / order | Urgent (s) | P95 (s) | P99 (s) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 93.7033 | 7.9014 | 136.6082 | 323.4399 | 348.7175 | 359.9295 |
| Natural | Main38 | 94.6129 | 7.8843 | 135.0694 | 316.6097 | 339.6273 | 348.3054 |
| Natural | Main39 | 95.4320 | 7.8770 | 134.4329 | 313.5083 | 336.1258 | 344.9053 |
| Natural | Fixed39 | 94.8671 | 7.8785 | 134.4872 | 316.2099 | 339.2269 | 348.6216 |
| Natural | Main40 | 95.7215 | 7.8680 | 134.1985 | 312.9536 | 335.2474 | 345.8071 |
| Burst | Carry36 | 88.0091 | 7.8774 | 133.4331 | 307.4890 | 334.6727 | 346.9320 |
| Burst | Main38 | 88.8207 | 7.8552 | 131.9354 | 301.3925 | 326.2987 | 335.5255 |
| Burst | Main39 | 89.2725 | 7.8498 | 131.3610 | 300.1694 | 324.8305 | 333.9817 |
| Burst | Fixed39 | 88.8718 | 7.8482 | 131.4047 | 302.1769 | 327.2301 | 336.4592 |
| Burst | Main40 | 89.8664 | 7.8230 | 131.0661 | 298.0018 | 321.9092 | 332.4454 |

In performance comparisons, **positive gains favor Main40**. Rate gain and energy saving use ratios of date-weighted averages. The five latency columns show seconds saved. Dispatch P99 stops at robot assignment. The first four latency columns include service through exit.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | +2.154 | +0.422 | +2.410 | +10.486 | +13.470 | +14.122 | +5.598 |
| Burst | Carry36 | +2.110 | +0.690 | +2.367 | +9.487 | +12.764 | +14.487 | +6.703 |
| Natural | Main38 | +1.172 | +0.207 | +0.871 | +3.656 | +4.380 | +2.498 | +1.056 |
| Burst | Main38 | +1.177 | +0.409 | +0.869 | +3.391 | +4.390 | +3.080 | +1.132 |
| Natural | Main39 | +0.303 | +0.114 | +0.234 | +0.555 | +0.878 | -0.902 | -0.107 |
| Burst | Main39 | +0.665 | +0.340 | +0.295 | +2.168 | +2.921 | +1.536 | -0.811 |
| Natural | Fixed39 | +0.901 | +0.133 | +0.289 | +3.256 | +3.980 | +2.815 | -1.583 |
| Burst | Fixed39 | +1.119 | +0.320 | +0.339 | +4.175 | +5.321 | +4.014 | -1.055 |

Main40 had higher average throughput, lower energy per order and shorter urgent times than all four controls in both release patterns. Against Main39, natural releases tell a more mixed story for ordinary orders. Their average P95 and P99 fell, while the mean of the scenario maxima rose by 0.90 seconds. Assignment P99 also rose under both patterns.

### Do all six outcomes agree in individual scenarios?

Dominance requires at least one strict improvement with no regression across rate, energy, urgent mean, ordinary P95, P99 and maximum. Mixed cases have both a gain and a loss. Percentages use all scenarios in each row, including ties. No timing enters these six-way tests.

| Release | Against | Cases | Main40 dominates (%) | Control dominates (%) | Mixed (%) | Ties (%) |
|---|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 20,152 | 39.21 | 1.00 | 59.79 | 0.00 |
| Burst | Carry36 | 16,285 | 44.30 | 0.82 | 54.88 | 0.00 |
| Natural | Main38 | 20,152 | 27.16 | 4.32 | 68.52 | 0.00 |
| Burst | Main38 | 16,285 | 28.52 | 3.37 | 68.11 | 0.00 |
| Natural | Main39 | 20,152 | 16.49 | 8.65 | 74.85 | 0.00 |
| Burst | Main39 | 16,285 | 21.83 | 5.81 | 72.36 | 0.00 |
| Natural | Fixed39 | 20,152 | 21.35 | 6.18 | 72.47 | 0.00 |
| Burst | Fixed39 | 16,285 | 25.81 | 4.50 | 69.69 | 0.00 |

## Waiting for a robot

These ordinary-order times cover release to assignment. The first three times are date-weighted averages. Peak is the longest wait in the entire row. Counts pool order instances and use strict thresholds. P99 waits and P99 exit times may refer to different orders.

| Release | Policy | P95 (s) | P99 (s) | Mean max (s) | Peak (s) | >120 s | >180 s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 175.924 | 188.545 | 192.364 | 280 | 993,344 | 353,456 |
| Natural | Main38 | 172.148 | 184.003 | 187.188 | 272 | 993,614 | 311,520 |
| Natural | Main39 | 171.196 | 182.840 | 185.918 | 272 | 962,128 | 295,839 |
| Natural | Fixed39 | 169.905 | 181.364 | 184.365 | 272 | 997,440 | 282,865 |
| Natural | Main40 | 170.972 | 182.947 | 186.235 | 272 | 979,733 | 289,644 |
| Burst | Carry36 | 159.503 | 171.969 | 174.717 | 276 | 515,431 | 110,204 |
| Burst | Main38 | 154.847 | 166.398 | 168.685 | 268 | 498,532 | 81,173 |
| Burst | Main39 | 153.394 | 164.454 | 166.658 | 268 | 490,151 | 74,526 |
| Burst | Fixed39 | 153.264 | 164.211 | 166.470 | 264 | 492,828 | 73,534 |
| Burst | Main40 | 154.003 | 165.265 | 167.553 | 268 | 496,349 | 74,592 |

## Individual exit delays

An exit delay compares the same order under two policies. The >240 s column counts increases strictly above 120 two-second ticks. Rows share order instances and must not be added across controls. See the [full counts and peak order IDs](orders40.csv).

| Release | Policy | Reference | Later | Urgent later | >24 s | >120 s | >240 s | Worst (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | Carry36 | 1,603,245 | 102,702 | 669,473 | 38,730 | 379 | 316 |
| Burst | Main38 | Carry36 | 1,282,494 | 83,269 | 519,449 | 29,202 | 69 | 280 |
| Natural | Main39 | Carry36 | 1,627,914 | 113,360 | 741,969 | 43,660 | 389 | 304 |
| Burst | Main39 | Carry36 | 1,317,285 | 89,179 | 559,245 | 29,436 | 69 | 276 |
| Natural | Fixed39 | Carry36 | 1,675,387 | 113,937 | 755,844 | 34,616 | 208 | 296 |
| Burst | Fixed39 | Carry36 | 1,343,824 | 89,515 | 559,372 | 23,521 | 39 | 292 |
| Natural | Main40 | Carry36 | 1,674,328 | 96,970 | 866,399 | 57,249 | 93 | 288 |
| Burst | Main40 | Carry36 | 1,329,567 | 78,786 | 668,692 | 43,610 | 24 | 272 |
| Natural | Main40 | Main38 | 1,646,657 | 69,038 | 786,068 | 39,418 | 72 | 282 |
| Burst | Main40 | Main38 | 1,313,821 | 58,376 | 601,824 | 29,461 | 12 | 276 |
| Natural | Main40 | Main39 | 1,730,778 | 91,527 | 808,348 | 43,673 | 232 | 298 |
| Burst | Main40 | Main39 | 1,339,556 | 70,269 | 599,187 | 37,140 | 45 | 268 |
| Natural | Main40 | Fixed39 | 1,645,103 | 90,707 | 767,105 | 61,654 | 254 | 298 |
| Burst | Main40 | Fixed39 | 1,300,351 | 69,848 | 574,238 | 40,164 | 39 | 294 |

To compare a common event rate, both policies use Carry36 as the reference for every order. The next table measures fewer delays above 240 seconds per 100,000 order instances. Each paired month draw recomputes the pooled denominator. The [risk table](risk40.csv) includes shorter thresholds and the joint subset.

| Release | Against | Fewer / 100k | 95% month interval | Omit one month |
|---|---:|---:|---:|---:|
| Natural | Main38 | +7.392 | [+5.429, +8.818] | [+6.773, +7.671] |
| Natural | Main39 | +7.650 | [+5.392, +9.614] | [+6.620, +7.956] |
| Natural | Fixed39 | +2.972 | [+2.049, +3.708] | [+2.685, +3.128] |
| Burst | Main38 | +1.439 | [+1.009, +1.924] | [+1.326, +1.527] |
| Burst | Main39 | +1.439 | [+0.873, +2.068] | [+1.261, +1.564] |
| Burst | Fixed39 | +0.480 | [+0.122, +0.960] | [+0.339, +0.560] |

Four previously inspected orders illustrate why order-level comparisons matter. Times below are release-to-exit seconds on the same order. All four windows are excluded from evaluation.

| Window | Layout | Release | Order | Carry36 | Main38 | Main39 | Fixed39 | Main40 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 974125 | 8 | Natural | 111 | 126 | 126 | 438 | 126 | 126 |
| 974833 | 8 | Burst | 132 | 122 | 122 | 402 | 126 | 126 |
| 972788 | 8 | Burst | 38 | 118 | 118 | 396 | 118 | 134 |
| 972128 | 8 | Burst | 157 | 156 | 140 | 430 | 210 | 264 |

The four-minute threshold captures only the most severe delays. Against Carry36, delays over two minutes rose from 73,096 with Main39 to 100,859 with Main40. Subtracting the counts above four minutes, the number in the interval (120 s, 240 s] rose from 72,638 to 100,742. The lower count at the extreme does not establish that the same orders improved or that all delayed orders benefited.

## Ablations

NoGroup40 removes priority for backlogged pickup slots and their first pending ordinary order. NoSlack40 restores the previous sensitivity to queue length and trip distance and the earlier pickup-distance weights. NoRoute40 restores the previous urgent-overlap and vehicle return weights. NoFast40 disables the optimized scans and the 16-column vectorized matching path while retaining the same decisions. The audit requires all 65 recorded fields of NoFast40 and Main40 to agree on every scenario. Each implementation is timed separately.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | NoGroup40 | +1.041 | +0.253 | +0.023 | +3.170 | +3.734 | +2.629 | -1.093 |
| Burst | NoGroup40 | +1.448 | +0.418 | +0.053 | +4.822 | +6.168 | +5.134 | -1.056 |
| Natural | NoSlack40 | -0.414 | -0.060 | -0.045 | -1.405 | -1.851 | -2.422 | +0.824 |
| Burst | NoSlack40 | -0.482 | -0.018 | +0.015 | -1.497 | -2.117 | -2.566 | +0.023 |
| Natural | NoRoute40 | -0.038 | -0.076 | +0.223 | -0.173 | -0.142 | -0.109 | -0.071 |
| Burst | NoRoute40 | -0.041 | -0.072 | +0.247 | -0.088 | -0.122 | -0.179 | -0.212 |
| Natural | NoFast40 | +0.000 | +0.000 | +0.000 | -0.000 | -0.000 | -0.000 | -0.000 |
| Burst | NoFast40 | +0.000 | +0.000 | +0.000 | -0.000 | -0.000 | -0.000 | -0.000 |

The next counts provide a common reference across ablations. The first two columns are assignment waits for ordinary orders. The final two columns cover exit delays against Carry36 for all orders. Each pair of columns separates the natural and burst patterns.

| Policy | Wait >180 s natural | Wait >180 s burst | Delay >240 s natural | Delay >240 s burst |
|---|---:|---:|---:|---:|
| NoGroup40 | 285,118 | 73,797 | 100 | 28 |
| NoSlack40 | 299,915 | 75,931 | 218 | 29 |
| NoRoute40 | 287,296 | 73,718 | 82 | 34 |
| NoFast40 | 289,644 | 74,592 | 93 | 24 |
| Main40 | 289,644 | 74,592 | 93 | 24 |

Removing pickup grouping worsens throughput, energy and ordinary P95 under both patterns. The slack rule trades some of those gains for protection against extreme delays. Restoring the earlier rule in NoSlack40 raises the count above 240 seconds from 117 to 247 while improving throughput by roughly half a percent. The route adjustment saves about 0.22 to 0.25 seconds on urgent orders at a small energy cost. Each comparison changes one component at a time and leaves interactions with the other components in place.

## Layout and month checks

Each row counts improvements across the eight simulated layouts. The three-way test requires higher throughput and lower energy and urgent latency. Six-way also requires lower ordinary P95, P99 and maximum. The evaluation layouts have different date coverage. The [paired file](paired40.csv) also reports individual layouts and simulated disruption groups.

| Release | Against | Rate | Energy | Urgent | P95 | P99 | Max | Three-way | Six-way |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Burst | Carry36 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Natural | Main38 | 8 | 7 | 8 | 8 | 8 | 7 | 7 | 6 |
| Burst | Main38 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Natural | Main39 | 8 | 5 | 7 | 7 | 6 | 4 | 5 | 4 |
| Burst | Main39 | 8 | 8 | 8 | 8 | 8 | 6 | 8 | 6 |
| Natural | Fixed39 | 8 | 4 | 8 | 8 | 8 | 8 | 4 | 4 |
| Burst | Fixed39 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |

The joint subset requires a date ID above 120 and a layout between 6 and 8, with inspected windows removed. The following table covers its 6,783 natural and 5,478 changed burst cases.

| Release | Against | Rate gain (%) | Wh saved (%) | Urgent | P95 | P99 | Max | Dispatch P99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | +0.674 | +0.157 | +0.777 | +3.633 | +3.116 | +0.088 | +1.380 |
| Burst | Main38 | +0.848 | +0.402 | +0.897 | +3.413 | +3.786 | +1.624 | +1.682 |
| Natural | Main39 | +0.027 | +0.034 | +0.218 | +0.335 | -0.098 | -2.284 | -0.229 |
| Burst | Main39 | +0.425 | +0.278 | +0.275 | +1.860 | +2.105 | +0.251 | -1.221 |
| Natural | Fixed39 | +0.634 | +0.059 | +0.277 | +2.863 | +3.102 | +1.558 | -1.596 |
| Burst | Fixed39 | +0.847 | +0.257 | +0.328 | +3.699 | +4.566 | +2.939 | -1.357 |

We resample calendar months 10,000 times. Each draw selects the observed number of months uniformly with replacement and retains every represented date within each selected month. All policies and performance metrics share the same draws within each subset and release pattern. The table shows 2.5th and 97.5th percentiles by linear interpolation, then three-way wins in each month and after omitting one month at a time.

| Scope | Release | Against | Rate gain (%) | Wh saved (%) | Urgent saved (s) | Month | Omit one |
|---|---:|---:|---:|---:|---:|---:|---:|
| test | Natural | Carry36 | [+2.018, +2.296] | [+0.384, +0.460] | [+2.181, +2.656] | 25/25 | 25/25 |
| test | Burst | Carry36 | [+2.018, +2.205] | [+0.666, +0.716] | [+2.217, +2.487] | 25/25 | 25/25 |
| test | Natural | Main38 | [+1.054, +1.286] | [+0.181, +0.233] | [+0.771, +0.973] | 25/25 | 25/25 |
| test | Burst | Main38 | [+1.066, +1.278] | [+0.393, +0.423] | [+0.819, +0.917] | 25/25 | 25/25 |
| test | Natural | Main39 | [+0.219, +0.386] | [+0.096, +0.131] | [+0.174, +0.295] | 20/25 | 25/25 |
| test | Burst | Main39 | [+0.570, +0.750] | [+0.320, +0.359] | [+0.255, +0.334] | 24/25 | 25/25 |
| test | Natural | Fixed39 | [+0.791, +1.004] | [+0.111, +0.154] | [+0.225, +0.352] | 21/25 | 25/25 |
| test | Burst | Fixed39 | [+1.011, +1.217] | [+0.299, +0.338] | [+0.301, +0.377] | 25/25 | 25/25 |
| joint | Natural | Main38 | [+0.480, +0.845] | [+0.126, +0.185] | [+0.675, +0.877] | 18/20 | 20/20 |
| joint | Burst | Main38 | [+0.659, +0.998] | [+0.363, +0.434] | [+0.841, +0.956] | 17/20 | 20/20 |
| joint | Natural | Main39 | [-0.155, +0.195] | [-0.006, +0.074] | [+0.156, +0.272] | 8/20 | 18/20 |
| joint | Burst | Main39 | [+0.243, +0.567] | [+0.233, +0.315] | [+0.195, +0.354] | 13/20 | 20/20 |
| joint | Natural | Fixed39 | [+0.396, +0.849] | [+0.016, +0.100] | [+0.211, +0.338] | 13/20 | 20/20 |
| joint | Burst | Fixed39 | [+0.627, +1.024] | [+0.207, +0.295] | [+0.264, +0.394] | 16/20 | 20/20 |

The [intervals](stability40.csv) describe sensitivity to the mix of historical months from one retailer. They treat months as exchangeable. The intervals overlap in data and have no multiple comparison adjustment. An interval crossing zero is consistent with either sign. These checks do not account for policy selection or establish field performance at a new warehouse.

Simultaneous average gains in rate, energy and urgent latency over Main39 hold in five of eight layouts for natural releases and all eight for bursts. Under the joint restriction, the natural-release intervals for rate and energy both cross zero. Only eight of those twenty months show improvements in all three metrics. This limits the evidence for transfer under natural demand.

## Computation on the same host

In this build, older controls retain their original implementations. The [shared-kernel comparison](shared.md) gives them the same optimized scans and matching path as Main40. Use that comparison to assess scheduling cost with equal access to the optimizations.

The [timing replay](../clock40.csv.gz) starts with the first window and takes every 127th. The same exclusions leave 291 matched scenarios from 384 raw cases. A warm-up precedes four interleaved single-thread runs per policy. Timing includes model construction, decision logic and plant steps. It excludes initial data loading and final reporting. Each scenario gets one vote using the four-run mean. Positive savings mean a lower total time for Main40.

The last two columns apply the dominance rule to the original six outcomes **and** measured episode time. Both policies use the same cases and machine. Only Carry36 uses simulated review branches. Equal zero branch counts for the other eight controllers do not imply equal elapsed time.

| Against | Main40 (µs) | Reference (µs) | Time saved (%) | Faster / cases | Main40 dominates (%) | Control dominates (%) |
|---|---:|---:|---:|---:|---:|---:|
| Carry36 | 1614.43 | 1963.54 | +17.78 | 267/291 | 34.36 | 0.34 |
| Main38 | 1614.43 | 1718.49 | +6.06 | 239/291 | 23.02 | 1.37 |
| Main39 | 1614.43 | 1726.32 | +6.48 | 234/291 | 16.84 | 1.03 |
| Fixed39 | 1614.43 | 1727.71 | +6.56 | 236/291 | 23.37 | 1.37 |
| NoGroup40 | 1614.43 | 1602.73 | -0.73 | 107/291 | 13.75 | 4.12 |
| NoSlack40 | 1614.43 | 1626.51 | +0.74 | 153/291 | 4.81 | 7.22 |
| NoRoute40 | 1614.43 | 1625.89 | +0.70 | 147/291 | 6.53 | 4.81 |
| NoFast40 | 1614.43 | 1770.33 | +8.81 | 271/291 | 93.13 | 6.87 |

Because Main40 and NoFast40 have identical service and energy results, any strict seven-way difference between them reflects timing alone. Small changes can reflect system noise. The [episode timings](time40.csv) include both release patterns separately. The [dispatch study](../latency/README.md) measures individual ticks, with repeated timings retained.

## Scope and reproduction

Use Python 3.10+ from the project root. Run `python -B v40/analysis/verify40.py` to reproduce the six numerical tables, this report and the SVG. Add `--write` to rebuild them. Run `python -B v40/analysis/test40.py` for synthetic boundary checks.

- The [raw replay](../episodes40.csv.xz) combines 2,958 adapted windows of 192 orders, eight layouts and two release patterns for 47,328 scenarios. Burst releases move ticks 8–51 to 52. After confirming identical results, we exclude 4,536 unchanged bursts. This leaves 42,792 cases.
- Development comprises 6,355 scenarios. It includes date IDs 1–120 on layouts 1–5 and nine previously inspected windows on every layout (974517, 974189, 973785, 974507, 972725, 974125, 974833, 972788 and 972128). The `test` partition retains 20,152 natural and 16,285 burst cases. Date IDs are not chronological, and earlier versions used these transactions.
- The [absolute table](metrics40.csv) computes rate as 19,200 divided by the final exit tick. A tick is two seconds. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 and 192 to obtain Wh per order. Paired fields beginning with `delta_` use Main40 minus reference.
- All four controls must reproduce the 41 shared fields from the [prior replay](../../v39/episodes39.csv.xz). The audit also checks assignment wait bins, peak IDs and delay sums. Run `python -B v40/analysis/verify_orders40.py` to reconstruct 68,688 summaries from 248,832 [selected exit ticks](../case_orders40.csv). This covers 144 raw development scenarios. Those exit times cannot reconstruct individual assignment times.
