# Which original orders cross the delay limits?

Compared with Main39, Main40 reduces the count of orders more than four minutes behind Carry36 from **458 to 117**. Of the original 458, 439 leave this category and 19 remain. A further 98 enter it. At a two-minute threshold the count increases from **73,096 to 100,859**. The smaller extreme tail coexists with more moderate delays.

## How to read the counts

The unit is one original line in one scenario, keyed by window, layout, release pattern and line ID. Two lines using the same pickup location retain separate identities. Each order has the same release under every controller within a scenario. A crossing means its conveyor exit is strictly more than 120 or 240 seconds later than the **same order under Carry36**. A 60-tick difference equals 120 seconds and does not cross that cutoff.

For each comparison, the reference provides the original crossing set and Main40 provides the new set. Resolved orders leave the set, persistent orders stay in it and new orders enter it. A resolved order may still be slower than Carry36. The final column counts scenarios containing both a resolution and an addition, even when the total changes. This is evidence of changing exposure within a scenario. It cannot identify a causal exchange between two orders.

| Cutoff (s) | Reference | Original | Resolved | Persistent | New | Main40 | Scenarios with both |
|---:|---|---:|---:|---:|---:|---:|---:|
| 240 | Main39 | 458 | 439 | 19 | 98 | 117 | 2 |
| 240 | Fixed39 | 247 | 232 | 15 | 102 | 117 | 5 |
| 240 | Main38 | 448 | 436 | 12 | 105 | 117 | 3 |
| 240 | NoGroup40 | 128 | 100 | 28 | 89 | 117 | 3 |
| 240 | NoSlack40 | 247 | 224 | 23 | 94 | 117 | 1 |
| 240 | NoRoute40 | 116 | 59 | 57 | 60 | 117 | 0 |
| 120 | Main39 | 73,096 | 57,161 | 15,935 | 84,924 | 100,859 | 21,738 |
| 120 | Fixed39 | 58,137 | 44,742 | 13,395 | 87,464 | 100,859 | 19,623 |
| 120 | Main38 | 67,932 | 52,250 | 15,682 | 85,177 | 100,859 | 21,155 |
| 120 | NoGroup40 | 57,486 | 32,495 | 24,991 | 75,868 | 100,859 | 15,824 |
| 120 | NoSlack40 | 102,837 | 63,503 | 39,334 | 61,525 | 100,859 | 20,333 |
| 120 | NoRoute40 | 100,141 | 36,267 | 63,874 | 36,985 | 100,859 | 13,879 |

At 120 seconds, 21,738 scenarios contain both changes relative to Main39. In 5,249 of these, the number of crossings stays the same while the affected IDs change. At 240 seconds both such scenarios preserve the count. The routing change also has a tradeoff. NoRoute40 has 116 crossings above 240 seconds, one fewer than Main40. The C++ fast path has identical exits to Main40 and is omitted from the table.

The evaluation includes 20,152 natural scenarios and 16,285 changed bursts under the split in [audit40.py](../analysis/audit40.py). All nine inspected windows are excluded, along with day 120 or earlier on layouts 1–5. Unchanged burst duplicates are omitted. These are 6,995,904 line instances across 36,437 scenarios. Each instance contributes one count. These totals do not use calendar weights.

## What happened to the other orders?

The selected demonstrations below are **outside the evaluation set**. For this table each difference is Main40 exit minus Main39 exit on the same line in seconds. The focal column sums the listed orders. Counts, time saved, time lost, net change and worst delay in the middle columns cover all remaining lines, including shifts below either cutoff. Positive net values mean more cumulative waiting through exit. The final column includes all 192 lines.

| Window, layout, release | Focal lines | Focal Δ | Others earlier / later / tied | Saved | Lost | Others Δ | Worst other delay | All Δ |
|---|---|---:|---|---:|---:|---:|---|---:|
| 974125, 8, natural | 111 and 136 | −592 | 80 / 87 / 23 | 4764 | 5710 | +946 | 206 on line 92 | +354 |
| 974189, 5, natural | 93 and 171 | −214 | 81 / 80 / 29 | 3682 | 3820 | +138 | 174 on line 4 | −76 |
| 972128, 8, burst | 157 | −166 | 85 / 73 / 33 | 4150 | 3738 | −412 | 202 on line 173 | −578 |

In the first window the pair saves 592 seconds while other orders collectively lose 946 seconds. The final conveyor exit still occurs 20 seconds sooner. Completion time and summed latency answer different questions.

## Reproduce the tables

Run from AisleLab with Python 3.10 or newer. The default check uses only archived files.

~~~sh
python -B v40/transfer/transfer40.py
~~~

[The filtered CSV](crossings40.csv.gz) stores the original IDs, release ticks, priority flags and nine exit clocks for all 290,427 evaluation lines where any controller exceeded Carry36 by more than 120 seconds. Its 35,337 scenarios exclude 1,100 with no qualifying line. The check includes those zeros, verifies the decompressed digest, checks release and priority against the source and reconciles all 655,866 scenario, policy and cutoff counts with [the full grid](../episodes40.csv.xz). The selected examples use the complete [case ledger](../case_orders40.csv). The letters `g h v c a b d e f` represent Carry36, Main38, Main39, Fixed39, NoGroup40, NoSlack40, NoRoute40, NoFast40 and Main40 in that order.

To rebuild from a complete local engine ledger in the default scenario order, choose a fresh output path. The full ledger contains 47,328 scenarios and 192 lines each. It is excluded from this folder. The script streams the input and writes only the qualifying lines.

~~~sh
python -B v40/transfer/transfer40.py --ledger /path/to/ledger.csv --out rebuilt.csv.gz
~~~
