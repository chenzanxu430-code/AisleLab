# Reading the evidence

The four SLX files are unchanged MATLAB Online outputs. [validation35.json](validation35.json) records the four normal-mode reloads. [Feedback35.png](Feedback35.png) is the original Simulink diagram export for Fixed35 on 974230. The [cover](cover.png) is an illustration.

| Window | Neural35 Simulink output | Fixed35 Simulink output |
|---|---|---|
| 974230 | [252 rows](Neural35_974230.csv) | [252 rows](Fixed35_974230.csv) |
| 974958 | [272 rows](simulink-kpis.csv) | [272 rows](fixed35-kpis.csv) |

Only simulink-kpis.csv has a header. The columns, in order, are tick, pending, shipped, capacity, active, qc, packing, minSocPct, totalWh, waitTicks and lastExit. Counts are sampled before issuing that tick's command. The terminal tick includes returns. The report compares unrounded histories. CSV serialization can introduce tiny decimal differences.

The six CSV files named with just a policy refer to native MATLAB runs of 974958. The initial reports are [evidence.json](evidence.json), [fixed35.json](fixed35.json) and [reopened35.json](reopened35.json). The saved diagram and four-case validation are the newer evidence. The source and explanation for the audit test are in [AI-USE.md](../AI-USE.md).
