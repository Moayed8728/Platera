# Phase 6 developer-led external vision evaluation

Refs #43. Moayed Mohamed authorized the developer-led evaluation of both frozen candidates on the existing 3,320-image provisional roster, including 39 ginger-labeled images. The authorization comes from the project lead's workspace message and is recorded separately from the independent approval format. The manifest used is the original, unmodified proposal with SHA-256 `d0ce490d053fc48ccad4b067a1aa9d3abd5575274964968ebfe4152bfae68fe3`.

Formal independent acceptance remains pending. This roster and any overlapping derivative are ineligible for reuse as an independent test after developer exposure. A future independent reviewer can compare the archived developer fingerprints to candidate test data without accessing developer predictions. The prior protected Dataset 1 evidence stands on its original approval. The independent scorer, protected receipts, candidate weights, preprocessing, learned calibration and decision thresholds were preserved. Both models remain disabled.

## Dataset and audit

| Cohort | Photos |
|---|---:|
| Supported ingredients | 924 |
| Trained but unsupported produce | 1,270 |
| Unseen produce | 726 |
| Unfamiliar food | 200 |
| Non-food | 200 |

The developers' review recalculated decoded fingerprints for all 3,320 files and checked the unchanged file hashes, current roster overlap, 78,156 locally available historical digests and 576 procedural controls. No new overlap was found in the available references. The coverage count does not include decoded or perceptual Phase 5 unknown-image fingerprints, and only the aggregate receipt is available for the earlier 836-photo Phase 6 independent run. Those gaps prevent a comprehensive historical clearance. Pretraining-source membership is also unknown. No new data was acquired.

The food and non-food pool contains one image from each of 400 filename-derived groups. The publisher labels remain provisional. An AI-assisted thumbnail review checked all 39 ginger rows and spotted at least four that appear to show other subjects, including wooded scenes, citrus and pineapple. One additional row was indeterminate. A deterministic sample of 20 food, 20 non-food and eight garlic thumbnails showed mixed food and people scenes, mixed ingredients and substantial garlic pixelation. The 39 ginger labels are 21 short of the original minimum even before label-quality exclusions. All 3,320 rows were retained exactly as authorized. The private spot-check notes record row identifiers without changing labels. Sample containers and image-level source limitations are in the [original audit](EXTERNAL-VISION-REVIEW.md).

## Measurement and evidence

Cross-entropy and macro classification metrics use the 2,194 photos with trained label annotations. Macro scores cover represented labels. Supported recognition uses an unrestricted 51-way prediction on the six supported labels. Accepted accuracy is conditional on acceptance. Coverage and false acceptance use the full applicable denominators. Frozen decisions use single-image CUDA inference and the original calibration. The latency percentile includes decode, preprocessing, inference, and recording the output and embedding, excluding file reads and pooled confidence calculation.

Both approved baselines ran on the same images. V4 uses correctly accepted supported cases, compares against the best approved baseline, and requires positive discordant wins with exact two-sided McNemar p < .05. Head-to-head tests use paired forced trained-class predictions, correctly accepted supported decisions and unsupported rejections. Reported p-values are unadjusted. Wilson intervals describe the observed denominators. Unknown capture-session dependence and source label error are not modeled by those intervals. Comparisons with development validation and protected Dataset 1 are descriptive because cohorts differ.

| Measurement | DINOv2-S Adapted | EfficientNet-B0 |
|---|---:|---:|
| Selected epoch | 10 | 10 |
| Training accuracy / training loss at selection | 97.14% / 0.5058 | 96.05% / 0.5933 |
| Development validation accuracy / loss | 94.28% / 0.2546 | 90.25% / 0.3891 |
| Protected Dataset 1 accuracy / loss | 90.79% / 0.3662 | 84.92% / 0.5713 |
| External trained-class accuracy / loss | 83.18% / 0.6164 | 72.56% / 1.0610 |
| External macro precision / recall / F1 | 93.58% / 82.01% / 84.72% | 88.64% / 71.69% / 75.65% |
| Forced supported recognition | 668/924 (72.29%) | 518/924 (56.06%) |
| V1 combined unsupported false acceptance, ≤5% | 45/2,396 (1.88%), met | 81/2,396 (3.38%), met |
| V2 supported coverage, ≥70% | 676/924 (73.16%), met | 534/924 (57.79%), missed |
| V3 accepted supported accuracy, ≥95% | 664/676 (98.22%), met | 510/534 (95.51%), met |
| V4 improvement over colour/texture, paired p <.05 | 529 wins, 0 losses, p = 1.14 × 10⁻¹⁵⁹, met | 385 wins, 10 losses, p = 5.78 × 10⁻¹⁰⁰, met |
| Trained unsupported produce false acceptance | 4/1,270 (0.31%) | 2/1,270 (0.16%) |
| Unseen produce false acceptance | 2/726 (0.28%) | 2/726 (0.28%) |
| Unfamiliar-food false acceptance | 31/200 (15.50%) | 51/200 (25.50%) |
| Non-food false acceptance | 8/200 (4.00%) | 26/200 (13.00%) |
| Unfamiliar food and non-food combined | 39/400 (9.75%) | 77/400 (19.25%) |
| Single-image p50 / p95, RTX 3050 Ti Laptop | 30.38 / 47.58 ms | 34.43 / 53.11 ms |

DINOv2-S won the direct paired comparison for correctly accepted supported images (190 wins, 36 losses, p = 1.80 × 10⁻²⁶), forced trained-class recognition (290 wins, 57 losses, p = 1.03 × 10⁻³⁸), and unsupported-image rejection (67 wins, 31 losses, p = .000355). Both exceeded the archived Phase 5 CNN baseline. The lower pooled false acceptance is influenced by 1,996 produce photos. Performance on unfamiliar food remains substantially weaker than the pooled rate. Eggplant coverage was 45/187 for DINOv2-S and 14/187 for EfficientNet-B0. DINOv2-S recognized 28/39 ginger-labeled images and EfficientNet-B0 recognized 22/39, with source-label uncertainty in the denominator. The lower external accuracy and higher cross-entropy are consistent with a harder source mixture. They do not isolate overfitting from dataset composition or label quality.

**Recommendation.** Prioritize DINOv2-S Adapted for a future fresh independent evaluation. It met the numerical thresholds on the combined developer roster and returned 154 more correct accepted supported answers. Keep EfficientNet-B0 as the CNN comparison. It missed supported coverage and accepted more unfamiliar food and non-food images. Both remain disabled. Numerical performance on this developer study leaves formal independent acceptance pending.

The private evidence directory `C:/Platera-review/phase6-vision-external-v1/developer-evidence-v2` contains the 15-page PDF, eight high-resolution PNGs, nine CSVs and JSON metrics. The sibling `developer-run-v1` directory contains the measured aggregate and separate developer exposure and authorization receipts. The developer label audit remains in the private work directory. No row-level material or evaluation images are published in Git.

## Reproduction

```powershell
$visionPython = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$visionCode = 'ai-service/experiments/phase6'
$visionPrivate = '<private external work directory>'
$visionReceipt = 'd0ce490d053fc48ccad4b067a1aa9d3abd5575274964968ebfe4152bfae68fe3'
& $visionPython "$visionCode/multiclass_external_developer.py" --proposal "$visionPrivate/audit-v4-reproducible/external-review-manifest.json" --authorization "$visionPrivate/developer-authorization-v1.json" --fingerprints "$visionPrivate/external-fingerprints-for-private-overlap.json" --references "$visionPrivate/prior-reference-fingerprints.json" --frozen artifacts/phase6-multiclass/frozen-v1 --baseline-bundle artifacts/phase6/candidate-bundle-v4 --out "$visionPrivate/developer-run-v1" --manifest-sha256 $visionReceipt
& $visionPython "$visionCode/multiclass_external_report.py" --results "$visionPrivate/developer-run-v1/external-aggregate.json" --dataset1 artifacts/phase6-multiclass/dataset1-final-results-v1/dataset1-aggregate.json --audit-summary "$visionPrivate/audit-v4-reproducible/audit-summary.json" --provenance "$visionPrivate/developer-report-notes-v1.json" --frozen artifacts/phase6-multiclass/frozen-v1 --out "$visionPrivate/developer-evidence-v2"
```

Preserve the original run output. Use the second command with a new output directory to render the same evidence again without running inference.
