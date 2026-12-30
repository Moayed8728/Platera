# Phase 6 semantic matching recovery

The initial sensor preflight and lexical comparison are historical. The [monitored neural-head study](SEMANTIC-RECOVERY-RESULTS.md) records the fallback, expanded data, and new candidates.

Refs #43. This isolated development branch records the design, corpus, measured lexical references, and training preflight. No new neural checkpoint, protected matching result, or model activation is claimed. AI assistance was used for implementation, source-rule design, authored controls, and analysis. Vision evidence and all prior matching artifacts are retained.

## What failed previously

The independent results were ANN 207/405 (51.1%), DNN 205/405 (50.6%), and RapidFuzz 200/405 (49.4%). The ANN and DNN incorrectly accepted 43/154 and 38/154 unsupported names. The existing procedure found no reliable superiority over RapidFuzz. Their precision/recall figures and published thresholds remain as recorded. [Independent ANN result](ann-20261229-risk2-v1-acceptance.md) · [Independent DNN result](dnn-20261228-risk2-v1-acceptance.md)

The failure analysis confirms a distribution gap. Exact canonical strings appeared in 133/197 practice positives and 51/231 independent positives. All practice strings had quantities, compared with 16/405 independent strings. A flavour or seasoning cue appeared in 99/111 practice negatives and none of the 154 independent negatives. ANN and DNN got only 19/146 and 17/146 independently scored names with meaning-equivalent alternative wording right. They both gave the same wrong ingredient 44 times. They also lacked a working ASK outcome for 20 ambiguous cases. The results make synthetic shortcut learning and weak rejection calibration credible concerns. The aggregate comparisons establish these symptoms and distribution differences. They do not isolate an E5 defect, prove that a larger encoder will help, or determine whether model capacity caused the gap. [Failure analysis](FAILURE-ANALYSIS.md)

## Data and provenance

| Partition | Rows | Purpose |
|---|---:|---|
| Train | 1,451 | Fit heads and mine negatives |
| Select | 448 | Choose checkpoints and model capacity |
| Calibrate | 390 | Fit temperature and decision cutoffs |
| Development benchmark | 253 | Evaluate frozen development configurations |

Training retains 1,332 Open Food Facts commercial titles, 104 Wikidata ontology terms, and 15 labeled-by-author controls. Existing OFF category hints and Wikidata concept links are weak labels. They are distinct from the synthetic controls, and none is claimed independently verified. The older development regional benchmark does not enter training, selection, or calibration. The new source-held-out development benchmark retains 204 SR Legacy descriptions, 37 Foundation Foods descriptions and 12 authored controls. Only the official foundation or SR legacy food rows in each archive are considered. The other Foundation records are reference samples and acquisitions. USDA assignments are explicit conservative description rules, including unsupported prepared products. The product text comes from the source. No USDA data entered fitting or calibration. The audit excluded 11 additional high-similarity cross-partition strings and found 17 exact duplicates. Existing brand groups remain partitioned, and authored variants stay together by scenario. The string check does not establish semantic, manufacturer, or pretraining independence.

The catalogue has 48 supported ingredients. Train positives cover 22. There are 39 explicitly Malay and five mixed-language training rows. The new benchmark has only four Malay and four mixed-language controls. This is insufficient to claim multilingual or catalogue-wide robustness. A fresh Malaysian Open Food Facts probe returned eight crisps, zero entries on the selected coconut-milk and tofu pages, and HTTP 503 for milk chocolates. The snapshot added no Malay-language product-title fields or new positive evidence. It remains outside the fitted corpus. Broad categorization from packaged-food data needs stronger review, especially names that mention an ingredient other than the product's primary identity. Bulk acquisition from a local government composition service was not used because its portal did not establish a reuse permission. [FoodData Central downloads](https://fdc.nal.usda.gov/download-datasets/) · [FoodData Central terms](https://fdc.nal.usda.gov/api-guide/) · [Open Food Facts reuse](https://openfoodfacts.github.io/openfoodfacts-server/api/) · [Malaysian portal](https://myfcd.moh.gov.my/myfcdcurrent/index.php/site/get_login)

The local development manifest is `semantic-data-v2.json`, SHA-256 `e600480e6b7ae5357fada9e6a21bd06a1f505a391173e701d72de69aa56ab220`. The publisher downloads are SR Legacy CSV SHA-256 `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0` and Foundation Foods CSV SHA-256 `c3158a5d1b758f56ef20ec76d93603d2bf872e739d51f5f3079e3ef46181351a`. Raw commercial snapshots and derived content remain in the local evidence workspace. No protected evaluation rows were accessed.

## Implemented design

- `semantic_data.py` builds provenance-tracked, group-disjoint partitions before feature generation.
- `semantic_ranker.py` combines sparse BM25 scores, canonical and alias E5 similarities, projected embedding products, lexical overlap, commercial form markers, and local score gaps. Every row has 48 supported scores and two separate learned abstention logits for NO_MATCH and ASK. A flavour marker contributes only a feature. It cannot override ingredient identity by itself.
- ANN-48 and ANN-96 use one nonlinear matching layer. DNN-64 and DNN-96 use three and four nonlinear layers, with residual connections when widths agree. All share the same E5 features and partitions. The linear baseline uses the same listwise feature space. Candidates use backpropagation with AdamW, class-weighted listwise cross-entropy and, for neural heads, a bounded additional loss against confusing train-only dense, sparse, fuzzy, and family negatives. A model is selected by its selection loss before comparing benchmark measurements.
- `semantic_train.py` keeps the local frozen multilingual E5 Small at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. It uses symmetric query formatting and L2-normalized masked-mean pooling. Its checksum and MIT licensing are pinned. Feature and embedding caches keep encoder inference separate from the head sweep. E5 Base, cross-encoder reranking, and encoder fine-tuning were reviewed as possible next experiments. Their work is pending measurements and a safe training preflight. [E5 Small model card](https://huggingface.co/intfloat/multilingual-e5-small) · [E5 Base model card](https://huggingface.co/intfloat/multilingual-e5-base)
- The calibration split alone fits temperature and chooses score and ambiguity margin subject to the 2% development unsupported false-accept cap. The report separates exact ingredient accuracy and exact-label F1 from coarse outcome F1. It exports supported recognition, unsupported false acceptance, ASK accuracy, source/language results, Wilson intervals, trained-method retrieval and paired comparisons. Raw top-answer calibration error is separate from the gated outputs.

## Measured CPU references

| Method | Exact answer | Supported correct | Unsupported accepted | ASK correct | Exact-label macro F1 |
|---|---:|---:|---:|---:|---:|
| Exact canonical | 125/253 | 0/122 | 0/125 | 0/6 | .037 |
| Alias lookup | 125/253 | 0/122 | 0/125 | 0/6 | .037 |
| RapidFuzz | 182/253 | 70/122 | 13/125 | 0/6 | .539 |
| BM25 | 169/253 | 47/122 | 2/125 | 3/6 | .434 |

RapidFuzz had the highest exact-answer accuracy, 71.94%, while accepting 10.4% of unsupported items. BM25 stayed within the 2% development target on this benchmark but recognized only 38.52% of supported ingredients. Exact and alias outcomes are driven by correct rejections. These are development comparisons on publisher descriptions and authored controls, separate from the earlier protected names.

## Training safety and reproduction

The detected host was HP Victus, Ryzen 7 6800H, 31.19 GiB usable RAM with 14.07 GiB free at inspection, and RTX 3050 Ti Laptop GPU with 4,096 MiB VRAM. No GPU compute process was reported at preflight. The GPU sensor reported 47 °C and 0% utilization. The CPU package sensor returned access denied through WMI. ACPI thermal-zone readings existed, without a verified CPU package mapping. The monitored preflight refused to start before encoder initialization or training. No thermal protection or power limits were modified.

`resource_guard.py` requires a live CPU-package CSV with the selected heading and recent timestamp. It logs CPU/GPU usage and temperature, available RAM, and VRAM every five seconds while running. A host-local lock prevents concurrent matching workloads. CUDA preflight checks NVIDIA compute processes and existing GPU activity. Configured stop points include immediate 95 °C CPU, 85 °C GPU, or less than 2 GiB available RAM, and sustained 85 °C CPU, 80 °C GPU, less than 4 GiB available RAM, or above 88% VRAM use. These are workload stop points. The laptop firmware retains thermal control. Default CUDA microbatch is eight with accumulation of four and mixed precision. Embedding OOM halves the batch. Head OOM stops the run, preserving evidence for a smaller configuration. Atomic embeddings and epoch checkpoints recover completed work on a restart.

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$code = 'ai-service/experiments/phase6/recovery'
$work = 'C:/Platera-review/phase6-semantic-matching-v1'
& $ml "$code/semantic_data.py" --regional artifacts/phase6-readiness/regional-matching-v1.json --sr "$work/sr-legacy-2018.zip" --foundation "$work/foundation-2026.zip" --out "$work/semantic-data-v2.json"
& $ml "$code/semantic_evidence.py" --data "$work/semantic-data-v2.json" --out "$work/lexical-evidence-v3"
& $ml "$code/semantic_checks.py"
& $ml "$code/semantic_train.py" --data "$work/semantic-data-v2.json" --e5 artifacts/phase6/candidate-bundle-v4/pretrained/e5 --cpu-log '<live CPU-package CSV>' --cpu-column '<exact package-temperature heading>' --out "$work/monitored-training-v1" --device cuda
& $ml "$code/semantic_evidence.py" --data "$work/semantic-data-v2.json" --training-receipt "$work/monitored-training-v1/report.json" --out "$work/neural-evidence-v1"
```

Preserve existing output paths and use a new path to reproduce an immutable report. The same training configuration and output path automatically resume the last completed epoch. Seven bounded local fixtures check label rules, split leakage, explicit ASK, hard-negative mining, gradients, checkpoint resume, held-development calibration and refused telemetry. The available PDF and graphs describe measured lexical baselines. Neural curves, selected trained checkpoints and proof of improvement remain unavailable until monitoring permits training. Compare only on development data until an independent evaluator approves a fresh, protected study with the original Phase 6 acceptance criteria.
