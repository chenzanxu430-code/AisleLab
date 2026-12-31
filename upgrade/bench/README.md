# Four policies on the same episode

From the repository root use Python 3.10+ and a C++17 compiler with GCC-style flags. The default is g++ with OpenMP. Use `--serial` for a serial build. The runner writes its temporary translation unit and executable outside the package.

~~~sh
python -B upgrade/bench/run36.py --seeds 972222 974230 974958 --inject --serial
python -B upgrade/bench/run36.py --full --workers 8
python -B upgrade/bench/run36.py --clock --serial --output local-clock.csv.gz
~~~

The first command runs 96 scenarios and injects failures in separate counterfactual executions. The second replays all 94,656 scenarios, comparing the generated rows to [the episode table](episodes36.csv.gz). The last is a new timing sample. Choose a fresh path for any `--output`. Exact numerical text may vary across compilers and standard libraries. The archive uses LF for row endings.

[run36.py](run36.py) imports the V35 input and weight readers. It stages a temporary header from [fast35.cpp](../../benchmark/fast35.cpp), removing a training-only input from the loader and supplying a return statement for the unused renamed CLI. The retained Fixed35 engine provides the baseline. The alternative loop in [engine36.cpp](engine36.cpp) shares its plant updates, candidate construction, scoring and prices. Every forecast is confined to the current scenario. In C++ both the complete physical state and the ordered default plan must agree. In MATLAB the state uniquely determines that plan under the frozen policy. A new event stream, policy update or change in random state would require invalidation.

## Decision accounting

The reference can run two pairs of branches. A cache hit replaces the second default branch and records the remaining simulated steps through fleet return. The next alternative uses that credit only if the new default fits and the checkpoint still matches. Its first step includes the proposed action. A timeout spends the budget and cannot change an order. The engine enforces at most four simulated branches and `actual steps = matched Fixed35 steps − saved + spent`. When the second review accepts a new action, its winning continuation supplies the next checkpoint.

In `--inject` mode the runner perturbs the stored battery by one joule at the second or third comparison in separate runs. The second should fall back to the original two reviews. The third should forgo the extra trial. Neither may alter the matched physical outcome. The normal benchmark remains unchanged.

## Table guide

Each row uses `seed, fleet, layout, pulse` as its key. A seed identifies an input window. Prefixes are `f` for Fixed35, `c` for Cache36, `u` for Free36 and `g` for Carry36.

| Fields | Meaning |
|---|---|
| finish, vehicleJ, facilityJ | Last exit tick and two cumulative energy components in joules |
| rush, p95, p99, maximum | Urgent mean and ordinary P95, P99 and maximum in ticks of two seconds |
| reviews, steps, overrides, eligible, work | Actual comparisons, branch steps, overrides, eligible disagreements and total remaining job counts across simulated branches |
| hits, saved, spent | Forecast hits, steps credited at review two and steps spent at review three |
| attempt, accept, timeout | Extra trial attempted, accepted or interrupted |
| early, late, lateRush, worst, sumLate, sumEarly, same | Per-order differences from Fixed35. Counts, largest additional delay, total losses and gains in ticks, then an all-exits-equal flag |

[clock36.csv.gz](clock36.csv.gz) adds four elapsed nanosecond sums. See [the timing report](../analysis/TIME.md) for the protocol. [The paired analysis](../analysis/README.md) explains denominators, the date weighting and the ablation.
