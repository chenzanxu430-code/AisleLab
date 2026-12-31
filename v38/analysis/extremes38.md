# Why can an order still lose five minutes?

We located the largest Main38 delay against each baseline under each arrival pattern in the 36,531 evaluation scenarios. This is a post-evaluation diagnostic. The comparison uses the same order within each pair. Ties retain the largest window and layout IDs, then the first order indicated by the benchmark. These examples were inspected after freezing the policy.

| Reference | Release | Window | Layout | Order | Extra before dispatch | Extra from dispatch to pack queue | Extra in pack queue | Extra to exit |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Carry36 | Natural | 974189 | 5 | 93 | 232 s | 10 s | 78 s | 320 s |
| Carry36 | Burst | 974507 | 5 | 42 | 196 s | 82 s | 28 s | 306 s |
| Main37 | Natural | 973785 | 5 | 133 | 216 s | 64 s | 32 s | 312 s |
| Main37 | Burst | 972725 | 1 | 139 | 228 s | 32 s | 34 s | 294 s |

All four were ordinary orders. The largest share of the difference occurred **before dispatch**. The second interval includes pickup, travel, inspection and any associated waits. Packing service and conveyor time were unchanged within each pair.

For example, in window 974189 the same order arrives at 6 seconds and is dispatched at 28 s by Carry36 versus 260 s by Main38. The pack queue costs a further 78 s. In contrast, [the original failure](../README.md) involved identical dispatch times and a large change at one station. A queue rule alone cannot recover a lost early dispatch. A useful next test would compare reservation of a place in the candidate pool for old jobs against the cost of losing a short trip. That change is untested.

## Check the four examples

The [stage table](extremes38.csv) records two-second ticks for six policies from the MATLAB functions run with GNU Octave 11.3. The dispatch field is named `tick`. The four maximum delays match the full grid. We also checked all 24 selected exits against a fresh C++ replay. These diagnostic runs are separate from the four Simulink models.

~~~sh
python -B v38/analysis/check_extremes38.py
python -B v38/run38.py --seeds 974189 974507 973785 972725 --orders local-orders38-extremes.csv
python -B v38/analysis/check_extremes38.py --ledger local-orders38-extremes.csv
~~~

For the first window, use the following commands in MATLAB at the project root. Change the window, layout, burst flag, order and method to inspect other rows.

~~~matlab
addpath('v38/matlab','demo')
r = case38(128,974189,5,false,'Main38');
history = trace35(r);
disp(history.jobs(93))
~~~
