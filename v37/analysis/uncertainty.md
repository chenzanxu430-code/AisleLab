# How much do the averages depend on the months in the replay?

We resampled complete calendar months 10,000 times within each release pattern and evaluation subset. Each cell reports the original day-weighted estimate followed by its **95% bootstrap percentile interval**. Positive values favor the model in all three columns. Energy savings refer to Wh per task. Urgent time saved measures the reduction in mean urgent latency.

The lower endpoint was above zero in 48 of 48 individual comparisons. This is a sensitivity check on averages within the same historical input. A specific order can still arrive later, and a particular shift can lose on all three measures. See the [case index](cases37.csv) for examples of individual losses.

## Outside the development region

Natural releases cover 20,219 scenarios on 484 dates. Changed bursts cover 16,328 scenarios on 473 dates. Each release pattern spans 25 calendar months.

| Release | Model | Reference | Throughput gain (%) | Energy saving (%) | Urgent time saved (s) |
|---|---|---|---:|---:|---:|
| Natural | Main37 | Fixed35 | 0.728 [0.666, 0.790] | 0.138 [0.122, 0.156] | 0.829 [0.668, 1.017] |
| Natural | Main37 | Carry36 | 0.718 [0.656, 0.780] | 0.135 [0.119, 0.153] | 0.829 [0.668, 1.017] |
| Natural | Tight37 | Fixed35 | 0.702 [0.639, 0.765] | 0.134 [0.118, 0.152] | 0.829 [0.668, 1.017] |
| Natural | Tight37 | Carry36 | 0.692 [0.629, 0.754] | 0.130 [0.114, 0.149] | 0.829 [0.668, 1.017] |
| Burst | Main37 | Fixed35 | 0.890 [0.811, 0.970] | 0.261 [0.232, 0.292] | 0.610 [0.512, 0.695] |
| Burst | Main37 | Carry36 | 0.875 [0.796, 0.955] | 0.257 [0.228, 0.288] | 0.610 [0.512, 0.695] |
| Burst | Tight37 | Fixed35 | 0.865 [0.787, 0.942] | 0.257 [0.228, 0.288] | 0.610 [0.511, 0.695] |
| Burst | Tight37 | Carry36 | 0.850 [0.773, 0.928] | 0.253 [0.225, 0.284] | 0.610 [0.511, 0.695] |

## Both date IDs and layouts outside development

Natural releases cover 6,807 scenarios on 366 dates. Changed bursts cover 5,493 scenarios on 355 dates. Each release pattern spans 20 calendar months.

| Release | Model | Reference | Throughput gain (%) | Energy saving (%) | Urgent time saved (s) |
|---|---|---|---:|---:|---:|
| Natural | Main37 | Fixed35 | 0.844 [0.721, 0.955] | 0.166 [0.137, 0.201] | 0.722 [0.584, 0.856] |
| Natural | Main37 | Carry36 | 0.833 [0.710, 0.943] | 0.162 [0.133, 0.198] | 0.722 [0.584, 0.856] |
| Natural | Tight37 | Fixed35 | 0.812 [0.694, 0.922] | 0.162 [0.133, 0.197] | 0.722 [0.583, 0.855] |
| Natural | Tight37 | Carry36 | 0.802 [0.683, 0.911] | 0.158 [0.128, 0.193] | 0.722 [0.583, 0.855] |
| Burst | Main37 | Fixed35 | 0.951 [0.818, 1.081] | 0.321 [0.286, 0.350] | 0.752 [0.599, 0.889] |
| Burst | Main37 | Carry36 | 0.935 [0.803, 1.064] | 0.317 [0.282, 0.346] | 0.752 [0.599, 0.889] |
| Burst | Tight37 | Fixed35 | 0.925 [0.790, 1.056] | 0.316 [0.281, 0.345] | 0.752 [0.599, 0.888] |
| Burst | Tight37 | Carry36 | 0.908 [0.775, 1.040] | 0.312 [0.277, 0.341] | 0.752 [0.599, 0.888] |

The second table is a subset of the first. The development region combines date IDs 1–120 with layouts 1–5. The first table excludes that intersection. The second requires date IDs above 120 and layouts 6–8. Date IDs are not chronological, and earlier project versions used these transaction windows. Tight37 uses the smaller observed branch-step count of the two references as a retrospective budget. The complete [study](README.md) and [timing report](runtime.md) cover the actual computation costs.

## Paired resampling

1. Read [the 128-robot replay](../episodes37.csv.gz) and the [window index](../../data/windows35.csv). Check all 47,328 scenario keys. Remove 4,536 unchanged bursts after testing equality with the matching natural cases. Use the [calendar mapping](../../data/source35.json) to convert date IDs to year and month.
2. For each release pattern and evaluation subset, average outcomes over that date's retained scenarios. Each trading date has equal weight. Divide 19,200 by the last exit tick for throughput. Divide vehicle joules by 0.9, add facility joules, then divide by 3,600 and 192 for Wh per order. Convert mean urgent latency from ticks to seconds.
3. Keep every date within its calendar month. With K observed months, draw K whole months uniformly with replacement. A sampled month contributes all its represented dates once per appearance. Divide the sum of their daily means by the number of date occurrences. Longer months contribute more dates, which preserves the day weighting. All four policies and all outcomes share month draws within a row group. This preserves the pairing of each scenario and co-movement within months.
4. On each draw, compute throughput gain as 100 × (model / reference − 1) and energy saving as 100 × (1 − model / reference), using the resampled day-weighted means. Urgent time saved equals reference minus model in seconds. These percentage changes use a ratio of means. They are not averages of shift-level ratios.
5. Sort the 10,000 estimates of each effect and take the 2.5th and 97.5th percentiles by linear interpolation at zero-based rank p × 9,999. The reported point estimate uses every retained date exactly once. The script checks all 48 original estimates against the [paired results](paired37.csv) to within 1e−8.

## Interpretation and reproduction

The calculation treats observed months as exchangeable sampling blocks. Its 20–25 blocks come from one retailer. Dependence across months, seasonal ordering and rare events outside the sample remain sources of uncertainty. Repeated layouts use the same transaction lines. The intervals are marginal, overlap in data and have no adjustment for multiple comparisons. They do not cover policy re-selection, execution time, simulated physics errors, tail guarantees or deployment in a different warehouse. No controller is fitted or re-executed during resampling.

From the repository root, run `python -B v37/analysis/uncertainty37.py` with Python 3.10+ and its standard library. The default checks the [interval CSV](intervals37.csv) and this report. Add `--write` to rebuild both outputs. The CSV records the random seed for each group, sample size and values to eight decimals. The script also tests unequal month sizes and paired differences on synthetic data.
