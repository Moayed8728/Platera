# Phase 6 monitored semantic matching study

Refs #43. This follow-up compares locally executed multilingual E5 Small and Base with trained ANN and DNN heads. Data preparation, code, authored language controls and analysis used AI assistance. The historical independent benchmark, its thresholds and receipts remain the separate acceptance record.

## Local thermal monitoring

The HP Victus exposes a Ryzen 7 6800H and RTX 3050 Ti Laptop GPU with 4,096 MiB VRAM. CPU-package WMI access was denied. OMEN Gaming Hub is installed and HP documents its System Vitals temperature display. No supported continuous export was established from the installed app. HWiNFO supports sensor CSV logging and the existing package-temperature input remains compatible. No hardware-monitor driver, firmware setting, fan policy, or machine-wide power limit was changed. [HP System Vitals](https://support.hp.com/au-en/document/ish_4052969-4031879-16) · [HWiNFO sensor logging](https://hwinfo.com/forum/threads/is-it-possible-to-log-the-values-of-a-given-item-over-a-period-of-time-and-then-export-them-into-a-spreadsheet-that-could-be-made-into-a-graph.7693/)

The explicitly enabled fallback reads Windows ACPI zone temperatures, passive limits, and throttle reasons. Those readings are platform telemetry. CPU package temperature remains unavailable. The runner limits its process affinity to four logical processors and Torch to two CPU threads. It samples about every five seconds, records CPU and GPU utilization and available RAM and VRAM, and takes one machine-local training lock. It stops immediately for ACPI throttling, a passive limit below 100%, a zone at 75 °C, GPU temperature at 83 °C, or available RAM below 2 GiB. A platform zone at 68 °C, CPU utilization at 75%, GPU temperature at 77 °C, RAM below 4 GiB, or above 88% VRAM use are sustained stop signals. These are conservative experiment limits. Firmware protections remain in control. [Microsoft ACPI thermal zones](https://learn.microsoft.com/en-gb/windows-hardware/drivers/bringup/acpi-defined-devices)

The two sweeps ran one GPU workload at a time with a microbatch of 16, mixed precision, and accumulation of two. Embeddings are cached atomically and real per-epoch checkpoints permit restart. The recovery code recomputes a malformed old cache entry. CPU-only dataset preparation and artifact rendering are lightweight and do not execute a GPU model.

## Corpus and models

Manifest SHA-256 `0adc3bd6d0a0255c43bd0eeb8444667de5edda8e95fb8347e0b4f985e3fd220d` identifies 1,554 training, 458 selection, 404 calibration, and 279 benchmark cases. Train positives cover all 48 ingredient IDs. Training has 94 explicitly Malay and 53 mixed-language examples, up from 39 and five. The developer benchmark contains 17 Malay and 17 mixed-language cases. Those benchmark language slices are authored controls and do not substitute for genuine fresh regional grocery coverage.

Seven nonduplicate Wordnet Bahasa terms survived the culinary-sense crosswalk and duplicate filtering. Other additions are authored ingredient descriptions and multilingual scenario families partitioned before fitting. The earlier 241 USDA rows stay source-held-out. The Wordnet export is MIT, pinned at `406bf83b3c507a3d1f26e88252d5d66893fd36bf`, SHA-256 `6d672be825026e45d175f1927edad4d9a28f9037fe4a933ca2eba2b5a0ff1888`. Original product and ontology titles retain their source-derived or weak-label designation. [Wordnet Bahasa package](https://github.com/omwn/omw-data/tree/406bf83b3c507a3d1f26e88252d5d66893fd36bf/wns/msa)

Both encoders used pinned local weights, symmetric E5 query prefixes, attention-mask mean pooling, and L2 normalization. Base is MIT, revision `d128750597153bb5987e10b1c3493a34e5a4502a`, weight SHA-256 `a18a44fad1d0b46ded15928144138cff1135d5cc8233bdd90be5f18822de09a7`. Their weights were frozen. The linear baseline, two ANN widths, and two deeper residual DNN configurations share feature definitions, partitions, seed, stopping, and calibration rules. Training uses dense, sparse, fuzzy and within-family negatives only from the training partition. Selection uses held development cross-entropy. [E5 Base model card](https://huggingface.co/intfloat/multilingual-e5-base) · [E5 Small model card](https://huggingface.co/intfloat/multilingual-e5-small)

The separate symbolic overlay can reject explicit unsupported product roles and ask on identifiable alternatives. It does not change learned weights or thresholds. Its outcomes are development diagnostics outside the live API.

## Measured decisions on 279 shared development cases

| Candidate or reference | Exact correct | Supported correct | Unsupported false accepts | Correct ASK |
|---|---:|---:|---:|---:|
| E5 Small ANN-96 selected | 206 (73.84%) | 86/136 | 13/133 (9.77%) | 0/10 |
| E5 Small DNN-96 selected | 201 (72.04%) | 80/136 | 12/133 (9.02%) | 0/10 |
| E5 Base ANN-96 validation winner | 187 (67.03%) | 63/136 | 9/133 (6.77%) | 0/10 |
| E5 Base DNN-64 validation winner | 197 (70.61%) | 78/136 | 14/133 (10.53%) | 0/10 |
| E5 Small dense similarity | 168 (60.22%) | 39/136 | 4/133 (3.01%) | 0/10 |
| RapidFuzz | 189 (67.74%) | 74/136 | 18/133 (13.53%) | 0/10 |
| BM25 | 178 (63.80%) | 52/136 | 6/133 (4.51%) | 3/10 |
| Archived ANN with frozen thresholds | 179 (64.16%) | 71/136 | 25/133 (18.80%) | 0/10 |
| Archived DNN with frozen thresholds | 182 (65.23%) | 74/136 | 25/133 (18.80%) | 0/10 |
| Archived E5 logistic baseline | 183 (65.59%) | 99/136 | 49/133 (36.84%) | 0/10 |

The selected ANN and DNN reached exact-label macro F1 of .594 and .570, weighted F1 of .693 and .668, and supported top-three retrieval of 96.32% and 94.85%. The ANN's benchmark accuracy had a Wilson 95% interval of 68.38–78.64%. The DNN's interval was 66.50–76.98%. The ANN improved over RapidFuzz on the same cases (36 discordant wins, 19 losses, exact two-sided p=.0300). The DNN's improvement over RapidFuzz was inconclusive (30 wins, 18 losses, p=.1114). Each recovered head improved over its corresponding archived head (ANN p=.00244, DNN p=.01635). Direct ANN versus DNN accuracy was inconclusive (p=.3323). These tests are exploratory and unadjusted.

Validation selected E5 Small for both families at epochs 21 and 36. E5 Base DNN-96 scored 207/279 on the benchmark but had a higher selection loss than the winning Small DNN. The benchmark score was not used to select the checkpoint. Base's measured sweep also used more VRAM. The maximum GPU temperatures were 45 °C for Small and 44 °C for Base. Maxima for ACPI platform zones were 47.05 °C and 50.05 °C. Peak measured VRAM was 595 and 687 MiB, respectively. Minimum available RAM was 12.00 and 11.36 GiB. These reflect observed development runs on the connected hardware.

Both frozen heads still miss the 95% development goal and the 2% unsupported-acceptance target. Even the original 80% accuracy and 5% false-acceptance numerical references are unmet on this roster. Source-specific and language slices are in the workbook and study JSON. The ANN got 6/17 Malay and 5/17 mixed-language cases right. The DNN got 7/17 and 5/17. It is not yet reliable for regional product matching.

## Symbolic safety diagnostic and recommendation

On the shared 279 cases, the overlay raised the ANN to 212/279 and the DNN to 207/279. Both answered 4/10 ASK cases. Unsupported false acceptance remained 11/133 (8.27%) and 10/133 (7.52%), respectively. On 36 separately authored controls, both heads improved from 18/36 to 28/36, with 8/9 correct clarifications and 1/12 unsupported accepts. Paired p=.00195 on that small purpose-built set. Warm local single-query median latency was 32.30 ms for the ANN and 33.92 ms for the DNN, including E5, catalogue feature extraction, scoring, and the rule pass. These controls exercise the rule behavior. They do not establish field generalization.

Prioritize the E5 Small ANN with the bounded overlay as the next development candidate. Preserve the deeper E5 Small DNN as the learned comparison. The ANN won numerically on overall decisions and had a measurable advantage over RapidFuzz, while retaining the smaller head. Neither model is ready for activation. The existing independent protocol remains required, with unresolved rejection and multilingual performance to address before an independent acceptance request. Operating curves describe measurement trade-offs and did not change the frozen thresholds.

| Frozen artifact | SHA-256 |
|---|---|
| E5 Small ANN-96 weights | `cbf779fc18b59c83f0e9292a2704eb8990792b614a9a648ea94bf35de81b1379` |
| E5 Small ANN-96 receipt | `8a7a690aa9c1ac0cad2fd74de74b164ba97981e87ed7d30ebbd4b938abd5785c` |
| E5 Small DNN-96 weights | `e500b988abbd8025273b3944559e0420c82f632a3bb7d8a6460ef3d1945af328` |
| E5 Small DNN-96 receipt | `7aa208e5ed3bf3cc38a6ebc33a7d933aef8413f292e969d44c8fb3c5c05b33a3` |

## Reproduction

Original model weights, checkpoints, labels, decision arrays and manifests stay local under `C:/Platera-review/phase6-semantic-matching-v1`. The study and operating diagnostics export only aggregate measurements; the archived reference decision file remains private. Use fresh output directories when reproducing a complete run and the same directory to resume a partial training configuration.

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/recovery'
$work = 'C:/Platera-review/phase6-semantic-matching-v1'
$bundle = 'artifacts/phase6/candidate-bundle-v4'
$data = "$work/semantic-data-v3.json"
& $ml "$src/semantic_data.py" --regional artifacts/phase6-readiness/regional-matching-v1.json --sr "$work/sr-legacy-2018.zip" --foundation "$work/foundation-2026.zip" --wordnet "$work/wordnet-bahasa/wn-data-zsm.tab" --out $data
& $ml "$src/semantic_train.py" --data $data --e5 "$bundle/pretrained/e5" --platform-thermal --out "$work/monitored-small-expanded-v1" --device cuda --batch 16 --accumulate 2 --epochs 44 --patience 7
& $ml "$src/semantic_train.py" --data $data --e5 "$work/e5-base" --encoder-receipt "$work/e5-base/encoder-receipt.json" --platform-thermal --out "$work/monitored-base-expanded-v1" --device cuda --batch 16 --accumulate 2 --epochs 44 --patience 7
& $ml "$src/semantic_legacy_reference.py" --data $data --bundle $bundle --out "$work/legacy-reference-expanded-v1"
& $ml "$src/semantic_study.py" --data $data --runs "$work/monitored-small-expanded-v1" "$work/monitored-base-expanded-v1" --legacy "$work/legacy-reference-expanded-v1/report.json" --out "$work/final-study-v1"
& $ml "$src/semantic_challenge.py" --data $data --frozen "$work/final-study-v1/frozen" --small "$bundle/pretrained/e5" --base "$work/e5-base" --out "$work/final-challenge-v1"
& $ml "$src/semantic_operating.py" --data $data --study "$work/final-study-v1" --legacy "$work/legacy-reference-expanded-v1" --small-run "$work/monitored-small-expanded-v1" --base-run "$work/monitored-base-expanded-v1" --out "$work/final-operating-v1"
& $ml "$src/semantic_checks.py"
```
