# ANN and DNN recall and rejection optimization

The combined-development ANN-48 and DNN-96 weights, E5 Small encoder, shortlist, ranking logic, ontology and original decision policies remain the frozen fallbacks. This study adds a versioned acceptance policy. It does not change the ingredient proposed by either head. Predictors use only title and frozen model signals, including lexical, semantic and ranking scores. Neither reference ingredient nor record provenance is used at inference.

## Results on the exposed development diagnostic

| Nominal target | ANN exact recall | ANN unsupported FAR | DNN exact recall | DNN unsupported FAR |
| --- | ---: | ---: | ---: | ---: |
| 2% | 58.18% | 1.66% | 50.57% | 1.54% |
| 3% | 69.29% | 2.59% | 65.98% | 2.50% |
| **4%, selected** | **73.99%** | **3.21%** | **73.16%** | **3.06%** |
| 5%, comparison | 79.03% | 4.38% | 75.64% | 3.98% |

The frozen 4% class-aware policies improve exact supported recall from 57.86% to 73.99% for ANN and from 57.11% to 73.16% for DNN. ANN recovers 409 net correct supported decisions and accepts 143 additional unsupported titles. DNN recovers 407 net correct supported decisions and accepts 112 additional unsupported titles. Exact accuracy reaches 92.54% and 92.51%. The ANN has 3 wrong IDs among 1,880 accepted supported titles, and DNN has 5 among 1,861. The exposed group-bootstrap FAR intervals are 2.90–3.55% and 2.74–3.36%. The study misses the 80–90% recall objective, including the outer-budget comparison. [Aggregate operating points and receipts](../../evidence/phase6-recall-optimization)

The original heads already picked the correct top ID on 1,059 of ANN's 1,068 rejected supported titles and 1,078 of DNN's 1,087. The original high acceptance score was the bottleneck. No rejected supported title was blocked by the explicit title guard. Median original rank probability gaps were 0.999999 for rejected ANN and 0.999931 for rejected DNN titles. Every selected operating point used a zero extra margin floor. Rank margins were generally saturated and the search did not find an advantage from raising the floor.

Honey acceptance rose from 39 to 58 of 102 for ANN. Smoked salmon rose from 19 to 38 of 68. For DNN, cheddar rose from 34 to 62 of 83 and salmon from 18 to 43 of 72. Low-coverage classes remain in the per-concept rejection table. Both models retained 15 of 20 correct ASK outcomes with 16 ASK outputs and an unsupported ASK count of one. Reusing the frozen learned ASK threshold on rejected titles did not change those counts.

The group screen contains 496 supported and 2,018 unsupported records, with no ASK. The selected cutoffs were based on 1,960 distinct unsupported group scores. The 4% point allowed 63 groups and screened at 3.12% row FAR for each head. Before screening, the class-aware policies scored 76.03% and 77.12% recall on selection groups. The targeted verifier scored 75.16% and 71.68% there and was selected at the 3% point only. It did not displace either primary policy. The ranking and retrieval diagnosis gave no reason to change encoders in this study.

## Isolation and selection

- All 10,103 observed calibration records come from the previously reserved training-allocation groups. A stable hash assigns each product family to verifier fitting, method selection or the threshold screen. The three roles are disjoint. No fit or selection rows from the original head training are used to choose these policies.
- The comparison covers the original joint score, a global logistic verifier and class-aware logistic calibration. The class-aware version shrinks parent and frequent-ingredient offsets toward the global score. Each searches the same four predeclared top-candidate margin floors. Selection maximizes exact supported recall within the nominal unsupported-acceptance budget and a 1% maximum incorrect-ID share among accepted supported rows.
- A separate 95% one-sided binomial order-statistic screen uses each unsupported product group's maximum eligible score. An empirical row limit can tighten it. The order-statistic index depends on the number of groups and the target risk. Its interpretation depends on future groups being exchangeable with the calibration data. This is not a deployment guarantee.
- A nonlinear rejection-only verifier is fitted only when calibration falls below 80% recall on the method-selection groups at the 4% point. It learns whether the frozen top candidate is correct. It cannot re-rank a shortlist or change the original heads. It uses only the verifier-fitting groups.
- Select the tightest budget up through 4% that reaches 80% selection recall, otherwise retain the 4% profile. The nominal 5% policy is an outer-budget diagnostic. This favors a safety margin under the official 5% reference.
- ASK retains the explicit product-title guard. An ablation applies the original frozen learned ASK cutoff after rejection. With only seven ASK groups in the reserved calibration allocation, no new learned ambiguity cutoff is fitted.

The policies were frozen and hashed before opening the 13,733 exposed diagnostic rows for this comparison. Those labels are machine-generated development labels. Compare operating points and reject analysis for understanding and reporting. Any new policy iteration requires separate evidence. Neither protected records nor production activation are part of this study.

## Run and package

Use the existing Phase 6 experiment Python environment. The input root is the previously verified combined-development work directory, with its original `reviewer-package` left intact. The three main commands are separate so the acceptance receipt can be recorded before the diagnostic run.

```powershell
$py = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/combined'
$base = 'C:/Platera-review/phase6-combined-matching-v1'
$work = 'C:/Platera-review/phase6-recall-optimization-v1'
& $py "$src/recall_study.py" fit --base $base --out "$work/calibration-final"
$policy = "$work/calibration-final/frozen-recall-policy.json"
& $py "$src/recall_study.py" audit --base $base --policy $policy --out "$work/diagnostic"
& $py "$src/recall_study.py" demo --base $base --policy $policy --out "$work/demo"
& $py "$src/recall_report.py" --policy $policy --diagnostic "$work/diagnostic/exposed-diagnostic.json" --out "$work/report-final"
& $py "$src/recall_package.py" --policy $policy --demo "$work/demo/synthetic-demo.json" --instructions docs/evaluation/phase6/RECALL-POLICY-RUNTIME.md --out "$work/PLATERA-recall-policy-v1.zip"
& $py -m pytest "$src/recall_checks.py" -q
```

The extension binds the fallback bundle manifest, unchanged weight hashes, ontology, runtime implementation and frozen cutoff receipt. It carries the original candidate IDs and an independent policy version. The published package has no training or diagnostic examples. A new evaluation requires independent authorization and reference labels before predictions. It also requires exposure clearance for the proposed protected corpus and protocol review of the original and extension assets. The official 80% exact-accuracy, 5% unsupported-FAR and paired-baseline gates still apply to that independent evaluation.

AI assistance was used for code and reporting. No human judgments or approvals were generated. This work contributes to #43.
