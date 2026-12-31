# Combined semantic matching recovery

The primary study uses the named sanitized combined development archive and the supplied partitions. Its SHA-256 is `952e8992289680f2fdb8bf3009661d62a2eab1a184fed3bb9287ae4e10b321c9`. All eight member digests and the four record counts passed. The scope is 397,854 training records and 54,458 validation records. The new experiment uses no previously provisional Windows Open Food Facts split or protected evaluation examples.

## Measured results

| Method | Exact decision accuracy | Outcome macro F1 | Exact supported recall | Unsupported accepted | ASK recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| ANN-48, seed 60131 | 12,442/13,733 (90.60%) | 82.45% | 1,468/2,537 (57.86%) | 216/11,176 (1.93%) | 15/20 |
| DNN-96, seed 60127 | 12,409/13,733 (90.36%) | 82.13% | 1,449/2,537 (57.11%) | 230/11,176 (2.06%) | 15/20 |
| Best simple hybrid | 11,816/13,733 (86.04%) | 74.23% | 821/2,537 (32.36%) | 195/11,176 (1.74%) | 15/20 |

Retrieval found every reference ingredient at K=12, with 89.48% at K=1 and 0.939 mean reciprocal rank. Rejection accounts for 1,068 of the ANN's 1,069 missed supported decisions and 1,087 of the DNN's 1,088. Both models used an explicit title guard selected on calibration groups. The learned-only variants correctly asked on 13 and 12 of the 20 ambiguous cases. The hybrid baseline reached 15 using the same guard.

Against the strongest simple method in the main comparison, the ANN won 841 discordant cases and lost 215, and the DNN won 795 and lost 202. Both exact two-sided p-values are below .001. The direct comparison is inconclusive at p=.0884. The independent protocol remains pending. The ANN achieved the aspirational false-acceptance point target, with a validation-group bootstrap 95% interval of 1.69–2.17%. Exact accuracy, macro F1, supported recall and ASK recall remain below the aspirational targets. DNN's false acceptance is also above 2%.

An unclipped BM25 sensitivity check scored 11,278/13,733 (82.12%) on the same development roster. It uses thresholds fitted on the reserved calibration groups and extends the clipped sparse-score baseline in the main comparison. The original head predictions and study gates were retained.

The archived comparison uses 1,176 eligible shared development rows. ANN increased from 894 to 998 correct and DNN increased from 892 to 998. This separate comparison restricts the shared positive space to the previous 48 concepts and uses an explicitly sampled unsupported roster. Both paired gains are exploratory and use the current weak references.

The registry retains 486 concepts and supports 346, with 280 of those represented in MATCH validation. Sixteen supported concepts are new to the earlier frozen registry. Thirty earlier supported concepts lack the required fitting evidence on the supplied sanitized split and remain registered. Fresh ginger is among the unsupported registry entries in this run. Ground ginger has three fitting groups. The model training allocation retained 19,433 observed MATCH, 81,878 observed NO_MATCH and 121 observed ASK labels. The additional 256 fitting examples are AI-authored. The final development roster contains 2,537 MATCH, 11,176 NO_MATCH and 20 ASK. It has 14 retained Malay records and no Malay or mixed-language positive records. This limits regional performance claims regardless of the aggregate score.

The local RTX 3050 Ti measured warm end-to-end median/p95 latency of 24.77/30.80 ms for ANN and 27.16/36.59 ms for DNN. The shared encoder weighs approximately 449 MiB. Peak observed VRAM use was 699 MiB, peak GPU temperature was 53 °C, and the highest ACPI platform zone reading was 55.05 °C. No CPU package temperature was measured.

The primary experimental recommendation is the ANN. Both candidates remain frozen for separate approval and review. [Aggregate metrics and checksums](../../evidence/phase6-combined-matching)

## Method and safeguards

| Prior failure | Change in this study | Remaining constraint |
| --- | --- | --- |
| Synthetic names and copying canonical strings | Real retail names from both approved corpora. Alternate titles, quantity-folded names, word-order families, barcodes and supplied groups connect likely related products. Audit previous permitted development title receipts before scoring. | The approved source collection is itself filtered and the eligible label slice is selective. Titles with weak or competing evidence remain in quarantine. |
| The 48-output limitation | Freeze concepts with at least three distinct fitting product groups. Keep legacy IDs and registry-only entries. Retrieve a top-12 shortlist from the current catalogue and apply shared weights to every candidate. | A recognized ID still needs independent registration for app use. A concept with sparse evidence may be retained for identity history without being enabled for matching. |
| Ingredient mentions mistaken for identity | Apply whole-title, product-role, form and taxonomy rules. When reliable category and a secondary or translated title agree, check semantic alignment before accepting an additional weak MATCH. | Metadata agreement is weak supervision. It can reward the same alias conventions used for retrieval and requires reviewer calibration on independent cases. |
| Easy negatives and overconfidence | Use class-aware weighting, more weight for unsupported names near a semantic neighbor, rare-concept weights and shortlist contrastive ranking. Calibrate open-set thresholds and temperature on reserved fitting-allocation groups. | Some hard negatives remain genuinely unresolved. A low-confidence rejection and a positive clarification signal are distinct internally. |
| Limited Malay and ASK evidence | Preserve language cues for analysis only. Add a small AI-authored set of registered aliases, verified code-switch examples and real ambiguity patterns inside fitting groups. | Few real Malay examples and nearly no mixed-language validation remain. Controlled forms can exercise behavior without measuring field performance. |
| Misleading aggregate accuracy | Evaluate exact ID decisions, false acceptance, supported recall, ASK, ranking, calibration, sources and observed language support. Compare on identical eligible rows and show the separately constrained archived 48-class comparison. | Final development labels are machine generated. Independent references, approval and the exposure history of the protected candidate pool still require resolution. |

The training allocation is divided using connected product groups into fit, selection and calibration. Validation is read for labeling only after the fit-derived ontology has been exported and hashed. Duplicate or conflicting titles and validation groups with overlap signals are quarantined. Raw category, product ID, source, label provenance and language annotations are absent from prediction features.

## Architectures and pretrained choices

The ANN has a single hidden candidate interaction layer and a linear outcome head. The DNN has four candidate layers with residual paths where dimensions agree and a separate nonlinear outcome head. Both use the same lexical and cosine candidate bank. Their training objective combines weighted MATCH, NO_MATCH and ASK prediction with a hard-negative listwise ranking loss over the top 12. The current catalogue is replaceable without changing the head shape. A new ontology release still requires coverage review and recalibration.

Multilingual E5 Small and Base were compared on a deterministic, training-only 1,002-positive retrieval pilot. Each retrieved the correct ID in its top 12 for every pilot title. Small led dense top-one by 732 to 729 and won the predeclared selection rule. This small gap does not establish a general advantage. The main study uses frozen pretrained parameters and learned domain interactions in the heads. E5 Large Instruct, BGE-M3 and a multilingual cross-encoder were considered for larger shortlists and more difficult disambiguation. The laptop's 4 GB GPU, saturated pilot shortlist recall and the effect of sparse human ground truth motivated the smaller encoder for this training run. Full encoder fine-tuning, PEFT and cross-encoder distillation were outside the measured configuration. [E5 Small](https://huggingface.co/intfloat/multilingual-e5-small) · [E5 Base](https://huggingface.co/intfloat/multilingual-e5-base) · [E5 Large Instruct](https://huggingface.co/intfloat/multilingual-e5-large-instruct) · [BGE-M3](https://huggingface.co/BAAI/bge-m3) · [BGE multilingual reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3)

Local CUDA training and embedding had a single-workload lock, ACPI platform readings, NVIDIA telemetry, reduced CPU affinity, mixed precision, bounded batches, cached feature chunks and atomic epoch checkpoints. Configuration trials vary width, depth, dropout, learning rate, weight decay and repeat seed. They use the selection loss to determine width and checkpoint, then calibrate on reserved groups. Final validation labels and policy thresholds were sealed prior to head scoring.

## Application boundaries

The experiment is offline. Java owns catalog IDs, authoritative stock and offers, pantry ownership, recipe capabilities, eligibility and substitution consent. A neural title proposal can only point at a reviewed ingredient registration. It cannot establish a nutrition or allergen fact. Python's existing bounded snapshot contract and no-database architecture apply, while Flutter continues to connect through Java. Model registration, Java candidate mapping, caller DTO changes and safe fallback require separate production acceptance. [Java cognitive API contracts](../../API_CONTRACTS.md) · [Cognitive ownership](../../modules/cognitive.md) · [Evaluator package protocol](COMBINED-MATCHING-EVALUATOR.md)

## Local reproduction

Use the existing isolated Phase 6 Python environment. Install PyArrow 22.0.0 and pytest 9.0.2 into that environment if needed. The paths below are chosen by the operator and must point only to authorized development data or frozen model assets.

```powershell
$py = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$code = 'ai-service/experiments/phase6/combined'
& $py "$code/combined_data.py" --archive $approvedZip --root "$work/sanitized-development" --profile
& $py "$code/combined_labels.py" --data "$work/sanitized-development" --legacy-catalog $legacyCatalogue --history $legacyCatalogue --history docs/evaluation/phase6/matching-development-v1/dataset.json --out "$work/labels"
& $py "$code/cache_features.py" --labels "$work/labels" --small $small --base $base --base-receipt "$base/encoder-receipt.json" --out "$work/features" --batch 48
& $py "$code/combined_train.py" --cache "$work/features" --ontology "$work/labels/ontology.json" --out "$work/study" --epochs 36 --patience 5 --batch 512
& $py "$code/combined_evaluation.py" --cache "$work/features" --ontology "$work/labels/ontology.json" --study "$work/study" --out "$work/evaluation" --encoder $small
& $py "$code/archive_comparison.py" --archive $archivedHeads --validation "$work/features/validation-labeled.csv" --ontology "$work/labels/ontology.json" --predictions "$work/evaluation/development-predictions.csv" --small $small --base $base --out "$work/archive-comparison"
& $py "$code/bm25_sensitivity.py" --train "$work/features/train-labeled.csv" --validation "$work/features/validation-labeled.csv" --ontology "$work/labels/ontology.json" --predictions "$work/evaluation/development-predictions.csv" --out "$work/evaluation/unclipped-bm25.json"
& $py "$code/combined_report.py" --cache "$work/features" --study "$work/study" --evaluation "$work/evaluation" --archive-result "$work/archive-comparison/archive-comparison.json" --bm25-result "$work/evaluation/unclipped-bm25.json" --out "$work/report-final"
& $py "$code/freeze_combined.py" --cache "$work/features" --study "$work/study" --ontology "$work/labels/ontology.json" --evaluation "$work/evaluation" --encoder $small --specification docs/evaluation/phase6/COMBINED-MATCHING-EVALUATOR.md --label-specification docs/evaluation/phase6/COMBINED-LABELING-SPEC.md --out "$work/reviewer-package"
& $py "$work/reviewer-package/runtime/combined/review_combined.py" --bundle "$work/reviewer-package" --demo --device cpu
& $py -m pytest "$code/combined_checks.py" -q
```

The experiment checks run explicitly in the training environment. Service CI uses the lean Cognitive dependency set.

AI assistance was used for implementation, label rules, authored training examples, data analysis and reporting. No AI-generated label is recorded as a human judgment. This study contributes to #43 and does not close Phase 6.
