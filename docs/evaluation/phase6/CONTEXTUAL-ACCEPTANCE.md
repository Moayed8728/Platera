# Contextual acceptance of frozen ingredient proposals

Replacing the acceptance score recovered a net 24 correct ANN matches and 28 DNN matches on 348 new authored development controls. Unsupported false acceptance fell below 1% for both models. DNN also passed the conservative group-level development risk screen. ANN's group upper bound was 5.47%. This is partial evidence for [#43](https://github.com/Moayed8728/Platera/issues/43). Both models remain disabled with their original fallbacks intact.

## Data and method

The starting point was commit `384c01d` and its [verified-identity variant](CONTEXTUAL-MATCHING-RECOVERY.md). The frozen E5 encoder, ontology, retrieved candidates and ANN/DNN heads were used throughout. Only the downstream acceptance policy was fitted. Every emitted ingredient ID comes from the same frozen head's top proposal. Existing clarification and explicit role vetoes have precedence, and the scoring policy preserves the previous variant's ASK decisions.

The controls were authored and labeled in this study before predictions. They cover English, Malay and mixed-language ingredient descriptions. Each ingredient group contains a supported title, an unsupported near neighbour and an unsupported product that uses the ingredient as a component. The calibration set has 101 groups plus six ambiguity controls. The evaluation set has 113 disjoint ingredient groups plus nine ambiguity controls. Across both sets, normalized-title screening found zero exact matches with the 144 exposed controls or the 452,568 earlier development-stage titles. The study used no external or protected evaluation records. The title audit covers exact normalized equality, with semantic resemblance expected inside each paired group. The group choices and labels are authored study evidence and have no independent adjudication.

The calibration groups were deterministically divided before scoring. There were 66 ingredient groups for fitting and 35 for operating-point selection. The lighter regularized logistic verifier used 193 eligible fit rows per head. It considered the full title's E5 score gap to the closest alternative, fuzzy and hybrid similarity, rank margin, agreement across baseline methods, title length, alias coverage and bounded whole-title proof. The proof allows neutral storage and packaging qualifiers around an unambiguous alias. Product form or carrier words remain part of the title. The class-aware ablation added six regularized broad ontology-parent indicators. Per-ingredient thresholds would have had no evaluation-class calibration data under the ingredient-disjoint design.

Threshold selection required no newly accepted wrong supported IDs and a maximum of 2.5% unsupported acceptance at both row and group level on calibration selection. It then maximized supported recall with ties favoring fewer lost correct matches and false accepts. The prior contextual variant admitted 11/70 ANN and 13/70 DNN unsupported rows on selection. A rescue-only policy that retained every prior acceptance could not meet the selection constraint. The selected policy rechecked eligible existing approvals as well as rejections. Its calibration-only cutoffs were 0.660633 for ANN and 0.661319 for DNN. The receipt fixes the scorers and cutoffs before evaluation. No policy was chosen or adjusted using the evaluation results.

## Held-out development results

| Candidate | Exact accuracy | Exact ingredient recall | Unsupported false acceptance | False-accept groups (95% upper bound) |
| --- | ---: | ---: | ---: | ---: |
| ANN previous contextual | 220/348 (63.22%) | 34/113 (30.09%) | 43/226 (19.03%) | 37/113 (40.73%) |
| ANN selected | 285/348 (81.90%) | 58/113 (51.33%) | 2/226 (0.88%) | 2/113 (5.47%) |
| DNN previous contextual | 203/348 (58.33%) | 26/113 (23.01%) | 52/226 (23.01%) | 40/113 (43.47%) |
| DNN selected | 282/348 (81.03%) | 54/113 (47.79%) | 1/226 (0.44%) | 1/113 (4.13%) |

Both heads had the correct top proposal for all 113 supported titles. ANN rescued 39 previously rejected correct matches while losing 15 prior matches. DNN rescued 41 and lost 13. Neither selected policy accepted a wrong ID on supported rows. Exact paired McNemar tests for supported recall gave p=0.00150 for ANN and p=0.000175 for DNN on these controls. The tests describe these authored pairs. The one-sided exact binomial upper bound uses ingredient groups as the trial unit and counts any unsupported acceptance within a group. The bound quantifies sample uncertainty conditional on treating the groups as independent. It cannot establish validity under real-world distribution shift.

The new contextual score lowered evaluation acceptance ECE on eligible titles from 15.94% to 6.12% for ANN and from 19.29% to 4.35% for DNN. The pooled class-aware score matched the selected global score's outcome totals without a recall or FAR gain. Merely raising the frozen acceptance threshold reduced correct matches to 6/113 for ANN and 4/113 for DNN. Whole-title agreement and contextual features therefore gave measurable value over threshold adjustment alone. Mixed-language evaluation had five supported titles and ten negatives, which is insufficient for a language-specific reliability claim.

Both candidates preserved the same three correct ASK outputs out of nine ambiguity controls. A replay of the frozen policies confirmed both declined the other six without emitting an ingredient ID. There are still 55 correctly ranked ANN proposals and 59 correctly ranked DNN proposals rejected. DNN provides the stronger risk evidence on this fixture. The results favor improving acceptance evidence over retraining the rank heads, given perfect top-1 recognition here and measurable gains from policy alone. A fresh independent evaluation is required for any formal acceptance or activation.

## Evidence and reproduction

```powershell
$py = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/combined'
$base = 'C:/Platera-review/phase6-combined-matching-v1'
$policy = 'C:/Platera-review/phase6-recall-optimization-v1/calibration-final/frozen-recall-policy.json'
$out = 'C:/Platera-review/phase6-contextual-acceptance-v1'
& $py "$src/contextual_acceptance_study.py" freeze --base $base --policy $policy --out "$out/freeze"
& $py "$src/contextual_acceptance_study.py" check --base $base --policy $policy --freeze "$out/freeze/freeze.json" --out "$out/evaluation"
& $py -m pytest "$src/contextual_acceptance_checks.py" "$src/recovery_boundary_checks.py" "$src/recall_checks.py" "$src/combined_checks.py" ai-service/experiments/phase6/recovery/semantic_checks.py ai-service/experiments/phase6/ontology/test_ontology.py ai-service/experiments/phase6/ontology/test_off_release.py -q
```

Both study commands completed locally using the existing resource guard. Use fresh output subdirectories for a replay. Local checks passed 73 focused tests and 508 Cognitive tests. AI assistance was used for implementation, construction and labeling of the controls, and analysis. The independent reviewers still own academic and release acceptance.

| Artifact | SHA-256 |
| --- | --- |
| [Calibration and frozen scorer receipt](../../evidence/phase6-contextual-acceptance/freeze.json) | `c4fabacc27a8c0bfa4079e605fe2bfcc782fbd5a28e23698284ea181c6bcf9b8` |
| [Aggregate evaluation JSON](../../evidence/phase6-contextual-acceptance/metrics.json) | `b43c602697b30e36fa89a43133779fa1094ede1cd1586089cadfc95ecaf0801d` |
| [Policy comparison CSV](../../evidence/phase6-contextual-acceptance/comparison.csv) | `d6591f947f6fa254e75557c5dbbac9f3dc0aa22160366eef81c4a1f82e99c068` |
