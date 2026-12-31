# Two late dispatch decisions

Open [Replay.html](Replay.html) locally in a current browser. It works offline with no installation. Start on #192 in window 974230. Select **Review** for tick 116, then switch policies at the same tick. Use the underlined pickup times to see why the later assignment ships sooner. Inspect #128 and #190 for the downside. Switch to 974958 to see a review with no delivery benefit.

The playback bar and the chart both seek through the session. **1×** advances one tick every two seconds. The map marks each order’s four assigned locations throughout playback. It shows service occupancy at sampled times. The inspector lists transitions that start at the indicated tick.

## Run in MATLAB

Run from the repository root in a clean MATLAB session. The function also works from the Editor's Run button.

```matlab
addpath('demo')
[report,traces] = run_cases35;
report(2).reviews(1)
traces(2).Fixed35.jobs(192)
```

This runs six native cases and replays the four reviews, including both alternatives through fleet return. It checks the first window against the archived MATLAB log for Neural34 and Simulink logs for Neural35 and Fixed35, across every timestamp and all 11 columns. The offline builder separately compares the four Neural35 and Fixed35 traces against all 1,048 rows of the Simulink logs.

To exercise all four closed loops, run `report = validate_entry35;` in the root with Simulink. It reopens the archived pair for 974958, then builds and reopens the pair for 974230. [The saved validation report](../evidence/validation35.json) records exact state matches and zero maximum action and indicator errors for all four runs on MATLAB Online R2026b Update 2.

## How to read the cases

Both windows use 128 robots, 192 tasks, staggered layout 8, no outage and a burst that moves releases from ticks 8–51 to tick 52. These are post-analysis examples. The second is the lowest seed with `extra=1`, `clean=1`, `changed>0` and `outages=0` in [the window index](../data/windows35.csv). The clean subset excludes invoice overlap with the historical prefix.

- **974958, unchanged dispatches.** Neural35 lowers ordinary P99 from 316 to 308 seconds relative to Neural34. Throughput falls from 88.89 to 86.49 exits per 100 ticks, and P95 rises from 280 to 286 seconds. Fixed35 spends 626 additional branch steps and makes identical dispatches to Neural35.
- **974230, reassignment.** Fixed35 switches robot 94 from order 192 to 185 at tick 116. Robot 112 takes order 192 at tick 120. The pickup leg drops from 47 to 8 ticks. After four extra ticks before departure and five waiting at QC, order 192 still exits 30 ticks (60 seconds) earlier. Orders 128 and 190 exit 18 and 10 seconds later. Four orders finish sooner, 186 tie and two finish later. Relative to Neural35, ordinary P95 falls from 272 to 268 seconds, P99 from 300 to 296 seconds and Wh/order from 8.02664 to 8.00019. Throughput and urgent mean stay unchanged. The reviews cost 536 branch steps. Neural34 still has a higher exit rate and lower energy use in this window.

Fixed35 reviews at most two differing batches once all orders are known, tick ≥112 and at most 16 remain unassigned. A matches available robots now. B also prices future slots. Both continuations follow Neural35 after this batch. A replaces B only when utility increases by more than 1e-8 and none of rate, energy per order, urgent mean, ordinary P95, P99 or maximum worsens. This rule permits individual delays. Rows of `A` and `B` are `[order robot QC pack]`. Branch steps count extra simulated ticks across both continuations.

## Trace data

For a new JSON file run `trace35(case35(128,974958,8,true,'Neural35'),'burst.json');` after adding `demo` to the path. Coordinates in `home`, `pick`, `q`, `b` and `walls` start at zero. IDs start at one. Each `jobs` record lists phase boundaries and four shortest-path lengths from home through pickup, QC and packing back to home. The service model does not track positions between endpoints or enforce cell-level collision avoidance.

The `ticks` array records the state before dispatch. `active` includes returning robots. A delivery counts when the item leaves the belt. Energy includes the return legs through the last fleet return. Time fields and latency statistics in the structures use two-second ticks. In `stats`, `ordinary` means P95, `rush` is the mean for urgent orders and `clear` is the last fleet return. The console converts latencies to seconds. P95, P99 and maximum cover ordinary orders only.


## Rebuild the HTML

Generate four trace files from the root in MATLAB. Choose a fresh directory on repeat runs because `trace35` protects existing files.

```matlab
addpath('demo')
folder = 'replay-input';
mkdir(folder)
for seed = [974230 974958]
    for name = {'Neural35','Fixed35'}
        r = case35(128,seed,8,true,name{1});
        filename = sprintf('%d_%s.json',seed,name{1});
        trace35(r,fullfile(folder,filename));
    end
end
```

Then run the standard-library builder in a terminal from the root with Python 3.9 or newer.

```sh
python demo/build_replay.py replay-input --out Replay-local.html
```

Pass another trace directory as the first argument or use `--evidence` for a separate copy of the host logs. The builder validates the two frozen cases and their delivery changes before embedding them in the page. Omitting `--out` replaces `demo/Replay.html`.
