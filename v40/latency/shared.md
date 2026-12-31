# Dispatch cycles with shared kernels

Every policy except NoFast40 can use the optimized scans and the exact 16-column vectorized matching path under the same conditions. The audit compares the dispatch ticks, batch sizes and review work against the [primary run](README.md). The same 291 evaluation scenarios supply 159 natural and 132 burst releases. The unit below is one outer tick that issued at least one order. Each policy ran once for warm-up and four times in rotated, mirrored order.

| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | 16,743 | 66,972 | 22.00 | 86.20 | 306.16 | 1,640.40 | 8 |
| Main38 | 16,671 | 66,684 | 23.70 | 58.00 | 98.70 | 1,067.30 | 1 |
| Main39 | 16,695 | 66,780 | 23.60 | 59.00 | 102.50 | 1,202.20 | 2 |
| Fixed39 | 16,629 | 66,516 | 23.60 | 58.30 | 101.39 | 770.80 | 0 |
| NoGroup40 | 16,629 | 66,516 | 23.70 | 59.83 | 101.40 | 894.20 | 0 |
| NoSlack40 | 16,667 | 66,668 | 24.60 | 60.30 | 99.63 | 1,153.80 | 1 |
| NoRoute40 | 16,624 | 66,496 | 24.70 | 60.70 | 103.20 | 1,505.00 | 2 |
| NoFast40 | 16,650 | 66,600 | 27.80 | 69.00 | 117.60 | 1,290.10 | 3 |
| Main40 | 16,650 | 66,600 | 24.80 | 60.60 | 104.30 | 1,383.60 | 2 |

Compared with Main38, Main40 changed median time by +4.64%, P95 by +4.48% and P99 by +5.67%. Positive changes mean more time.

Compared with Main39, Main40 changed median time by +5.08%, P95 by +2.71% and P99 by +1.76%. Positive changes mean more time.

Compared with Fixed39, Main40 changed median time by +5.08%, P95 by +3.95% and P99 by +2.88%. Positive changes mean more time.

Compared with NoFast40, Main40 changed median time by -10.79%, P95 by -12.17% and P99 by -11.31%. Positive changes mean more time.

Main40 and NoFast40 issued the same batches at the same ticks. Main40 had a lower four-run median in 11,525 of 16,650 paired ticks with 80 ties. The median paired difference (Main40 minus NoFast40) was -2.5500 µs. NoFast40 disables both the optimized scans and the vectorized 16-column matcher. Their comparison measures the combined cost of both implementation choices.

As a sensitivity check, take the median of the four readings for each dispatch tick, then compute the P99 of those medians. Results in microseconds are Main38 64.52, Main39 65.30, Fixed39 65.54, NoFast40 74.18, Main40 69.23. This suppresses occasional slow calls. Use the raw percentiles above to assess those calls.

The [initial timings](../initial/latency40.csv) predate the new matching path. They used the same sample in a separate run. Host load and code layout can affect every policy between runs. The comparisons above use the current run throughout.

## What the timer includes

The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. It includes capacity, candidate selection, matching, route costs, any branch simulations, station admission and the complete plant update for that tick. The timer stops after this update. Nested simulations contribute to the outer time only. Ticks without assignments and work outside the episode loop are excluded.

The [summary](shared_latency40.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). It also reports percentiles of the four-run medians per tick, release groups and separate ticks with review work or without it (ordinary). Different policies can issue different numbers of batches. The measurements share scenarios and are dependent. The maximum is an observation on this host. It does not certify a deadline.

The C++17 build uses `-O3 -ffp-contract=off -fopenmp`. One worker runs all cases, retaining SIMD directives for the optimized scans. This measurement used GCC 16.2.0 on Windows with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.

## Reproduce

With Python 3.10+ and its standard library, run `python -B v40/latency/check_cycles40.py --shared` from the repository root. It verifies the [archived times](shared_cycles40.csv.gz), 170,235 summary values against [the grid](../episodes40.csv.xz), the exact [timing sample](../shared/clock40.csv.gz), issued orders and review steps. Each space-separated record stores tick, assigned count, branch steps and four nanosecond measurements. The instrumented executable checks final states, assignment times and tick identities against the warm-up.

To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary copies and leaves the project sources untouched. Expect new times.

```sh
python -B v40/latency/measure40.py --shared local-clock40-cycles.csv.gz
python -B v40/latency/check_cycles40.py --shared local-clock40-cycles.csv.gz
```
