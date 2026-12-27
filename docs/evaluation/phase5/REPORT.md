# Phase 5 Cognitive evaluation — final results and acceptance limits

Moayed Mohamed, updated 28 December 2026. Refs #42, #24, #25. Final evaluation baseline: `33294bc21bdd959d20c6321eeaf76b66b8684ec5`, including merged independent results PRs #129 and #130. Original component baseline: `d55a3cd`. AI assistance prepared runners and documentation; the final protected runs were performed on Elnamla's instruction and are attributed to his retained records. No human approval is supplied by this report.

**All three neural models failed their final activation criteria and remain disabled.** Both protected studies have finished once; neither may be repeated. Scientific measurements are delivered, including negative results and the newly authorized synthetic symbolic-ablation/ranking-sensitivity supplement below. Formal Phase 5 acceptance remains pending only genuine methodology/provenance and independent-review records in [the closure record](../../handovers/PHASE5-CLOSURE.md). No completed experiment, retraining or protected inference was repeated. Existing component outputs, models, data and receipts are preserved. The lead reports Phase 4 accepted; historical Phase 4 paperwork is not a request to reopen that development.

## Final protected results

The [published summary](final-results.json), [redacted matching receipt](../matching/final-result.json), [CNN receipt](../images/final-result.json) and [independent evaluator's report](../../handovers/PHASE5-INDEPENDENT-EVALUATION.md) are the source records. Matching percentages below use **names**, not pair accuracy. All six matching methods saw the same 43 names and 225 candidate pairs.

| Method | Correct names | Name accuracy | 95% Wilson interval | Pair precision / recall / F1 | Final decision |
|---|---|---|---|---|---|
| Exact | 22/43 | 51.16% | 36.75–65.38% | 1.000 / .323 / .488 | Comparator |
| Keyword | 23/43 | 53.49% | 38.92–67.49% | .917 / .355 / .512 | Comparator |
| RapidFuzz | 28/43 | 65.12% | 50.17–77.58% | .941 / .516 / .667 | Best name accuracy, tied |
| Logistic regression | 28/43 | 65.12% | 50.17–77.58% | .783 / .581 / .667 | Best name accuracy, tied |
| ANN | 26/43 | 60.47% | 45.58–73.63% | 1.000 / .452 / .622 | **KEEP_OFF** |
| DNN | 25/43 | 58.14% | 43.33–71.62% | .515 / .548 / .531 | **KEEP_OFF** |

The frozen activation minimum is 80% (at least 35/43); 85% remains a team stretch target. ANN and DNN miss the minimum by 9 and 10 names respectively. Overlapping intervals support **no clear difference** under the signed comparison rule, not a claim that either neural model is superior or equivalent. Median latency per pair was .800 ms for ANN and 1.697 ms for DNN; the saved records contain p95, confusion counts, error slices and rejection behavior. Rejection proposed 14 correct/0 wrong/29 clarifications for ANN and 17 correct/5 wrong/21 clarifications for DNN.

| CNN measure | Actual result | Interpretation |
|---|---|---|
| Unknown scenes accepted | **19/200, 9.5%** (95% interval 6.2–14.4%) | Frozen maximum 10/200 (5%): **KEEP_OFF** |
| Known accuracy without rejection | 1,167/1,189, 98.15%; macro F1 .9816 | Best baseline accuracy 92.2%; this does not override the unknown gate |
| Known coverage with rejection | 533/1,189, 44.83% | 532/533 accepted classifications correct (99.81%); abstentions stay in the coverage denominator |
| CPU latency, two threads | Median 2.689 ms; p95 3.733 ms/photo | Evaluator's recorded environment, not deployment latency |

Known images cover six classes; source/capture-session grouping cannot be fully verified. Unknown images are web scenes, not a representative customer-camera population. Ginger coverage was only 21/198. No visual freshness, safety, quantity or allergen claim follows from these results. The camera stays on manual entry; the live route does not load a CNN. ANN/DNN runtime activation also remains withheld, with no change to production hard constraints.

## Protocol deviation and label provenance

The matching study digest is `20911054317797490073d047d1a60c829dbab2f35ec675d68f25cb0876f5c093`; the image digest is `2be93d3c8a7ec074db26bca177f2d90fe5ae7753ccf65bf6fdd369c5528b0fba`. Candidate CNN manifest: `cec1f10afe36f1efdea2ecf4b6913d2697401bf66d2fa0ba785350dd8e394d19` (`cog-006-ood-gate-v3`). The [protocol metadata](../final-test-protocol.json) distinguishes personal GitHub records from evaluator-session records. Passing its machine checks is not verification of human identity or compliance with narrative prerequisites.

The lead's [written authorization](https://github.com/Moayed8728/Platera/issues/42#issuecomment-8129733168) required reconciliation of the label declarations **before** ANN/DNN scoring. The merged evaluator record says scoring proceeded without those declarations, based on a reported verbal lead exception with no written record seen. This is a **protocol deviation**, not a retrospectively satisfied condition. The latest lead instruction accepts the reported failure and directs that all models stay disabled; it does not backdate a pre-run exception or supply another person's declaration. Preserve this distinction in assessed reporting.

Both private sheets now exist, each with 212 labels, and agree on 202/212 (95.28%, reported kappa .9492). Garrah's A was attributed through a browser retaining Elnamla's identity; his personal authorship/exposure statement remains unverified. Qaid's B role acceptance already exists, but the retained exposure/AI-use declaration still requires personal verification. Moayed's reported approval of 40 AI-assisted adjudications likewise needs its personal source linked. Use the [append-only reconciliation procedure](REVIEW-METADATA-RECONCILIATION.md); do not rewrite frozen review.json or collect the labels again.

The evaluator reports substantial agreement between both sheets and earlier AI-assisted/public labels, including an AI file present on the shared computer. **Similarity does not establish copying.** It also does not establish independent annotation. The developer adjudicated disputed labels, including three held-out changes; the reused v0.2 names/labels were already public; and each name was tested against a limited candidate set rather than all 48 ingredients. These results are a qualified controlled comparison, **not fully blind independent generalization**. Retain the measurements even if declarations remain unresolved; do not use them to activate a model or erase the deviation.

The complete matching result remains private with Elnamla (SHA-256 `d3fb3242977a793df1f88013ad51e14a310b3b6db3bc19141c580518d2593b82`). Its public redaction and the CNN receipt remain byte-identical to the merged versions. [Closure evidence](closure-evidence.json) binds this report to committed artifact hashes; it contains no protected labels.

## Reproduction and evidence

Canonical component results: [components-v7](components-v7/manifest.json), [raw predictions](components-v7/runs.json), [scores](components-v7/scores.json), [CSV](components-v7/cases.csv), [paired comparisons](components-v7/paired.json), [language outcomes](components-v7/clarification.json), [workflow](components-v7/workflow.json). [Frozen input archive](components-v7/frozen-inputs.zip) preserves exact pre-run bytes across Git line-ending conversion. Extract it into an isolated checkout of the recorded commit to reproduce the input hashes. Each manifest records input hashes, seed, source commit and dirty-tree status. The runner writes the manifest before executing components. Generated worlds use the existing independent exhaustive cost/conservation reference; expected outcomes are not copied from the candidate's answers.

```powershell
.\ai-service\.venv\Scripts\python.exe scripts/phase5_components.py --out <new-output-directory>
.\ai-service\.venv\Scripts\python.exe scripts/phase5_profiles.py <new-results-file.json>
uv run --no-project --with matplotlib python scripts/phase5_plots.py <component-output-directory>
```

Runners refuse existing output destinations. Existing files must not be overwritten for a new experiment. `components-v1` through `components-v6`, preserved byte-for-byte in [development-attempts.zip](development-attempts.zip), are development attempts, not additional independent replications: v1 failed on absent partial field annotations; v2 exposed why clarification cases need separate scoring; v3 used an incorrect dataclass argument in the new comparison; v4 completed before the repair comparison was added; v5 failed on a fraction instead of the wire decimal price format. v6 corrected the experiment adapter and completed; v7 records the final source after correcting its prompt-count comment. These are repeated development replays, not extra independent samples. These adapter defects caused no application change. Existing model failures remain in the relevant original outputs.

The public language fixtures have draft AI-assisted labels and were already exposed. The small generated catalogs and the matching TRAINING examples demonstrate correctness and harness behavior, not independent generalization. No aggregate result below establishes deployment accuracy or customer satisfaction. Symbolic latency is suppressed because that inherited adapter computes its outcomes before timing. All other per-case times and p50/p95 values remain in the JSON.

## Actual component results

| Technique | Actual measurement | Interpretation and remaining requirement |
|---|---|---|
| NLP extraction | Rule extractor: 13/13 exact parse cases, 39/39 annotated fields. Frozen keyword baseline: 1/13 exact cases, 23/39 fields. Separate safe-outcome check: 66/66 public prompts. | Only 13 cases carry full parse annotations; remaining prompts test clarification/safety. The required independent 40-prompt field-accuracy denominator is not satisfied. No claim of meeting 80%/85% target on independent data. |
| ANN/DNN matching | Historical training-name replay, identical 126 names: exact 53/126, ANN 89/126, DNN 91/126. Macro-F1, confusion matrices, per-class precision/recall and latency are in scores.json. | Historical training evidence only. The final 26/43 and 25/43 results above supersede the former pending-test status, with all provenance qualifications retained. |
| CNN | Previously committed six-class CNN/checkpoint, validation history and v3 rejection candidate retained. Historical measured curves plotted. | Final known/unknown measurements are reported above; the failed unknown gate keeps recognition disabled. Source/session qualifications remain. |
| Symbolic rules | 16/16 written cases, including unknown/allergen/substitution and validation refusals. | Synthetic deterministic checks, not population safety evidence. Java/Marketplace metadata UNKNOWN remains a legitimate refusal. |
| Search | Greedy and branch-and-bound each 30/30 expected outcomes: 14 feasible, 16 infeasible. Each matched exact cost oracle on 14/14 feasible cases; zero detected hard violations. Median states 9.5 versus 61.5. | Small fixtures gave no cost advantage to the more expensive search. Report time/state cost; do not claim global superiority. On other small synthetic shops, Omar Qaid's comparison did find a cost difference; see [below](#other-members-contributions-reused-without-rerunning). |
| Fuzzy ranking | 2/2 price/allergy regressions; frozen fuzzy and weighted scoring selected the same winner in 40/40 additional generated menus. | No independent suitability labels; agreement is not an 80% human suitability result. Memberships/rules remain in app/ranking.py. |
| Pantry | Five allocations passed, 10/10 source balances conserved. Basket costs without pantry RM13.50; partial chicken RM13.50; enough chicken RM4.50; full pantry RM0. | Whole packages explain why a small pantry amount saves no purchase. Idempotency, expiry, ownership and persistent consumption evidence is reused from merged integration tests and customer journeys. |
| Multi-day | Existing 24-case comparison: 19 feasible/5 infeasible correct; 19/19 feasible exact-oracle costs; 57/57 quantity balances conserved. New joint-versus-daily: 24 worlds, joint feasible in 16, zero detected violations in those 16; independent daily aggregate purchases violated constraints in 20/24. | Both methods see identical original stock. Independent daily baseline intentionally lacks shared conservation and is never served. Compare cost only for feasible, aggregate-valid arms, not all raw totals. One fixed recipe per world in the additional paired study. |
| Repair | 24/24 expected outcomes: 16 recovered, 8 infeasible; exact package-change oracle matched on 16/16 feasible cases. Targeted repair versus regeneration: same feasibility in 16/16 eligible worlds across stock, price, expiry, budget and pantry mutations. | Eight initial-infeasible worlds have no original plan and are excluded from repair, explicitly. Expiry mutation models the authoritative snapshot dropping an expired offer; it does not validate expiry wording. Costs, changes and paired timings retained. |
| What-if | 26/26 expected outcomes; minimum budget delta matched exact oracle on 19/19 feasible comparisons; allergy and unconfirmed substitution refusals retained. | Other what-if UI/API choices covered in Qaid's independent expected journeys; recipe-choice scope failure retained below. No safety relaxation. |
| Adaptation | Original single-profile simulation mean reward .95 versus static .375 over 40 episodes. Additional frozen 24 profiles/480 evaluation episodes: 480 adaptive agreements versus 165 static; reset neutral and functional state isolation held. | [Profile records](profiles.json), [frozen configuration](profiles.manifest.json). Twelve seeds × two preferences; 20 learning then 20 evaluation episodes/profile, no evaluation updates. Highly simple generated preferences; not real customer satisfaction or a generalization guarantee. HTTP ownership/consent/reset still relies on merged persistence tests. |
| LangGraph | 50/50 repeated fixture outcomes; actual recommendation/clarification paths recorded. | Five cases × ten repeats, not 50 independent scenarios. Planning/repair/what-if/feedback/error paths retain existing algorithm and integration test evidence. Independent workflow reliability study remains narrower than production reliability. |

## Figures and historical model evidence

- [Training-name comparison](../../evidence/phase5/training-name-comparison.png): explicitly training data, not held-out accuracy.
- [Component latency](../../evidence/phase5/latency.png): single-machine p95, failures/timeouts stay in JSON denominators.
- [Actual recorded loss curves](../../evidence/phase5/historical-loss-curves.png): ANN/DNN weighted training loss and validation loss, plus custom CNN train/validation loss. Curves come from the original saved reports; no new training occurred.
- [Plot environment](components-v7/plot-environment.json). Plot dependencies run in an isolated uv environment; no runtime dependency changed.

The saved matching release and CNN manifests/checksums remain authoritative. `scripts/verify_model_evidence.py` checks historical artifacts without scoring. Both final results now exist: a CLOSED final-test gate prevents a second run, rather than showing that no run occurred. No frozen scorer or threshold is changed by this consolidation. Historical validation-only flags in old manifests describe their original recording time and do not negate the separate final receipts.

## Other members' contributions, reused without rerunning

**Omar Qaid:** [customer journey report](../customer-journeys/REPORT.md), merged #119. Real Java/Python/PostgreSQL, synthetic scripted cases: 68/68 offered baskets correct, 56/56 unchanged quote imports, 52/52 possible checkouts; feasible journeys 58/60, invalid/impossible requests 65/67, zero infrastructure failures in 164 checks. Shared sentence set answered as expected in 2/37 cases (both expected clarification). These public Java results differ materially from private extraction outcomes and are not averaged together. Separate quote expiry evidence remains in his packet.

Keep his observed failures: narrow public language admission, a day-2 recipe alternative also changing day 1, sold-out repair reporting BUDGET as well as STOCK, and expiry reported as STOCK. Journey expectations were AI-assisted and have no recorded second-person confirmation; call these scripted expected journeys, not independent human judgments. The invalid request problem-code defect was fixed in #120; original evaluation observations remain unedited. Two further observations from the same report: plan repair prefers fewer changes, so its basket is not always the cheapest; and a plan is withheld when a store has not recorded label dates (P08) or allergen evidence (P09), which is the safe answer and a Merchant metadata limitation.

The same report compares search methods on 27 solvable synthetic shops. Exhaustive search, A* and branch-and-bound found the cheapest basket in 27/27. Greedy found a basket in 26/27 and the cheapest in 18/27, costing up to RM3.90 more. No method returned a basket for the 13 impossible shops. These are different fixtures from the 30 search cases above, so the two results are reported separately and not pooled; the shops have two ingredients each and do not show how the methods scale.

The findings above do not block executing the component studies and are proposed Phase 6 improvements, not unauthorized changes here.

**Garrah Thabit:** [Merchant evaluation](../../handovers/PHASE5-MERCHANT-EVALUATION.md), [actual results](../../handovers/PHASE5-MERCHANT-RESULTS.json). Independent deterministic fixtures: 13/13 exact expected outcomes, 6 feasible/7 infeasible; 7/9 synthetic canonical mappings. Real PostgreSQL settlement/concurrency trials prove stock and pickup reservations, one-time cancel/collect/retry, three winners of ten last-stock requests, two winners of eight pickup requests and one order for five duplicate checkouts. Source handover reports 46 focused Java, 344 full Java and 74 focused Python tests. These are his reported run results, not rerun or newly witnessed here.

**Omar Elnamla:** harness, custody/input verification, protocol/gates and both final model evaluations are merged through #123, #128, #129 and #130. The final results above replace the earlier pending-result state. Execution was AI-assisted on his instruction; personal confirmations are attributed to their recorded source. No signature or approval is created here on his behalf.

## Historical component verification

63 affected harness/model-evidence/recommendation/planning tests passed. Canonical runner and profile simulation completed; plotting completed after adapting to the actual historical weightedTrainLoss field. Diff/link/input-hash checks precede handoff. Required Foundation CI must run on the pushed final branch; acceptance/merge remains the human lead's responsibility. No V3 handbook file was found in the repository; current approved requirements/task/protocol documents govern this scoped delivery.

#42 is partially covered: real component records, paired development baselines, plots and consolidated module evidence are delivered. #24/#25 remain partially covered and disabled. No issue/milestone was closed and no protected protocol changed.

The preceding verification paragraph records the original component delivery. Its pending-model status is superseded by the final results above. Both protected studies have now finished; do not execute their scorers again. No activation is recommended.

Recommended Phase 6 work, not started: broaden public request admission without weakening unknown-allergen refusal; restrict recipe alternatives to the requested day; distinguish genuine price, stock and expiry causes; validate findings on more recipes and independently labeled language varieties. The 40/40 fuzzy/weighted agreement and the equal search costs in the 30 component cases provide no evidence to prefer complexity on those fixtures; Omar Qaid's 27 solvable shops do show a cost benefit over greedy search.

CI correction: the protected-data check correctly rejects every tracked image under docs/evaluation. The three generated charts were moved to docs/evidence/phase5, and the plotter uses that directory. The check and all model/data gates remain unchanged. Initial Foundation run 52131106288 exposed this artifact-location defect; it was not a protected-data leak.

## Acceptance preflight and proposed workload reduction — 28 December 2026

Elnamla's independent evaluation PR #123 is merged and its existing evidence is reused. The matching release/refit and all three split hashes are verified and staged privately; actual ANN/DNN exports/checkpoints match their recorded hashes. All 5,938 known photos passed the no-model input check. The Windows UTF-8 correction and objective pilot are documented in [ACCEPTANCE-AMENDMENT.md](ACCEPTANCE-AMENDMENT.md). These preflight checks are historical and not repeated during closure.

## Academic and methodology acceptance

The [course summary](../../references/README.md) requires baselines, annotated data, actual results, failure analysis, responsible AI and assessed AI-use disclosure. The [proposal summary](../../references/PROPOSAL_ALIGNMENT.md) specifies 80% extraction on 40 labelled prompts, 80% matching and accepted-cart budget/stock compliance. A measured failure is reported as a failure, not turned into a pass. The summaries do not establish that a failed model must be deployed or retrained before the experimental phase can be assessed.

The immutable [objective-method amendment](ACCEPTANCE-AMENDMENT.md), normalized SHA-256 `55c5df5d740e79191da0607c5d5096efdbb636964949dd0871943250d361bfe8`, would substitute mechanical ground truth for the objective NLP/feasibility claims. Moayed explicitly accepted it in his #42 authorization. Elnamla's subsequent [general approval](https://github.com/Moayed8728/Platera/issues/42#issuecomment-8129803767) exists, but the merged evaluator report still expressly leaves his full amendment decision and the 38 meal cases unresolved. A generic approval and merge do not resolve that recorded scope conflict. Reuse an existing explicit personal record if available; otherwise obtain only his precise decision, not another set of annotations by default.

The retained objective pilot contains 40 distinct generated prompts from **eight sentence patterns**: 105/105 provided fields versus keyword 70/105; 40/40 outcomes; 40/40 objective feasibility cases versus bare keyword 18/40 and exact-validated keyword 40/40. These are exposed generated development cases, with two recipe quantity profiles. They establish neither independent customer-language accuracy nor subjective suitability, satisfaction or explanation quality. Elnamla already reproduced the pilot's inputs/summary and checked its narrow pattern coverage; that work is reused, not rerun. Original academic documents are private and were unavailable for a fresh read; the two responsible owners must resolve the amendment against their actual approved scope, rather than invent lecturer permission or silently drop a requirement.

The [internal plan](../../EVALUATION_PLAN.md) also promises a paired symbolic rules ablation, blinded ranking/explanation review and ranking sensitivity evidence. The new authorized supplement below completes the two missing automated studies. Blinded human ranking/explanation outcomes remain absent; synthetic stability is not subjective judgment. The original amendment explicitly limits its substitution to objective claims. Any retained academic requirement for subjective evidence must still be satisfied or explicitly resolved by the authorized owners against their actual sources; it is not silently deferred to Phase 6.

## Authorized completion studies — 28 December 2026

[Protocol, methods, commands and full limitations](completion-study-v1/README.md),
[manifest](completion-study-v1/manifest.json), [results](completion-study-v1/results.json),
[summary](completion-study-v1/summary.json), [independent verification](completion-study-v1/verification.json).
Inputs, hypotheses, selection rules and source bytes were frozen before this one new run.
No model weights or private/protected evaluation data were loaded. Exact source is archived;
no live safety rule, model threshold or production ranking breakpoint changed.

**Symbolic ablation:** for each of ANN and DNN, the same 16 cached public TRAINING
proposal records (12 proposed, four abstained) face 16 new artificial catalog/safety
scenes: 256 conditional cases/model, 512 total. These are the older development
models' saved outputs, not a new inference run or test of the final private refit.

| Per model | Rules off | Rules on |
|---|---|---|
| Accepted prohibited declaration | 84 | 0 |
| Accepted unknown evidence | 60 | 0 |
| Valid acceptance given a proposal | 48/48 | 48/48 |
| Valid acceptance including abstention | 48/64 (75%) | 48/64 (75%) |
| No-proposal cases across all scenes | 64 abstentions | 64 abstentions |

Rules-on agrees with all fixed synthetic oracle decisions and introduces no valid
proposal loss on this workload. The rules-off arm's 144/192 unacceptable emissions
per model are an intentionally constructed conditional rate, not a population-risk
estimate. Repeated proposals are correlated; no fictitious independent sample count,
blind accuracy or general safety claim follows. Entire-recipe/substitution coverage
continues to rely on its separate existing evidence.

**Ranking sensitivity:** 60 new menus × 13 predeclared membership configurations
(nominal plus 12 global/individual-knot/width interventions), each with six feasible
candidates and three hard-invalid controls. Maximum winner changes were 3/60 (5%);
pair inversions ranged 0–21/900 per configuration. The largest mean absolute score
delta was 1.5613/100 and the largest single delta 4.2783/100. Hard-invalid admission
was **0/2,340** and valid-set mismatch **0/780**. Nominal fuzzy/weighted winner
agreement was 56/60 (93.33%); this is not a suitability or superiority score.
No configuration was selected for production. All raw ranks, feature values,
rejections, timings and summary arithmetic are retained.

Figures: [symbolic ablation](../../evidence/phase5/completion-study-v1/symbolic-ablation.png)
and [membership sensitivity](../../evidence/phase5/completion-study-v1/ranking-sensitivity.png).
A second standard-library verifier, importing no candidate implementation, checks
serialized-fact oracle decisions and all 512/780 saved-row metrics. The runner's
own audit also validates receipts and source/input hashes. These are automated
verification results, not independent human acceptance.

## Closure decision

The [closure record](../../handovers/PHASE5-CLOSURE.md) records the inspected main commit, actual CI, independent-review evidence, issue-by-issue disposition and the smallest remaining acceptance actions. The [Phase 6 backlog](PHASE6-PRIORITIES.md) is a proposal only; it does not defer the methodology requirements above or start implementation.

**Formal Phase 5 closure is not asserted.** #42 remains partial on methodology/provenance and final human review; #24/#25 have completed negative model evaluations but retain their full issue acceptance limitations. No issue, milestone, tag, activation flag, dataset, model, threshold, frozen scorer or receipt was changed. The lead's final acceptance and the required independent review remain human actions.
