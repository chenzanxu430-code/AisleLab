# What happens when the controls use the same optimized code?

Main40 time savings against Main39 changed from **+6.48%** with the original Main39 implementation to **-2.91%** with shared kernels. Against its own scalar ablation, Main40 saved **+9.28%** in the shared build. These comparisons distinguish the implementation benefit from the cost of the additional scheduling rules.

The [shared build](../shared/clock40.csv.gz) offers the same optimized scans and exact 16-column vectorized matching path to Main40 and all controls. Only NoFast40 deliberately disables them. The comparison holds scheduling rules fixed for each policy. The audit requires every one of the 384 raw cases to reproduce all 585 recorded policy fields in both builds and the original replay.

This table covers 291 evaluation scenarios after exclusions. Each controller runs once for warm-up and four times in interleaved order on a single thread. Times include simulation and scheduling. Each scenario contributes its mean time over the four runs. A positive saving means less total time for Main40 within the shared build.

| Reference | Main40 (µs) | Reference (µs) | Time saved (%) | Main40 faster | Main40 dominates | Control dominates |
|---|---:|---:|---:|---:|---:|---:|
| Carry36 | 1741.85 | 1983.24 | +12.17 | 228 | 82 | 2 |
| Main38 | 1741.85 | 1689.55 | -3.10 | 105 | 37 | 5 |
| Main39 | 1741.85 | 1692.66 | -2.91 | 110 | 26 | 13 |
| Fixed39 | 1741.85 | 1699.21 | -2.51 | 111 | 30 | 9 |
| NoGroup40 | 1741.85 | 1725.32 | -0.96 | 125 | 49 | 9 |
| NoSlack40 | 1741.85 | 1749.85 | +0.46 | 146 | 8 | 22 |
| NoRoute40 | 1741.85 | 1752.93 | +0.63 | 142 | 18 | 9 |
| NoFast40 | 1741.85 | 1919.93 | +9.28 | 246 | 246 | 45 |

Dominance counts a scenario if one policy improves at least one outcome without losing on any of seven outcomes. These are throughput, energy per order, urgent mean, ordinary P95, P99, maximum and episode time. Identical service outcomes leave only timing in the comparison with NoFast40.

### Runtime by release pattern

| Reference | Natural saving (%) | Burst saving (%) |
|---|---:|---:|
| Carry36 | +10.10 | +14.63 |
| Main38 | -2.22 | -4.22 |
| Main39 | -2.69 | -3.18 |
| Fixed39 | -2.06 | -3.07 |
| NoGroup40 | +1.34 | -4.00 |
| NoSlack40 | +1.94 | -1.47 |
| NoRoute40 | +1.05 | +0.10 |
| NoFast40 | +9.16 | +9.42 |

The [full comparison](shared_time40.csv) splits natural and burst releases into 159 and 132 scenarios. The [dispatch measurements](../latency/shared.md) cover individual ticks with assigned orders. The [primary comparison](README.md) uses a separate timing run. Differences between runs may reflect load and compiler layout. Report within-run comparisons for each configuration. The measured sample contains 24 windows before exclusions and does not establish deadlines on other hardware.

Verify from the project root with `python -B v40/analysis/verify_shared40.py`. Add `--write` to regenerate the shared table and this page. The primary timing table must already agree with the primary timing replay.
