# Whole-episode timing on a fixed sample

**Cache36 reduced measured C++ time by 3.24% with 32 robots and 4.42% with 128.** Its simulated review step counts fell by 24.24% and 22.99% on the same sample. Only part of a complete warehouse run is spent simulating review branches. Checking and copying cached state also takes time.

Carry36 spent much of the saved work on another proposal. Its average time rose by 0.41 µs at 32 robots and fell by 27.32 µs at 128. At 32 robots the change was close to zero, and even its direction depended on the release pattern.

## Results per episode

Each fleet has 352 matched scenarios after excluding unchanged bursts. Times are microseconds for one complete simulation of 192 tasks, averaged over four executions for each policy and scenario. Changes use the same scenarios under Fixed35. Negative time and step changes indicate savings.

| Robots | Policy | Mean µs | Median µs | Mean paired change µs | Total time change | Faster cases | Branch step change |
|---:|---|---:|---:|---:|---:|---:|---:|
| 32 | Fixed35 | 3,785.88 | 3,770.21 | — | — | — | — |
| 32 | Cache36 | 3,663.22 | 3,658.58 | −122.67 | −3.24% | 241 / 352 | −24.24% |
| 32 | Free36 | 3,777.34 | 3,764.74 | −8.54 | −0.23% | 177 / 352 | −1.02% |
| 32 | Carry36 | 3,786.29 | 3,790.83 | +0.41 | +0.01% | 185 / 352 | −1.02% |
| 128 | Fixed35 | 3,419.91 | 3,396.60 | — | — | — | — |
| 128 | Cache36 | 3,268.78 | 3,214.70 | −151.13 | −4.42% | 254 / 352 | −22.99% |
| 128 | Free36 | 3,364.62 | 3,326.71 | −55.30 | −1.62% | 208 / 352 | −5.32% |
| 128 | Carry36 | 3,392.60 | 3,366.11 | −27.32 | −0.80% | 184 / 352 | −5.32% |

The [full timing table](time36.csv) separates natural releases and changed bursts. At 32 robots Carry36 varied from +0.22% under natural arrivals to −0.25% under bursts. At 128 robots the changes were −1.41% and −0.06%. The evidence supports a reduction in simulated branch work. Carry36's timing advantage is less consistent.

## Timing protocol

1. [run36.py](../bench/run36.py) selects every 127th window starting with the first, sets one OpenMP worker and requests four rounds. The 24 chosen windows span 24 trading dates. Two fleets, eight layouts and both arrival patterns give 768 scenarios. Each of the four policies runs four times per scenario, for 12,288 timed executions.
2. [engine36.cpp](../bench/engine36.cpp) rotates the policy order by scenario index. It reverses that order on alternate rounds and shifts the starting policy by one for the final two rounds. The order is deterministic. There is no dedicated unmeasured warm-up round.
3. A steady clock brackets construction of the policy and the call to `execute()`, including initialization, dispatch, plant updates through fleet return, reviews, and storing the returned result. Compilation, file loading, shared lookup-table setup, final cross-policy comparisons and CSV writing are outside the interval. The measurements cover C++ simulation. They do not measure a single dispatch, MATLAB Online or Simulink execution.
4. The four nanosecond intervals for a policy are summed in one field per scenario. Divide that field by 4,000 to obtain mean microseconds per episode. The archive retains the final round's outcome fields. It does not retain individual round times or outcomes from the other three rounds.

## Reproduce the checks

From the repository root with Python 3.10 or later, run

```sh
python -B upgrade/analysis/time36.py
```

This standard-library script compares all 104 shared fields for every sampled row in [clock36.csv.gz](../bench/clock36.csv.gz) with [episodes36.csv.gz](../bench/episodes36.csv.gz), checks the selection and confirms that the four unchanged burst windows have identical outcomes to their natural versions. It reproduces [time36.csv](time36.csv) from the archived times. Use `--write` to regenerate the table. No simulator execution is required.

## Denominators and limits

- **Active** combines 192 natural scenarios with 160 changed bursts per fleet. **Raw** keeps all 384, including 32 duplicate bursts per fleet. The CSV also gives each arrival pattern separately. These views overlap.
- **Pairing** uses the same window, fleet, layout and arrival pattern. The total time percentage compares sums over those matched scenarios. The paired median uses differences within scenarios. It can differ from subtracting the two policy medians. Each retained scenario has equal weight, so dates with a changed burst contribute both release patterns in the pooled view. The [full outcome analysis](README.md) reports separate date-weighted estimates by release pattern.
- **Limits** include the small systematic sample, shared inputs within a date and one local timing session. Four repeats help average runtime noise within each scenario. They provide no independent estimate of between-machine variation. The median summarizes scenario averages. Tail latency of single executions cannot be recovered from these sums.
