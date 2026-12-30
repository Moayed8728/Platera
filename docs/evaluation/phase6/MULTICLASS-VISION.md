# Phase 6 multiclass camera recovery

Refs #25 and #43. AI assistance prepared the offline pipeline, tests and evidence under Moayed’s direction. No independent judgment or activation approval is represented here.

[Completed measurements and frozen checksums](multiclass-v2/RESULTS.md)

## Development corpus and provenance

| Local source | Development scope | Provenance and reuse |
|---|---|---|
| `Vegetable Recognition Dataset` | Original eight-category Mendeley V1 from the authorized local extraction. The publisher’s folder names are historical layout. PLATERA’s own previously sealed Phase 5 subset remains excluded. | [Publisher, DOI 10.17632/chv7dmvtfm.1](https://data.mendeley.com/datasets/chv7dmvtfm/1), CC BY 4.0. Credit AKSHAT karwal, Avantika Som, Aryan Singh Patel and Divesh Sisodia. |
| `final_dataset` | Six locally supplied categories from `train` and `val`. Filenames include timestamped photos and frames. | Original publisher, creators and reuse licence could not be established from the supplied tree. Used for the lead-authorized local development study. Document clearance before distributing the data or derived weights. |
| `archive (2)` | 50 locally supplied categories from `train` and `validation`. Class labels, folder names and counts match the documented Kaggle dataset. | The [publisher lists CC0](https://www.kaggle.com/datasets/youssefsalahzakria/fruit-and-vegetables-classification). An [independent project](https://github.com/aseemlais/Pytorch-Transfer-Learning) links the same archive through its notebook and reports the matching folder counts. The catalogue licence does not establish the provenance of every individual photograph. |

The import allowlist names three fixed roots and their development subfolders. It never discovers the locations of the two newly sealed test sets or reads third-party archive binaries. Only existing historical membership and image-fingerprint metadata are used for exclusions. The importer skips matching Mendeley filenames before decoding, also excludes matching SHA-256 before decoding and rejects decoded visual matches before training. A filename match is conservative because the publisher reused numbering. Train, selection validation and calibration divide the eligible local corpus into approximate 87.5%, 6.25% and 6.25% shares. Connected groups take precedence over ratios.

The taxonomy maps Brinjal to Eggplant, Raddish to Radish, Chilli Peper to Chilli Pepper, and Jalepeno to Jalapeño. Corn and sweet corn, Capsicum and paprika, chilli pepper and jalapeño, and squash and pumpkin keep their source distinctions. Corn and sweet corn have particularly difficult label disagreement. Connected groups with conflicting labels are quarantined without guessing which label is correct. An authorized label reviewer can revisit those groups under a separately versioned corpus.

SHA-256 compares source bytes, a second digest compares decoded EXIF-oriented RGB pixels, and a 64-bit difference hash with a distance of three checks near copies and horizontal mirroring. The RGB mean-colour check reduces accidental visual matches. Camera timestamps and recognizable augmentation suffixes link additional related images. The pipeline retains distinct views together and collapses pixel-identical copies. Crop changes, rotations, different angles and missing capture identifiers can still hide related images. The grouping is not proof of specimen- or session-level independence.

## Measured corpus

| Source | Listed images | Training | Validation | Calibration | Retained classes |
|---|---:|---:|---:|---:|---:|
| Mendeley V1 | 8,310 | 5,915 | 426 | 426 | 8 |
| Local six-class set | 4,581 | 2,831 | 712 | 310 | 6 |
| Kaggle 50-class set | 58,736 | 47,309 | 3,406 | 3,402 | 50 |
| **Unified** | **71,627** | **56,055** | **4,544** | **4,138** | **51** |

The retained 64,737 images occupy 49,589 intact groups. Every development split includes all 51 labels. The largest group holds 605 views. The final shares are 86.59% training, 7.02% validation and 6.39% calibration. The 6,890 exclusions comprise 4,982 pixel-identical copies, 439 rows in conflicting-label groups, 1,466 historical filename, exact or visual guard matches, and three multiframe files disguised by a JPG suffix. Three single-frame GIFs were retained. Counts associated with exact, perceptual and capture links can overlap. Corn and sweet corn account for 331 conflicting rows, leaving only four sweet-corn images across all three splits.

Median retained dimensions are 128×128 for Mendeley, 200×200 for the local six-class set and 274×250 for the Kaggle set. The respective largest widths are 128, 4,624 and 7,360 pixels. The fixed input preprocessing standardizes size while preserving the subject’s aspect ratio. Size variation alone does not establish photographic diversity or independence.

The development manifest SHA-256 is `4d275e432efb35b6e61adb22de7df2bdb7d852430846b2ca0fbe978856252c28`. The normalized local pixel cache SHA-256 is `fcae813c7335774eaf324cc1a1d7b23aa727fe314230c55857502bf28455fcd5`. There is no additional final test partition.

## Training and measurements

The six experimental architectures share one multiclass target and one grouped development corpus. All eligible training rows contribute to every training epoch. Class and source frequencies contribute tempered loss weights. Images use EXIF-corrected RGB, aspect-preserving padding to a 168-pixel square, a documented per-model input size and ImageNet channel normalization. Image-based training uses horizontal flips, framing and illumination jitter, label smoothing, dropout, AdamW, weight decay, cosine learning-rate schedules, and validation macro F1 checkpoint selection with early stopping. Frozen feature heads are trained on cached, deterministic image features. Partial adaptation updates the last transfer backbone block and its final normalization or convolution as applicable. Full pretrained fine-tuning and a larger input sweep are separate possibilities whose impact this comparison does not establish.

Pretrained MobileNetV3, EfficientNet-B0 and DINOv2-S weights come from pinned local safetensors. The model cards list Apache 2.0 for [MobileNetV3](https://huggingface.co/timm/mobilenetv3_small_100.lamb_in1k), [EfficientNet-B0](https://huggingface.co/timm/efficientnet_b0.ra_in1k) and [DINOv2-S](https://huggingface.co/timm/vit_small_patch14_dinov2.lvd142m). The reports record the exact revisions and hashes, package versions, source hashes, architecture, checkpoints, device, durations and metrics.

Training loss is sampled, class/source-weighted cross-entropy with label smoothing. Validation loss is ordinary multiclass cross-entropy. Training accuracy is measured on the training inputs presented during that epoch. Evaluation retains precision, recall, F1, confusion matrices and per-source and per-class support. The source-removal control trains frozen-feature heads with and without each source and related groups, then scores the same shared-label images for each comparison. It estimates transfer between these datasets only.

The original six labels remain the only application-compatible suggestions. The expanded classifier can identify other trained classes in the development evaluation. A prediction outside the six supported classes cannot become a catalogue suggestion. Within the six classes, temperature, maximum softmax probability, energy and class-prototype similarity are compared on one calibration block. A separate group-disjoint block checks the selected thresholds. Actual non-catalogue produce and generated unfamiliar-image controls are reported separately. The generated controls cannot measure genuine arbitrary-object rejection.

## Reproduction

Use the locked Phase 6 experimental environment. From the repository root on the development machine, the local commands are:

```powershell
$mcPython = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$mcCode = 'ai-service/experiments/phase6'
$mcArtifacts = 'artifacts/phase6-multiclass'
$mcCorpus = "$mcArtifacts/corpus-v2"
$mcTrain = "$mcArtifacts/training-v2"
& $mcPython "$mcCode/multiclass_corpus.py" --datasets 'C:/PLATERA-Datasets' --historical-memberships 'C:/Platera-review/mendeley-v1-split-proposal/memberships.json' --historical-audit 'C:/Platera-review/mendeley-v1/audit-rows.json' --historical-quarantine 'C:/Platera-review/mendeley-v1-split-proposal/quarantine.json' --out $mcCorpus
& $mcPython "$mcCode/multiclass_train.py" --corpus $mcCorpus --out $mcTrain --models dino-frozen dino-adapted efficientnet-b0 mobilenetv3 custom-cnn custom-improved --dino 'artifacts/phase6-readiness/dinov2/model.safetensors' --efficientnet-b0 'artifacts/phase6/candidate-bundle-v4/pretrained/efficientnet-b0/model.safetensors' --mobilenetv3 'artifacts/phase6/candidate-bundle-v4/pretrained/mobilenetv3/model.safetensors' --epochs 9 --head-epochs 18 --finetune-epochs 3 --batch 96 --patience 4
& $mcPython "$mcCode/multiclass_evaluate.py" calibrate --corpus $mcCorpus --candidate "$mcTrain/<candidate>"
& $mcPython "$mcCode/multiclass_report.py" source-probe --corpus $mcCorpus --features "$mcTrain/features-dino-04d27f3400d0/frozen-features.npz" --out "$mcArtifacts/source-probe-v2.json"
& $mcPython "$mcCode/multiclass_report.py" compare-baseline --corpus $mcCorpus --candidate "$mcTrain/<candidate>" --datasets 'C:/PLATERA-Datasets' --out "$mcArtifacts/baseline-comparison.json"
& $mcPython "$mcCode/multiclass_report.py" profile --corpus $mcCorpus --training $mcTrain --out "$mcArtifacts/timing-v2.json"
& $mcPython "$mcCode/multiclass_report.py" report --corpus $mcCorpus --training $mcTrain --source-probe "$mcArtifacts/source-probe-v2.json" --out "$mcArtifacts/evidence-v2"
& $mcPython "$mcCode/multiclass_checks.py"
```

Commands that create new evidence require fresh output locations. Install or rebuild the experimental environment from its lock with `uv sync --directory ai-service/experiments/phase6 --locked --extra vision` if needed. For existing production-adapter regression checks, use the main AI service environment. The first corpus pass omitted the GIF format. The final importer includes single-frame GIFs and rejects multiframe images. The final run can reuse frozen embeddings for unchanged input hashes from the first pass, since the retained images use the same preprocessing and backbone.

## Protected evaluation instructions for the independent evaluator

The later [Dataset 1-only review and scoring procedure](DATASET1-PROTECTED-REVIEW.md) supersedes the two-dataset run for this recovery. The original recipe below remains part of the frozen evidence.

Run only after Moayed authorizes access, confirms the frozen receipt checksum, assigns the approved baseline and provides the two sealed folders. Keep the leakage manifest, receipts and predictions in the reviewer’s private directory. The audit compares byte, pixel and near-image fingerprints against development inventory and flags collisions between the two test folders. If the preflight says `REVIEW_REQUIRED`, stop before scoring. Reconcile affected rows and document the reviewed manifest through the approved protocol. Do not edit a manifest to clear a collision without reviewer evidence.

```powershell
$mcFrozen = '<path to frozen candidate>'
$mcSealedOne = '<authorized test dataset 1 path>'
$mcSealedTwo = '<authorized test dataset 2 path>'
$mcPrivate = '<private evidence directory>'
$mcFrozenDigest = '<authorized SHA-256 of frozen receipt.json>'
& $mcPython "$mcFrozen/multiclass_evaluate.py" audit-protected --authorized --development-manifest "$mcCorpus/manifest.json" --dataset-1 $mcSealedOne --dataset-2 $mcSealedTwo --out "$mcPrivate/audited-test.json"
$mcTestDigest = '<reviewed SHA-256 of audited-test.json>'
& $mcPython "$mcFrozen/multiclass_evaluate.py" score-protected --authorized --bundle $mcFrozen --receipt-sha256 $mcFrozenDigest --test-manifest "$mcPrivate/audited-test.json" --test-manifest-sha256 $mcTestDigest --dataset-1 $mcSealedOne --dataset-2 $mcSealedTwo --baseline-predictions "$mcPrivate/approved-baseline.json" --device cuda --out "$mcPrivate/independent-scored-once.json"
```

The baseline evidence pairs decisions in the audited manifest order under `testManifestSha256` and `applicationCorrect` (an array of JSON booleans). The runner scores dataset 1, dataset 2 and their combined results. Trained labels contribute to closed-set multiclass loss and metrics. Truly unfamiliar labels are counted separately for application-level rejection. The application acceptance gates remain accepted known-image accuracy ≥95%, known-image coverage ≥70%, unsupported/unknown false acceptance ≤5%, and significant improvement over the approved baseline. The paired comparison reports discordant wins/losses and the exact two-sided McNemar p-value. The independent reviewer applies the frozen protocol and checks identifiability, lineage and any unresolved sample dependence before authorizing a conclusion.

The candidate remains disabled throughout independent evaluation. No protected test results are part of this development record.
