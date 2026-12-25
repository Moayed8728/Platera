# Shared AI dataset and evaluation contracts — proposal

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Drafted 24 December 2026 by Omar Elnamla, with AI assistance, for **Moayed Mohamed's approval** (owner of COG-005 matching models, COG-006 CNN and shared contracts). Nothing here is approved until the table at the end records it. It proposes interfaces so COG-005/006 can build training pipelines against fixed files without waiting for the remaining data work.

## 1. Ingredient matching (COG-005 ↔ EVAL-002)

| Item | Proposal |
|---|---|
| Label definition | "Same ingredient" as in the [annotation guidelines](matching/ANNOTATION_GUIDELINES.md): usable in place of the canonical in an ordinary recipe with no safety/dietary claim. Flavoured, misleading-name, category-difference, unsupported-claim and out-of-scope items are `null` |
| Source of truth | `docs/evaluation/matching/vX.Y/dataset.json` (families → ingredients → mentions `[text, kind, note?]`, family `decoys` `[text, kind, decoyFor]`, `unknownGroups`) |
| Model input files | `pairs-{train,validation,test}.jsonl`, one JSON object per line: `pairId, split, mentionId, mention, candidateId, candidate, label (0/1), negativeType (null/hard/misleading/ordinary/unknown)` |
| Feature schema | Models consume **only** `mention` and `candidate` strings, plus anything derived from them and from train-split data. IDs, `negativeType` and `kind` are evaluation metadata and must not be features. Any added knowledge source, such as the curated alias table, is declared per experiment with its version |
| Split | Grouped by family (decoys included) and unknown group, seeded, 60/20/20 by mentions; frozen in `splits.json` with per-split SHA-256. Open choice for Moayed: keep the family split (tests unseen ingredients) or add a second per-ingredient phrasing protocol. Both can be built from the same source |
| Versioning | Semantic version in `dataset.json`; a frozen version directory is never edited. Any label change creates a new version with new hashes. Results always cite version and split hashes |
| Selection rule | Fit on train; choose thresholds, epochs and hyperparameters on validation; score test once per declared protocol name |
| Metrics | Pair accuracy, precision, recall, F1, confusion counts; mention-level accuracy with 95% Wilson interval; breakdown by `negativeType` and mention kind with denominators; p50/p95 per-pair latency with hardware |
| Prediction artifact | `docs/evaluation/matching/vX.Y/results/<method>-<date>.json` following [baselines-2026-12-24.json](matching/v0.2/results/baselines-2026-12-24.json): `protocol, datasetVersion, splitSha256, environment (commit, versions, hardware), methods.<name>.{threshold, config, validation, test}` with per-split `pair, mention, breakdown, latencyPerPair, failures`. Neural runs add `trainingCurve` (per-epoch train/validation loss as measured), `seeds` and `checkpointSha256` |

## 2. Single-ingredient image classification (COG-006 ↔ EVAL-002)

| Item | Proposal |
|---|---|
| Classes (8) | `broccoli, cauliflower, tomato, potato, red-onion, garlic, chicken-egg, fresh-red-chili`. All are in the matching vocabulary and the catalog fixtures, and they are visually distinct enough for a small CNN while including confusable pairs (broccoli/cauliflower, red onion/garlic/potato, tomato/chili) |
| Unknown set | A separate `unknown` pool (other foods, non-food, empty backgrounds, multiple ingredients). Not a training class by default; used to select and evaluate the rejection threshold |
| Image rights | Only photos taken by team members for this project of purchased produce, with no people, faces, homes or documents in frame, or openly licensed images (CC0/CC BY with attribution recorded). No scraped sets. The [unknown-photo set](images/OOD_COLLECTION.md) also contains CC BY-SA photos, for testing only and pending Moayed's acceptance. Each image records `source`, `licence`, `author` |
| Manifest | `docs/evaluation/images/vX.Y/manifest.jsonl`, one row per **original** image: `imageId, file, sha256, label (class or "unknown"), captureSession, source, licence, author, lighting, background, device, notes`. Image bytes are kept outside Git (shared drive or release asset) with SHA-256 in the manifest; only tiny synthetic test fixtures live in Git |
| Grouping | `captureSession` = one specimen/sitting/source page. Split unit = session, assigned by seeded hash toward 60/20/20 per class. Near-duplicates (perceptual-hash distance ≤ 6) must share a split, or the check fails |
| Augmentation | Train-only, generated on the fly from train images; augmented files are never stored in the manifest or the splits |
| Held-out sets | `test` (in-distribution) and `ood` (unknown pool + difficult conditions), both frozen before training |
| Metrics | Accuracy, macro-F1, per-class precision/recall, confusion matrix, unknown false-acceptance and correct-rejection rates at the validation-chosen threshold, p50/p95 latency on CPU. Compare with the image baselines on the same splits |
| Baselines (Elnamla) | Majority class; colour-histogram + logistic regression; HOG-style gradient histogram + logistic regression ([image_baselines.py](../../scripts/image_baselines.py)). These are comparisons, not a competing production CNN |

## 3. File ownership

| Path | Owner | Others |
|---|---|---|
| `docs/evaluation/matching/**`, `docs/evaluation/images/**` (datasets, datasheets, guidelines, baseline results) | Elnamla | Moayed reviews protocol; Garrah reviews catalog facts |
| `scripts/evaluation_data.py`, `scripts/image_data.py`, `scripts/matching_baselines.py`, `scripts/image_baselines.py`, `scripts/tests/**` | Elnamla | — |
| Neural training, inference, checkpoints and `ai-service/**` | Moayed | Elnamla reads predictions only |
| `docs/evaluation/**/results/<neural-method>-*.json` | Moayed writes | Elnamla reviews against this contract |
| `ai-service/uv.lock`, `ai-service/pyproject.toml` | Moayed | Baselines use their own pinned `scripts/*.py.lock`, so no ai-service lockfile change |
| `.github/workflows/foundation.yml` | Moayed | Open question: add `pytest scripts/tests` to the Cognitive job |

## 4. Delivery order

1. Matching v0.2 data, guidelines and conventional baselines: **delivered on `docs/EVAL-002`**.
2. Moayed approves or amends this contract and the split protocol, and nominates annotator B.
3. Omar completes the human label review; B labels blind; adjudication creates v0.3 if labels change, and baselines are rerun.
4. Image tooling and baselines: **delivered on `docs/EVAL-002`, without images**. Team photo collection for the 8 classes and unknown pool (target ≥ 40 originals per class in ≥ 8 sessions), then manifest v0.1 and a frozen split.
5. COG-005/006 train against the frozen splits; EVAL-001 compares neural results with these baselines.

## Approval

| Item | Approver | Date | Decision |
|---|---|---|---|
| Matching label definition, files, features, metrics | Moayed Mohamed | 25 December 2026 | Approved for preliminary ANN/DNN development using existing v0.2; independent label review remains required before assessed results |
| Split protocol (family vs phrasing) | Moayed Mohamed | 25 December 2026 | Existing v0.2 family-grouped splits approved for preliminary training; no label/split changes or held-out tuning |
| CNN classes and unknown policy | Moayed Mohamed, lead coordination packet | 25 December 2026 | Retain the existing eight-class/unknown protocol for pipeline development and team collection; external source/subtype mapping and final independently frozen image data remain subject to review; no dataset acquisition/training approval implied |
| Mendeley V1 six-class development protocol | Elnamla and Garrah, acceptance confirmed by Moayed | 25 December 2026 | Approved brinjal, carrot, garlic, ginger, potato and tomato and the 3,559/1,190/1,189 known-class partitions at [revision `481b45a`](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-CNN-LOCAL-REVIEW.md). Capture sessions remain unverified. Separate unknown validation/OOD and protected test scoring remain pending. |
| Image rights and storage | Moayed Mohamed / project lead with Elnamla's reported review | 25 December 2026 | Approved local CC BY 4.0 Mendeley V1 acquisition and the reviewed six-class development subset. Image bytes stay out of Git. |
| Six-class mapping | Garrah Thabit, acceptance confirmed by Moayed | 25 December 2026 | Approved meanings and proposed canonical mappings for the six classes at `481b45a`. This scope does not verify the remainder of the experimental matching vocabulary or add catalog rows. |

Second annotator nomination: Omar Qaid, subject to availability/acceptance and an actually blinded
annotation procedure; no acceptance or completed review is claimed. Elnamla supplies unlabeled forms,
keeps model/gold outputs hidden, records agreement and coordinates adjudication with Moayed.
See [lead coordination packet](../handovers/ADM-003-COORDINATION.md) for the exact remaining work.
