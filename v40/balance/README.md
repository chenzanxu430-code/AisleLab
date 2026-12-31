# How much priority should a shared pickup receive?

This is a **post hoc C++ sensitivity experiment**. The evaluation outcomes were already visible when the five prices were chosen. No model was retrained, no production policy was replaced and none of these results constitutes a new blind test. The archived MATLAB and Simulink demonstrations remain unchanged.

## What changes

The only altered line multiplies the complete shared-pickup bonus by a quarter count from zero to four. It acts when at most 108 orders remain unassigned and at least two visible ordinary orders share a location. The unscaled bonus adds 2000 units for each additional order up to five increments, plus 13500 for the first eligible line at that location. Both components divide exactly by four. The new value contributes to the initial bid and the refill ranking exactly as in Main40. Robot count, release pattern, matching, dispatch target, station weights and queue rules are fixed. There are no simulated branches.

The C++ driver ran 36,437 evaluation scenarios at each of five scales, for **182,185 complete episodes**. This includes 109,311 intermediate runs. At 0% and 100% every individual exit matched NoGroup40 and Main40, respectively, in the full original ledger. The total endpoint check covers 13,991,808 order instances. No order IDs were exchanged.

## Original-order risk

For each cutoff, an order crosses if its exit is strictly more than that many seconds later than Carry36 on the same window, layout, release pattern and original line. Resolved lines crossed under Main39 only, persistent lines crossed under both and new lines crossed under the tested scale only. The final column counts scenarios with at least one resolved and one new line at the same cutoff. Counts include all 6,995,904 evaluation line instances per setting.

| Cutoff (s) | Group weight | Total | Resolved | Persistent | New | Scenarios with both |
|---:|---|---:|---:|---:|---:|---:|
| 120 | Main39 reference | 73,096 | 0 | 73,096 | 0 | 0 |
| 120 | 0% · NoGroup40 | 57,486 | 57,458 | 15,638 | 41,848 | 15,910 |
| 120 | 25% | 74,760 | 56,058 | 17,038 | 57,722 | 19,005 |
| 120 | 50% | 88,305 | 56,412 | 16,684 | 71,621 | 20,574 |
| 120 | 75% | 96,521 | 57,004 | 16,092 | 80,429 | 21,371 |
| 120 | 100% · Main40 | 100,859 | 57,161 | 15,935 | 84,924 | 21,738 |
| 240 | Main39 reference | 458 | 0 | 458 | 0 | 0 |
| 240 | 0% · NoGroup40 | 128 | 434 | 24 | 104 | 7 |
| 240 | 25% | 140 | 437 | 21 | 119 | 10 |
| 240 | 50% | 135 | 441 | 17 | 118 | 6 |
| 240 | 75% | 128 | 442 | 16 | 112 | 3 |
| 240 | 100% · Main40 | 117 | 439 | 19 | 98 | 2 |

## Service results

Each date contributes equally. For each setting we first average the included scenarios within a date and then average those date means. The table pools natural releases and changed bursts before that calculation. The script also prints each release type separately, matching the weighting of the main report. Rate is orders per 100 two-second ticks. Energy is watt-hours per order. Urgent delay is a mean, and the ordinary percentiles use the nearest rank within each scenario. All delays run from release to conveyor exit.

| Group weight | Rate | Wh/order | Urgent (s) | P95 (s) | P99 (s) |
|---|---:|---:|---:|---:|---:|
| Main39 reference | 92.6663 | 7.8645 | 133.003 | 308.524 | 332.078 |
| 0% · NoGroup40 | 91.9756 | 7.8733 | 132.784 | 311.153 | 335.090 |
| 25% | 92.4938 | 7.8551 | 132.778 | 309.040 | 332.786 |
| 50% | 92.8160 | 7.8470 | 132.765 | 307.834 | 331.376 |
| 75% | 92.9806 | 7.8460 | 132.746 | 307.332 | 330.612 |
| 100% · Main40 | 93.0999 | 7.8474 | 132.747 | 307.213 | 330.220 |

At 25% the two-minute count falls by 26,099 relative to full strength. Newly affected lines compared with Main39 fall from 84,924 to 57,722. However, there are 23 more four-minute crossings than under full strength. Throughput drops by 0.606 orders per 100 ticks, and ordinary P99 increases by 2.566 seconds.

The 25% setting also illustrates a release-pattern difference. Compared with Main39, it removes 1,587 two-minute crossings on natural releases but adds 3,251 in bursts, a net increase of 1,664. Only the 0% endpoint goes below Main39's pooled two-minute count. Its throughput is lower and its ordinary P95 and P99 are higher. This sweep does not establish a single preferred weight.

The [full summary](summary40.csv) includes all 484 pooled dates and separate natural and burst values. The first column uses 0 for natural releases and 1 for changed bursts. The reference rows show Main39 compared with itself. A crossing present there is persistent by definition.

## Reproduce

Use the AisleLab directory as the current directory. The default command requires Python 3.10 or later with its standard library.

~~~sh
python -B v40/balance/balance.py
~~~

The checker reads the [compressed scenario records](scales40.csv.gz), [original-ID crossings](../transfer/crossings40.csv.gz), [paired grid](../episodes40.csv.xz), the original scenario inputs and the [published date means](../analysis/metrics40.csv). It validates 0% and 100% statistics and crossing sets, nested cutoffs, scenario coverage and date weighting. It recomputes the transitions from the masks. Each 48-digit hexadecimal mask encodes 192 ordered bits, with line 1 in the least significant bit and line 192 in the most significant bit. A set bit marks an exit delay beyond the named cutoff. The other stored fields are final exit tick, vehicle joules, facility joules, total urgent latency in ticks and ordinary P95 and P99 ticks. The energy calculation includes 90% charging efficiency.

For a fresh replay, install a C++17 compiler with OpenMP and run these commands with fresh output paths. The full ledger is a large local intermediate. If it already exists, skip the first command.

~~~sh
python -B v40/run40.py --full --orders ledger.csv --workers 8
python -B v40/balance/balance.py --ledger ledger.csv --out fresh_scales.csv.gz --workers 8
~~~

The script calls the official [V40 source generator](../run40.py) in a temporary directory and builds [the sensitivity driver](balance.cpp) against that copy. The engine uses the existing Main40 dispatch function with the bonus multiplier added. The original ledger supplies reference exit clocks and checks the endpoints. Only the compact scenario table is archived here. Rerunning the intermediate dispatches requires the C++ step.
