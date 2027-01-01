# External semantic matching diagnostic V2

The project lead requested an external diagnostic of the supplied checksum-locked V2 archive. The archive SHA-256 is `e0eafdf3af17840188a33d3e68f6a251f4b4a9c4eeee16c81234de7558148ed9`. All 15 listed member digests and the embedded file manifest passed. The archive also bound the original candidate bundle, selected recall policy and ontology. Both frozen class-aware nominal 4% policies and the archived Hybrid policy scored the same 792 titles. Inference received only ID and title, with reference fields used for scoring. All reference answers and all finalized records were kept.

## Measured result

| Method | Exact accuracy | Outcome macro precision | Macro recall | Macro F1 | Exact ingredient recall | Unsupported false acceptance | ASK recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ANN-48 | 481/792 (60.73%) | 68.09% | 49.75% | 44.88% | 207/350 (59.14%) | 32/306 (10.46%) | 0/136 |
| DNN-96 | 490/792 (61.87%) | 69.65% | 50.68% | 45.75% | 211/350 (60.29%) | 27/306 (8.82%) | 0/136 |
| Hybrid | 392/792 (49.49%) | 69.51% | 41.47% | 33.57% | 90/350 (25.71%) | 4/306 (1.31%) | 0/136 |

All three methods produced zero ASK answers. ASK precision is undefined and excluded from macro precision. The ASK class has reference support, so its zero F1 is included in macro F1. ANN and DNN each assigned two incorrect canonical IDs to accepted supported examples. Among accepted supported titles, exact ID precision was 207/209 and 211/213. The recall gap still comes primarily from rejected supported titles, while unsupported false acceptance increased on this external roster.

ANN gained 11.24 percentage points over Hybrid with 121 paired wins, 32 losses and Holm-adjusted exact McNemar p=2.23e-13. DNN gained 12.37 points with 123 wins, 25 losses and adjusted p=1.90e-16. The 95% analysis-family bootstrap intervals for the gains were 7.84–14.57 and 9.10–15.54 points, using 635 families and 4,000 replicates. Both neural models exceeded the official 5% false-acceptance reference, and their exact accuracy remained below the 80% reference. The diagnostic conveys no official acceptance decision. [Aggregate CSVs and checksums](../../evidence/phase6-external-diagnostic-v2)

## Comparison across rosters

| Method | Stage | Exact accuracy | Exact ingredient recall | Unsupported false acceptance | ASK recall |
| --- | --- | ---: | ---: | ---: | ---: |
| ANN | Original validation | 90.60% | 57.86% | 1.93% | 75% |
| ANN | Optimized diagnostic | 92.54% | 73.99% | 3.21% | 75% |
| ANN | External V2 | 60.73% | 59.14% | 10.46% | 0% |
| DNN | Original validation | 90.36% | 57.11% | 2.06% | 75% |
| DNN | Optimized diagnostic | 92.51% | 73.16% | 3.06% | 75% |
| DNN | External V2 | 61.87% | 60.29% | 8.82% | 0% |
| Hybrid | Previous development views | 86.04% | 32.36% | 1.74% | 75% |
| Hybrid | External V2 | 49.49% | 25.71% | 1.31% | 0% |

The original validation and optimized diagnostic are two views of the same 13,733 previously exposed weakly labeled rows. The external set has 136 ASK examples instead of 20, and its source and label mix differs. The drop in exact accuracy is not a controlled estimate of policy drift.

ANN and DNN each identified 14 of 18 Malay MATCH references exactly, as did Hybrid. Their Malay exact accuracy across all 133 rows was 75/133 for each head and 76/133 for Hybrid. The 47 mixed-language titles were all ASK, with zero correct across all methods. The 28 regional-term rows included just one MATCH. The per-language and source counts are available in the aggregate tables.

Native three-way outcome log loss was **1.4780 ANN** and **1.6502 DNN**, using the frozen temperature-scaled outcome logits before thresholds or title guards. Hybrid has no native categorical probabilities. Its native outcome log loss is therefore unavailable. These values do not share the composite training objective. Warm single-title p50/p95 latency on the local RTX 3050 Ti was **24.69/31.43 ms ANN**, **25.29/32.16 ms DNN**, and **21.62/28.59 ms Hybrid**. Each method was charged the measured shared encoding, retrieval and guard time plus its own inference and decision time for each of 792 titles.

## Label and exposure limits

The package documents AI-generated and AI-reviewed references, including 136 AI-authored ambiguities and zero human-adjudicated examples. Seven label corrections and nine preparation exclusions were frozen before this run. The delivered V2 retained roster was scored in full. The preparation audit reports no retained identity hits within its methods. Its unresolved areas include prior Windows acquisition, superseded five-source exposure, public pretraining or mirrors, missing barcode evidence and unverified semantic equivalence. Its V1 account also has 578 exclusions without itemized reasons. This diagnostic used the supplied audit without reopening protected sources or claiming independent clearance.

## Reproduction

```powershell
$py = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/combined'
$base = 'C:/Platera-review/phase6-combined-matching-v1'
$prior = 'C:/Platera-review/phase6-recall-optimization-v1'
& $py "$src/external_diagnostic.py" --archive $approvedArchive --base $base --policy "$prior/calibration-final/frozen-recall-policy.json" --prior "$prior/diagnostic/exposed-diagnostic.json" --out $localOutput
& $py "$src/external_diagnostic_report.py" --results "$localOutput/external-results.json" --out "$localOutput/report"
& $py -m pytest "$src/external_diagnostic_checks.py" -q
```

The dedicated diagnostic command is pinned to the owner-requested archive hash and does not change the protected scorer. No models, policies, ontology entries or reference answers changed during the run. AI assistance was used for tooling and aggregate reporting. This diagnostic contributes to #43 without closing it.
