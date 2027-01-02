# Contextual semantic matching recovery

The offline recovery improved clarification and reduced false acceptance on a 144-title development challenge. Verified identity raised exact supported recall from 17/48 to 21/48 for ANN-48 and 20/48 for DNN-96. Both remained below the 80% exact-accuracy reference. The reserved development groups retained the original neural policies, and the release remains gated. This study partially addresses [#43](https://github.com/Moayed8728/Platera/issues/43).

## Root causes and evidence

| Stage | Finding | Scope and impact |
| --- | --- | --- |
| Ambiguity | `baseline_evidence` caps Hybrid's native ASK score at 0.70. Its archived ASK cutoff is 0.75. The 4% neural policies run `decide` in `guard` mode and rely on the same `title_guards`. The frozen neural ASK softmax is unused by those operating points. The old guard largely recognizes bare ingredient families and constrained alias alternatives. | Confirmed in code and the frozen inference configuration. This explains why all three policies depend on the same lexical path for ASK. The reserved selection and safety screen contained three and zero pre-existing ASK labels respectively. |
| Retrieval and embeddings | E5 dense top-1 found 40/48 supported targets on the new challenge. The frozen dense, fuzzy, and sparse shortlist retrieved 48/48. | Confirmed on these controls. Dense retrieval alone would have lost eight top-1 targets. The existing combined shortlist retained every target. |
| Ranking and rejection | ANN ranked 45/48 and DNN 46/48 correctly before rejection. The original policies accepted 17 exact targets each. | Of the 31 misses per head, ANN had three ranking misses and 28 correct proposals rejected. DNN had two ranking misses and 29 correct proposals rejected. This does not identify the upstream source of any individual external miss. |
| Calibration | The calibration target is whether the frozen top proposal is exactly correct. The 4% safety screen bounded unsupported-group acceptance on the original distribution. It assumes comparable groups and score distributions at use time. | Confirmed shift in aggregate performance and reproduced score drift on the new authored controls. A new supervised head has no controlled evidence of fixing the observed ASK or rejection failures. |

The [external V2 aggregate report](https://github.com/Moayed8728/Platera/blob/35bfe28/docs/evaluation/phase6/EXTERNAL-DIAGNOSTIC-V2.md) shows that ANN accepted 209 supported titles with 207 exact IDs, and DNN accepted 213 with 211 exact IDs. They rejected 141 and 137 of the 350 supported titles respectively. There are no external rejected-row shortlist or score data in this investigation. External titles, per-row predictions and reference answers were never loaded. The original run used AI-generated references with zero human-adjudicated examples.

On the [previous development diagnostic](RECALL-OPTIMIZATION.md), unsupported false acceptance was 3.21% for ANN and 3.06% for DNN. External V2 rose to 10.46% and 8.82%. The new challenge put greater emphasis on descriptive names and close unsupported lookalikes. Its frozen confidence scores show the same direction of drift relative to the reserved safety screen.

| Frozen head | Unsupported score p90, safety screen → authored challenge | Score ECE, safety screen → authored challenge | Brier score, safety screen → authored challenge |
| --- | ---: | ---: | ---: |
| ANN-48 | 0.127 → 0.398 | 1.51% → 9.97% | 0.0478 → 0.1346 |
| DNN-96 | 0.140 → 0.615 | 1.01% → 11.70% | 0.0486 → 0.1438 |

The ECE uses ten fixed-width bins against exact correctness of the proposed ID before the acceptance gate. Brier score and ECE also reflect the challenge's deliberate label balance. These figures describe the frozen verifier and supply evidence against treating its score as portable across distributions. They cannot establish which factors drove external V2's drift.

## What changed

The shared [matching boundary](../../../ai-service/experiments/phase6/combined/matching_boundary.py) has two experimental variants. Both add structured clarification for an underspecified supported family or a choice between two supported IDs. Two aliases for one ID remain a single identity. Explicit product-role cues veto obvious prepared products or non-food items. Both variants retain the frozen fallback if there is no structural proof. Verified identity also permits a previously rejected match when the frozen top-ranked ID agrees with a whole supported alias under bounded wording and qualifiers. It preserves existing ASK outcomes when lexical identity agrees with the ranker and vetoes contradictory existing matches. The original ontology, E5 features, ranks, weights, probabilities and numeric cutoffs are preserved. ANN uses a score cutoff of 0.6580 and DNN of 0.6492, both with a zero added rank margin.

The [experiment runner](../../../ai-service/experiments/phase6/combined/matching_recovery_study.py) verified the original artifact and optimized 4% policy checksums. It screened the challenge against 398,110 training-stage and 54,458 validation-stage records and found zero exact overlaps after title and quantity normalization. Semantic similarity was outside this overlap check. The same-author controls and initial variants were written before first predictions. A final replay added the invariant that identity rescue preserves an existing ASK, with the fixture and selection criteria held fixed. The challenge contains 48 supported, 48 unsupported, and 48 ambiguity controls, spanning English, Malay, and mixed-language titles. It is deliberately constructed to exercise suspected mechanisms. It does not estimate natural prevalence or reviewer disagreement.

The pre-challenge selection rule maximized ASK hits and then exact ingredient recall while limiting supported-recall loss to one percentage point, enforcing the 5% FAR ceiling, and disallowing increases in unsupported acceptance or accepted wrong IDs. The safety screen could veto a selected variant. The policies tied on 2,510 observed selection rows for both neural heads and retained fallback. On the 2,514 safety-screen rows, each neural head produced 63/2,018 unsupported accepts with every variant. Hybrid selected `verified-identity` and went from 31/2,018 to 21/2,018 on the screen. That screen had zero ASK labels, so its FAR result cannot validate ambiguity behavior. The challenge scores were not used to change the frozen selection.

## Measured development results

| Method and variant | Exact accuracy | Exact supported recall | Unsupported false acceptance | ASK recall |
| --- | ---: | ---: | ---: | ---: |
| ANN-48 fallback | 63/144 (43.75%) | 17/48 (35.42%) | 3/48 (6.25%) | 1/48 (2.08%) |
| ANN-48 context guard | 108/144 (75.00%) | 17/48 (35.42%) | 0/48 | 43/48 (89.58%) |
| ANN-48 verified identity | 112/144 (77.78%) | 21/48 (43.75%) | 0/48 | 43/48 (89.58%) |
| DNN-96 fallback | 62/144 (43.06%) | 17/48 (35.42%) | 4/48 (8.33%) | 1/48 (2.08%) |
| DNN-96 context guard | 108/144 (75.00%) | 17/48 (35.42%) | 0/48 | 43/48 (89.58%) |
| DNN-96 verified identity | 111/144 (77.08%) | 20/48 (41.67%) | 0/48 | 43/48 (89.58%) |
| Hybrid fallback | 50/144 (34.72%) | 1/48 (2.08%) | 0/48 | 1/48 (2.08%) |
| Hybrid context guard | 92/144 (63.89%) | 1/48 (2.08%) | 0/48 | 43/48 (89.58%) |
| Hybrid verified identity | 96/144 (66.67%) | 5/48 (10.42%) | 0/48 | 43/48 (89.58%) |

ASK precision was 43/43 with both variants for each method. They recovered 21/24 underspecified families and 22/24 alternatives, including 21/24 English, 13/15 Malay, and 9/9 mixed-language ambiguities. Verified identity left 24 correct ANN proposals and 26 correct DNN proposals rejected. None of the methods accepted a wrong ID on these supported controls. Zero false accepts among 48 controls gives a one-sided 95% exact binomial upper bound of 6.05% under independent sampling, above the 5% ceiling. Selection, same-author fixtures, and sample size prevent formal acceptance from this result.

The first remaining engineering question is whether whole-title proof can recover enough correctly ranked descriptions across independent English, Malay and mixed-language controls containing hard unsupported counterparts. Any subsequent calibration iteration should predeclare these strata and use separate development groups. Additional encoder or rank-head training should be considered only if that study shows persistent retrieval or ranking errors, or overlapping acceptance features that prevent the required precision and recall. Formal Phase 6 evaluation requires a fresh independent protocol. The external V2 roster was used solely as aggregate historical evidence.

## Reproduction and evidence

```powershell
$py = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/combined'
$base = 'C:/Platera-review/phase6-combined-matching-v1'
$policy = 'C:/Platera-review/phase6-recall-optimization-v1/calibration-final/frozen-recall-policy.json'
$out = 'C:/Platera-review/phase6-contextual-matching-recovery-v1'
& $py "$src/matching_recovery_study.py" freeze --base $base --policy $policy --out "$out/freeze"
& $py "$src/matching_recovery_study.py" check --base $base --policy $policy --freeze "$out/freeze/freeze.json" --out "$out/check"
& $py -m pytest "$src/recovery_boundary_checks.py" "$src/recall_checks.py" "$src/combined_checks.py" ai-service/experiments/phase6/recovery/semantic_checks.py ai-service/experiments/phase6/ontology/test_ontology.py ai-service/experiments/phase6/ontology/test_off_release.py -q
Push-Location ai-service
& .venv/Scripts/python.exe -m pytest -q
Pop-Location
```

Use fresh output subdirectories for a replay. Both inference steps completed locally on the RTX 3050 Ti and used the existing resource guard. Focused experiment and ontology checks passed 68 tests, and the Cognitive suite passed 508 tests. AI assistance was used for the investigation, implementation, authored development controls and evidence. The branch is for Moayed Mohamed's review under Cognitive ownership.

| Evidence | SHA-256 |
| --- | --- |
| [Policy selection and screening receipt](../../evidence/phase6-contextual-matching-recovery/freeze.json) | `3e6310476a35a9950aafb42b86c7bd9facbcbbd210e3522770a885b2678f6ef2` |
| [Detailed aggregate metrics](../../evidence/phase6-contextual-matching-recovery/metrics.json) | `fdc3c059420452c1e7c05628269680198aae2c646a90c475b745647280b9016d` |
| [Comparison CSV](../../evidence/phase6-contextual-matching-recovery/comparison.csv) | `dabaaae2f4090bce8ad755cee28091859d8ecab4d57066dd178278bd53f4bbd0` |
| [Authored controls](../../../ai-service/experiments/phase6/combined/recovery-development.tsv) | `62b81de54b7ab9f41a9d59e205ff06058bc246d7554eaedb1995f4e663d46ef` |
