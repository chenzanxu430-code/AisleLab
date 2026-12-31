# Does order identity explain four-minute delays?

**The excess relative to Carry36 remains.** Main38 had 450 orders exit more than 240 seconds later than Carry36. Main39 had 463. The gap was +13 by original ID, +18 after matching ranks within the same input SKU and +29 under the broader physical grouping.

Comparing **Main39 directly to Main38**, the original 628 exceedances become 621 when rank matching requires the same SKU. The broader diagnostic gives 528, a net reduction of 100 (15.92%). Of 216 original exceedances inside repeated physical groups, 200 belonged to groups with multiple SKU identifiers. Different SKUs may share a pickup slot. These comparisons leave all orders, dispatches and exit times intact. **Original-ID counts remain the service measure.**

| Release | Policy | Reference | By ID | In group | Opposite | SKU rank | Physical rank | Fewer | More |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Natural | Main38 | Carry36 | 381 | 111 | 56 | 375 | 311 | 70 | 0 |
| Burst | Main38 | Carry36 | 69 | 21 | 8 | 64 | 55 | 14 | 0 |
| Natural | Main39 | Carry36 | 391 | 120 | 34 | 388 | 336 | 59 | 4 |
| Burst | Main39 | Carry36 | 72 | 18 | 4 | 69 | 59 | 13 | 0 |
| Natural | Main39 | Main38 | 499 | 189 | 77 | 493 | 416 | 86 | 3 |
| Burst | Main39 | Main38 | 129 | 27 | 7 | 128 | 112 | 17 | 0 |

Each row counts simulated order instances with a strict delay above 120 two-second ticks. “In group” counts original exceedances with at least one other physically matched order. “Opposite” counts the subset where a group member exited earlier than under the reference. “Fewer” and “More” sum decreases and increases in the group counts under physical rank pairing. They can coexist because sorting can move two moderately late exits past the cutoff in place of a single larger delay.

## Pairing and coverage

- We used all 36,483 evaluation scenarios in [the V39 replay](../episodes39.csv.xz), with the same development exclusions and unchanged burst removal as the [main report](README.md). The six rows use overlapping orders and different references. Do not sum across references.
- Pair within a single window, layout and release pattern. Use the [plant loader](../../benchmark/fast35.cpp) and [task data](../../data/holdout35.csv) to match all four modeled order fields. They are release tick after the burst transform, pickup slot (input SKU modulo 73), modeled mass and urgent flag. Ticks 8 through 51 become tick 52 under a burst. The slot indexes layout-specific travel times to the pickup and onward to inspection. The loader skips quantity. The stricter grouping additionally requires the same input SKU. Neither grouping assumes that orders are interchangeable to a customer.
- Sort the policy and control exit ticks independently inside a group and pair equal ranks. The release tick is constant in the group, so the result is unchanged if latency replaces exit time. This diagnostic tests sensitivity to which order receives each exit. It cannot identify a causal swap or recover a different controller trajectory.
- If every original exit in a group is at most its reference exit plus 120 ticks, sorting both vectors preserves that inequality at each rank. Thus a scenario with zero original exceedances cannot gain one. If there is only one exceedance and its reported ID is a singleton, the count cannot change either. We kept cases with multiple exceedances and at least one repeated group, plus cases with a unique exceedance inside such a group.
- This screen selected **402 distinct scenarios** across all three contrasts. We replayed only these with the unchanged [native engine](../run39.py) and checked all 589 fields per row against the full replay. The [CSV](swaps39.csv) starts with six summary rows. Its case rows store space-separated exit ticks in original line order for Carry36 (g), Main38 (h) and Main39 (v).

## Reproduction

From the project root, run `python -B v39/analysis/swaps39.py` with Python 3.10+ and its standard library. This checks the selection, archived exit counters, [original-ID totals](orders39.csv), tables and report without a compiler. Add `--replay` to reconstruct just the selected cases using the original C++17 engine. Add `--write` to regenerate this file and the CSV.
