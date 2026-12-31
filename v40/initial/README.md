# First implementation before vector matching

This is a historical measurement. It used contiguous scans from 20 idle robots and the scalar matching solver. The [archived adapter](run40.py) belongs one level higher. To reproduce that build, use a disposable copy of the full project and replace its v40/run40.py with this one. Use the normal timing commands in that copy. Compare controllers within each run. Absolute times across sessions are sensitive to system load. See the [current implementation](../latency/README.md) and [shared optimization study](../latency/shared.md).

The same 291 evaluation scenarios supply 159 natural and 132 burst releases. The unit below is one outer tick that issued at least one order. Each policy ran once for warm-up and four times in rotated, mirrored order.

| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | 16,743 | 66,972 | 21.40 | 64.14 | 267.63 | 1,216.20 | 2 |
| Main38 | 16,671 | 66,684 | 23.10 | 45.80 | 77.02 | 511.90 | 0 |
| Main39 | 16,695 | 66,780 | 23.10 | 46.00 | 73.14 | 726.30 | 0 |
| Fixed39 | 16,629 | 66,516 | 23.30 | 46.80 | 77.89 | 613.80 | 0 |
| NoGroup40 | 16,629 | 66,516 | 23.60 | 45.80 | 73.90 | 704.90 | 0 |
| NoSlack40 | 16,667 | 66,668 | 24.90 | 45.70 | 75.00 | 580.00 | 0 |
| NoRoute40 | 16,624 | 66,496 | 25.10 | 47.02 | 76.61 | 601.00 | 0 |
| NoFast40 | 16,650 | 66,600 | 24.90 | 47.20 | 75.60 | 560.20 | 0 |
| Main40 | 16,650 | 66,600 | 25.10 | 46.50 | 77.70 | 522.70 | 0 |

Compared with Main39, Main40 changed median time by +8.66%, P95 by +1.09% and P99 by +6.23%. Positive changes mean more time.

Compared with Fixed39, Main40 changed median time by +7.73%, P95 by -0.64% and P99 by -0.23%. Positive changes mean more time.

Compared with NoFast40, Main40 changed median time by +0.80%, P95 by -1.48% and P99 by +2.78%. Positive changes mean more time.

Main40 and NoFast40 issued the same batches at the same ticks. Main40 had a lower four-run median in 6,916 of 16,650 paired ticks with 319 ties. The median paired difference was 0.2000 µs. The fixed release schedules and decisions make this the direct implementation comparison.

## What the timer includes

The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. It includes capacity, candidate selection, matching, route costs, any branch simulations, station admission and the complete plant update for that tick. The timer stops after this update. Nested simulations contribute to the outer time only. Ticks without assignments and work outside the episode loop are excluded.

The [summary](latency40.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). It also reports percentiles of the four-run medians per tick, release groups and separate ticks with review work or without it (ordinary). Different policies can issue different numbers of batches. The measurements share scenarios and are dependent. The maximum is an observation on this host. It does not certify a deadline.

The C++17 build uses `-O3 -ffp-contract=off -fopenmp`. One worker runs all cases, retaining SIMD directives for the optimized scans. This measurement used GCC 16.2.0 on Windows with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.

## Reproduce

With Python 3.10+ and its standard library, run `python -B v40/latency/check_cycles40.py v40/initial/cycles40.csv.gz` from the repository root. It verifies the [archived times](cycles40.csv.gz), 170,235 summary values against [the grid](../episodes40.csv.xz), the same sample keys as the [original recording](clock40.csv.gz), issued orders and review steps. Each space-separated record stores tick, assigned count, branch steps and four nanosecond measurements. The instrumented executable checks final states, assignment times and tick identities against the warm-up.

To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary copies and leaves the project sources untouched. Expect new times.

```sh
python -B v40/latency/measure40.py local-clock40-cycles.csv.gz
python -B v40/latency/check_cycles40.py local-clock40-cycles.csv.gz
```
