# V40 · Dispatch, shared pickups and individual delays

Open [Replay40.html](Replay40.html) locally to inspect recorded states and the [six saved models](host). Use the [project README](../README.md) for the MATLAB entry point. The [native trace guide](matlab/README.md) includes a forced-assignment experiment. One tick is two seconds. An exit delay compares conveyor exit on the same order under two controllers. An order's absolute latency instead starts at its release.

## Decision procedure

1. Every other tick, consider visible unassigned orders. Keep the physical model, network coefficients, resource constraints, station escalation and 16-order, four-immediate-assignment limits. The controller uses current information. Earlier windows, archived exits and baseline decisions are unavailable to the dispatcher.
2. For ordinary orders use an age threshold in ticks of `50 − floor((min(count,80) + span) / 10)`. Here count is the visible backlog and span is predicted downstream travel and service. The previous sensitivity was four times the capped count and five times the span inside the division. Excess age influences initial pricing, refill and immediate assignment. A threshold changes a price. It cannot guarantee an assignment by that tick.
3. Change the early pickup weight from −150 to +240 when more than 96 orders remain to assign. Add −200 times the pickup distance when at most 48 jobs are pending. These terms combine with the retained load and stage adjustments. Read the complete integer formula in [protection40.hpp](protection40.hpp) and its [integration](run40.py).
4. With at most 108 unassigned orders, count **ordinary, visible** orders at each pickup. For a count of at least two, add 2,000 times the smaller of five or the count minus one to the bid of every member. The first pending member in the original scan receives a further 13,500. This changes ordering only. Each robot still takes one order, and IDs remain distinct. The common pickup is a simulated location. The two items need not be the same product.
5. Keep the V39 matching machinery and change two route coefficients. The overlap penalty increases from 250 to 570 and the urgent return adjustment falls from 135 to 15. All policies share the same upper limit of four review branches and 800 simulated steps per shift. Only Carry36 uses simulated review. This is a work limit, not a wall-clock deadline.

Parameters were explored on development windows and known failures before the full comparison. The earlier network remained frozen. Main40 was retained for the reported comparison, including the negative results. The [group-weight experiment](balance/README.md) is a later exploratory analysis of the moderate-delay increase. It does not redefine the primary controller or serve as a fresh test set.

## What the removals reveal

The [full comparison](analysis/README.md) and [date-weighted table](analysis/metrics40.csv) report each variant. The same 2,958 windows are run on eight layouts with natural and burst arrivals. Of 47,328 combinations, 4,536 are duplicate bursts and 6,355 belong to development. The remaining 36,437 scenarios cover 6,995,904 order instances. Multiple layouts and releases reuse transaction lines. The sample is not a count of independent customers. See [uncertainty by month](analysis/stability40.csv).

| Variant | Single change from Main40 | What happens |
|---|---|---|
| NoGroup40 | Remove both pickup bonuses | Over two minutes late drops from 100,859 to 57,486 relative to Carry36. Over four minutes rises from 117 to 128. Ordinary P99 increases by 3.734 s and 6.168 s for natural and burst arrivals. |
| NoSlack40 | Restore previous threshold sensitivity and pickup pricing | Higher throughput and lower ordinary P99, but 247 orders exceed four minutes relative to Carry36. |
| NoRoute40 | Restore previous route weights | Mean urgent latency rises by 0.223 s and 0.247 s. Energy falls and one fewer order exceeds four minutes. |
| NoFast40 | Disable the optimized scans and matching | Identical outcomes in all 65 recorded policy fields on every scenario. Only computation changes. |

Removing one bundle at a time cannot isolate each coefficient. These effects should not be added. A small reduction in a mean or a high percentile can coexist with a large loss on a particular order. Under natural releases the mean of ordinary maxima rises 0.902 s relative to Main39. The P99 of waiting just for assignment rises 0.107 s and 0.811 s for natural and burst arrivals. [Original order IDs](transfer/README.md) show how often new threshold crossings accompany resolved ones. [Selected traces](matlab/README.md) are development diagnostics.

## Separating policy and implementation

The [first build](initial/README.md) turned on dense scans with 20 idle robots and retained scalar matching. Its dispatch P99 was 2.78% higher than NoFast40 in that run. The current code waits for 52 idle robots, requires at least 12 pending items for the batched bid scan and uses an [exact vectorized shortest augmenting path](matching40.hpp) on eligible 16-column problems. The optimized solver uses two eight-column integer vectors, tests the CPU and cost range, and retains the scalar free-column tie rule. Other widths, large costs and unsupported CPUs use the scalar solver. Square and rectangular reductions differ. The same minimum cost alone would be insufficient proof of the same assignment.

| Single-thread C++ test | Main38 | Main39 | Fixed39 | NoFast40 | Main40 |
|---|---:|---:|---:|---:|---:|
| [Original controls, dispatch P99 in microseconds](latency/README.md) | 118.42 | 118.82 | 118.07 | 122.70 | 106.30 |
| [Shared optimizations, dispatch P99 in microseconds](latency/shared.md) | 98.70 | 102.50 | 101.39 | 117.60 | 104.30 |
| [Shared optimizations, mean shift in microseconds](analysis/shared.md) | 1689.55 | 1692.66 | 1699.21 | 1919.93 | 1741.85 |

A dispatch sample is an **active outer tick**, including plant advancement, station arbitration and up to four issued orders. Whole shifts and ticks were timed separately. Each run uses 291 matched evaluation scenarios, a warm-up and four measured repetitions in interleaved order. Compare policies within a measurement session. Hardware, clock frequency and background load vary. With shared optimizations, Main40 is faster than its own scalar implementation at P99 by 11.31%, but slower than Main39 by 1.76%. Two of 66,600 measured Main40 active ticks exceed one millisecond. These are observations on one host. They do not bound real-time execution on a robot or measure MATLAB latency.

## Reproduction

Run from the AisleLab root. MATLAB and Simulink are required for a new feedback run. The following checks read saved artifacts with the Python 3.10+ standard library. They do not invoke Simulink.

~~~sh
python -B tests/check_entry.py
python -B v40/check40.py
python -B v40/build_replay40.py
python -B v40/analysis/test40.py
python -B v40/analysis/verify40.py
python -B v40/analysis/verify_orders40.py
python -B v40/analysis/verify_shared40.py
python -B v40/transfer/transfer40.py
python -B v40/latency/check_cycles40.py
python -B v40/latency/check_cycles40.py --shared
~~~

For a fresh C++ run, use GCC with C++17 and OpenMP. The scripts build in temporary directories. The first command checks 96,256 matrices including wide costs, signs and ties. The second runs the diagnostic scenarios. The third regenerates the full 425,952 policy runs and compares them with the [compressed numeric archive](episodes40.csv.xz). The optional full order ledger is about 486 MB. Use fresh paths for outputs.

~~~sh
python -B v40/verify_match40.py
python -B v40/run40.py
python -B v40/run40.py --full --workers 8 --orders local-ledger40.csv
python -B v40/transfer/transfer40.py --ledger local-ledger40.csv --out local-results40-crossings.csv.gz
python -B v40/run40.py --clock --output local-clock40.csv.gz
python -B v40/run40.py --clock --shared --output local-clock40-shared.csv.gz
python -B v40/latency/measure40.py --shared local-clock40-cycles.csv.gz
python -B v40/latency/check_cycles40.py --shared local-clock40-cycles.csv.gz
~~~

The two full exit ledgers before and after the solver change matched byte for byte. Both timed builds matched all 585 policy fields for each of 384 raw timing scenarios. The [cycle measurements](latency/shared.md) also compare active ticks, batch sizes and review work across builds. Rebuilding a timing file will yield new elapsed times.
