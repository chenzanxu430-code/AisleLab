# What does a dispatch cycle cost?

The same 297 evaluation scenarios supply 162 natural and 135 burst releases. The unit below is one outer tick that issued at least one order. Each policy ran once for warm-up and four times in rotated, mirrored order.

| Policy | Dispatch ticks | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Max (µs) | Calls over 1 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | 17,094 | 68,376 | 31.10 | 109.10 | 323.10 | 1,349.70 | 1 |
| Main37 | 17,010 | 68,040 | 32.50 | 110.90 | 336.28 | 1,013.50 | 1 |
| Main38 | 17,022 | 68,088 | 32.60 | 80.40 | 126.41 | 460.00 | 0 |
| Fixed38 | 17,014 | 68,056 | 32.50 | 81.20 | 127.20 | 549.50 | 0 |
| Main39 | 17,051 | 68,204 | 32.70 | 83.70 | 132.00 | 534.60 | 0 |

Compared with Main38, Main39 changed median time by +0.31%, P95 by +4.10% and P99 by +4.42%. Positive changes mean more time.

Compared with Fixed38, Main39 changed median time by +0.62%, P95 by +3.08% and P99 by +3.77%. Positive changes mean more time.

## What the timer includes

The steady clock starts before checking idle robots and pending orders on a potential dispatch tick. It includes capacity, candidate selection, matching, route costs, any branch simulations, station admission and the complete plant update for that tick. The timer stops after this update. Nested simulations contribute to the outer time only. Ticks without assignments and work outside the episode loop are excluded.

The [summary](latency39.csv) pools individual calls and interpolates at zero-based rank p × (n − 1). It also reports percentiles of the four-run medians per tick, release groups and separate ticks with review work or without it (ordinary). Different policies can issue different numbers of batches. The measurements share scenarios and are dependent. The maximum is an observation on this host. It does not certify a deadline.

This single-threaded C++17 build used GCC 16.2.0 with `-O3 -ffp-contract=off` on Windows with an Intel Core i9-13900HX. Instrumentation, system load and CPU scheduling affect the readings.

## Reproduce

With Python 3.10+ and its standard library, run `python -B v39/latency/check_cycles39.py` from the repository root. It verifies the [archived times](cycles39.csv.gz), 96,525 summary values against [the grid](../episodes39.csv.xz), the exact [timing sample](../clock39.csv.gz), issued orders and review steps. Each space-separated record stores tick, assigned count, branch steps and four nanosecond measurements. The instrumented executable checks final states, assignment times and tick identities against the warm-up.

To time a new host, use a fresh path and a C++17 compiler. The script instruments temporary copies and leaves the project sources untouched. Expect new times.

```sh
python -B v39/latency/measure39.py local-clock39-cycles.csv.gz
python -B v39/latency/check_cycles39.py local-clock39-cycles.csv.gz
```
