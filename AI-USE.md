# Generative AI use and verification

OpenAI Codex was a substantial development assistant. It proposed and implemented scheduling logic, MATLAB functions, Simulink model construction, C++ replay and Python analysis. It helped diagnose errors, design ablations, write the documentation and build the animated data views. OpenAI Sound provided the synthetic English narration. The video uses project logs, an original illustrated warehouse and an exported Simulink diagram.

The project brief set the warehouse application, the need to track throughput, energy, urgent delays and ordinary tail latency, and the requirement for per-policy comparisons. The numerical prices come from a small fitted network. There is no generative model in the real-time control path. No customer names, personal mailbox data or access credentials are needed for the benchmark.

## Reproduce one debugging decision

**Task, paraphrased.** Explain why a fixed-budget replay fails its audit. Preserve the controller and the limit of two reviews. Verify the repair against the original trace and against invalid logs.

1. [The old auditor](evidence/audit-before.txt) did not recognize Fixed35 in two policy lists. It required a zero branch cost at line 96, even when the dispatcher had performed a legitimate comparison.
2. Codex added Fixed35 to both lists in [the corrected auditor](native/audit261.m), lines 74 and 86. The rule that compares the review flag to eligibility and the two-review cap remains. The historical [amendment record](evidence/audit-change.json) also identifies a research-manifest update outside this runtime package.
3. In the follow-up reproduction, window 974230 generated one trajectory. Both auditors received the same arrays. The original rejected 536 legitimate branch steps. The new version accepted the trace. When a review was assigned zero cost, or a required review was hidden, the corrected auditor rejected each altered trace. See the [captured test output](evidence/audit-test.txt).

Run from the root. The first command below also checks the four host logs and the denominators used in the video. The second test uses a temporary copy of the earlier auditor and restores the search path.

~~~sh
python -B tests/check_entry.py
~~~

~~~matlab
addpath('tests')
check_transition35
audit_test261
~~~

The old and new auditor comparison was tested in GNU Octave 11.3.0. [Simulink verification](evidence/validation35.json) ran separately in MATLAB Online. The comparison checks the validation code. The performance evidence comes from [paired simulations](benchmark/README.md).

## Verification choices

- Use the same input windows, layouts and outage flags for each policy. Repeat the six-check comparison after removing only the final two constraints.
- Keep a window where the controller spends time and changes nothing. Compare complete state, action and indicator histories after saving and reopening each model.
- Report both earlier and later orders. Show the different denominators for the two improvement subsets.
- Include the actual code change and failed test, instead of presenting a reconstructed chat as an original transcript.

## Continuation reuse and the extra review

Codex implemented the V36 forecast checkpoints, accounting for the second and third decisions, the two feedback paths in Simulink, the order-by-order guard and the independent export checks. The five-tick limit on additional ordinary delays is a design choice introduced during development. The study measures its trade-off by comparing Free36 and Carry36. The narrated example was chosen after inspecting the evaluation results.

[Native tests](upgrade/matlab/test36.m) alter cached state and exercise exhaustion at the step boundary. [The batch engine](upgrade/bench/engine36.cpp) can perturb the cached battery without changing the live fleet. [The offline audit](upgrade/check36.py) uses order events and exported summaries to check the four new models. The package includes the actual SLX and logs from normal-mode runs. The video uses synthetic narration, animated diagrams and recorded simulation results.

## Dispatch before the final review

OpenAI Codex implemented and iterated on the V37 controller, the adaptive rule, the C++ and MATLAB experiments, Simulink verification, the paired analyses, the replay and the presentation materials. OpenAI Sound generated the additional English narration. These contributions include the proposed design and its parameters. The existing learned prices remain frozen. The controller uses numerical functions and deterministic scheduling rules during an episode.

The first-review diagnostic showed how few urgent jobs could still be reassigned. That observation motivated the earlier intervention. Code compares the same branch proposals under two acceptance rules and logs chargeable work even when a rollout times out. [Controller tests](v37/matlab/test37.m), [independent export checks](v37/check37.py) and [paired tests](v37/analysis/test37.py) check different failure modes. The demonstrations were selected after seeing results and are labeled as examples. Whole-grid tests use a separate executable and the same underlying simulation assumptions.

## Diagnosing delayed service in V38

OpenAI Codex traced the queue failure, designed and tuned the changes to dispatch, routes and service priority, and implemented the MATLAB, Simulink and C++ versions, analyses, replay, tests, documentation and video edits. OpenAI Sound generated the English voice-over. The bidding network remains fixed. During simulation the controller uses its numerical outputs and explicit rules.

The known order #13 case guided development. It was excluded from the reported comparison along with its other layout and release variants. Verification includes [queue arbitration tests](v38/matlab/test38.m), [saved model and order checks](v38/check38.py), [independent order reconstruction](v38/analysis/verify_orders38.py) and [feature removal comparisons](v38/analysis/README.md). The fixed-threshold control is retained even where it beats the proposed controller. The video combines earlier case studies with a new explanation of the V38 example and timings. The illustrated diagrams use selected simulation outputs.

## Candidate selection and attribution in V39

OpenAI Codex designed and implemented the queue-dependent prices, candidate and matching changes, route and station logic, MATLAB and Simulink feedback, C++ evaluation, interactive replay, figures, tests, analysis, writing and video edits. The search used development cases and known failure examples. The V35 numerical network remained frozen. No generative assistant participates in dispatch. The video reuses edited English narration originally generated by OpenAI Sound. The paired-order and performance sequences use on-screen text without narration. Some figures in the video are selected summaries of recorded outputs.

Checks include [forcing a candidate into a current slot](v39/matlab/probe39.m), [five reloaded models and native histories](v39/check39.py), [order accounting](v39/analysis/verify_orders39.py), [a fixed-threshold sweep](v39/analysis/cutoffs39.py), and [matching by identity versus rank](v39/analysis/swaps39.md). We retain the competing fixed controller, mixed individual outcomes and timing regressions. Dispatch and queue logic was evaluated against simulations and archived samples. Physical validation remains open.

## Identity, shared pickups and timing in V40

OpenAI Codex contributed substantial design and implementation of the pickup and urgency rules, route pricing, the matching solver and scalar checks, MATLAB and Simulink work, order tracing, data analysis, presentation, video editing and tests. OpenAI Sound created the voice track including the new case study. The frozen V35 network supplies numerical prices. V40 does not train a new neural model.

We checked several plausible but incorrect interpretations. The [trace](v40/matlab/README.md) and NoGroup40 comparison disprove an attribution of the first two rescues to the group bonus. The [identity audit](v40/transfer/README.md) counts new and persistent delays. The first scan optimization did not beat scalar P99. Exact vector matching then reduced P99 relative to the scalar version of the same policy. Granting that implementation to older policies too reverses the comparison with Main39. The [shared timing check](v40/latency/shared.md) and [solver test](v40/verify_match40.py) distinguish numerical equivalence from runtime. These are simulation and software checks. No physical validation has been performed.
