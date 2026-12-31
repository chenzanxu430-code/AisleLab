# How long does a dispatch tick take?

Main38 had the **lowest measured P95 and P99** on this host. Its median tick took slightly longer than either control. These are measurements of outer ticks with an assignment, including any review work and the current plant update.

| Policy | Timed calls | P50 (µs) | P95 (µs) | P99 (µs) | Maximum (µs) | Calls > 1 ms |
|---|---:|---:|---:|---:|---:|---:|
| Carry36 | 68,376 | 30.8 | 102.7 | 354.775 | 1,057.2 | 2 |
| Main37 | 68,040 | 32.3 | 98.4 | 371.144 | 1,061.9 | 1 |
| Main38 | 68,088 | 32.6 | 68.9 | 112.700 | 695.2 | 0 |

**Where the difference appears.** Main37 spent simulated branch steps in 625 of its 17,010 dispatch ticks. Those ticks had a P99 of 721.522 µs. Its other ticks had a P99 of 109.422 µs, slightly below Main38. Carry36 used reviews in 662 ticks. Main38 used none. Removing review work coincides with a shorter upper tail, while the routing and station changes also affect the timing. The populations of ticks differ by policy.

## Measurement boundary

- The [original host sample](../clock38.csv.gz) contributes the same 297 evaluation scenarios, including 162 natural and 135 burst releases. Each policy gets a warm-up followed by four interleaved executions in rotated and mirrored policy order. The single-thread build uses GCC 16.2.0, C++17, `-O3 -ffp-contract=off` on an Intel Core i9-13900HX running Windows.
- The steady clock starts just before the potential even-tick decision. It includes the idle and pending scans, capacity check, route and assignment work, all recursive branch simulations, and the entire current plant step with station arbitration. The timer stops after that step if at least one order was issued. Nested calls do not contribute separate samples. The excluded ticks include station work without new assignments. This conservative measurement includes physics and excludes model setup, final reporting scores and file I/O.
- The table pools individual measured calls and uses linear interpolation at zero-based rank `p × (n − 1)`. More dispatches give a scenario more weight. The [summary](latency38.csv) also reports separate release patterns, ticks with review work, ticks without review work (`ordinary`), and percentiles of the per-tick median across the four runs (`median4_`). The median-of-four P99 values were 345.978, 363.578 and 85.190 µs in table order.
- Timing instrumentation, unrelated host activity and operating-system scheduling can move these values, particularly maxima. The 204,504 calls share scenarios and repeat executions. The observed maxima provide no worst-case deadline guarantee. These are native host measurements only.

## Verification

From the repository root, run `python -B v38/latency/check_cycles38.py` with Python 3.10+ and its standard library. It checks the [compressed observations](cycles38.csv.gz), all 32,076 policy fields against the [main replay](../episodes38.csv.gz), assignment counts, review counts and branch-step totals. It then reproduces the summary without a compiler. Each space-separated timing record stores tick, newly assigned orders, charged branch steps and four elapsed nanosecond values, in that order. The instrumented engine also checks terminal states and tick identities against the warm-up.

For a new measurement with a C++17 compiler, choose a fresh output path. The script instruments copies in a temporary directory and leaves project sources unchanged. Fresh latencies will vary.

```sh
python -B v38/latency/measure38.py local-clock38-cycles.csv.gz
python -B v38/latency/check_cycles38.py local-clock38-cycles.csv.gz
```
