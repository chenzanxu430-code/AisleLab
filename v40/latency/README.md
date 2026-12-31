# What does a dispatch cycle cost?

The same 291 evaluation scenarios supply 159 natural and 132 burst releases. The unit below is one outer tick that issued at least one order. Each policy ran once for warm-up and four times in rotated, mirrored order.

| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | 16,743 | 66,972 | 26.10 | 100.40 | 318.26 | 1,114.40 | 4 |
| Main38 | 16,671 | 66,684 | 27.90 | 69.40 | 118.42 | 819.60 | 0 |
| Main39 | 16,695 | 66,780 | 27.90 | 67.60 | 118.82 | 643.50 | 0 |
| Fixed39 | 16,629 | 66,516 | 27.90 | 68.50 | 118.07 | 879.10 | 0 |
| NoGroup40 | 16,629 | 66,516 | 25.40 | 62.60 | 103.90 | 729.90 | 0 |
| NoSlack40 | 16,667 | 66,668 | 26.10 | 62.10 | 104.33 | 697.70 | 0 |
| NoRoute40 | 16,624 | 66,496 | 26.20 | 61.20 | 100.60 | 658.00 | 0 |
| NoFast40 | 16,650 | 66,600 | 29.40 | 69.90 | 122.70 | 914.00 | 0 |
| Main40 | 16,650 | 66,600 | 26.20 | 62.70 | 106.30 | 702.20 | 0 |

Compared with Main38, Main40 changed median time by -6.09%, P95 by -9.65% and P99 by -10.23%. Positive changes mean more time.

Compared with Main39, Main40 changed median time by -6.09%, P95 by -7.25% and P99 by -10.54%. Positive changes mean more time.

Compared with Fixed39, Main40 changed median time by -6.09%, P95 by -8.47% and P99 by -9.97%. Positive changes mean more time.

Compared with NoFast40, Main40 changed median time by -10.88%, P95 by -10.30% and P99 by -13.37%. Positive changes mean more time.

Main40 and NoFast40 issued the same batches at the same ticks. Main40 had a lower four-run median in 11,897 of 16,650 paired ticks with 89 ties. The median paired difference (Main40 minus NoFast40) was -2.7500 µs. NoFast40 disables both the optimized scans and the vectorized 16-column matcher. Their comparison measures the combined cost of both implementation choices.

As a sensitivity check, take the median of the four readings for each dispatch tick, then compute the P99 of those medians. Results in microseconds are Main38 91.33, Main39 87.55, Fixed39 91.72, NoFast40 88.05, Main40 74.28. This suppresses occasional slow calls. Use the raw percentiles above to assess those calls.

The [initial timings](../initial/latency40.csv) predate the new matching path. They used the same sample in a separate run. Host load and code layout can affect every policy between runs. The comparisons above use the current run throughout.

## What the timer includes

The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. It includes capacity, candidate selection, matching, route costs, any branch simulations, station admission and the complete plant update for that tick. The timer stops after this update. Nested simulations contribute to the outer time only. Ticks without assignments and work outside the episode loop are excluded.

The [summary](latency40.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). It also reports percentiles of the four-run medians per tick, release groups and separate ticks with review work or without it (ordinary). Different policies can issue different numbers of batches. The measurements share scenarios and are dependent. The maximum is an observation on this host. It does not certify a deadline.

The C++17 build uses `-O3 -ffp-contract=off -fopenmp`. One worker runs all cases, retaining SIMD directives for the optimized scans. This measurement used GCC 16.2.0 on Windows with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.

For equal access to the fast paths, see the [shared-kernel comparison](shared.md).

## Reproduce

With Python 3.10+ and its standard library, run `python -B v40/latency/check_cycles40.py` from the repository root. It verifies the [archived times](cycles40.csv.gz), 170,235 summary values against [the grid](../episodes40.csv.xz), the exact [timing sample](../clock40.csv.gz), issued orders and review steps. Each space-separated record stores tick, assigned count, branch steps and four nanosecond measurements. The instrumented executable checks final states, assignment times and tick identities against the warm-up.

To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary copies and leaves the project sources untouched. Expect new times.

```sh
python -B v40/latency/measure40.py local-clock40-cycles.csv.gz
python -B v40/latency/check_cycles40.py local-clock40-cycles.csv.gz
```
