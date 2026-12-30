# Phase 6 external vision review

Refs #43. This is the preparation record for a new one-time independent evaluation of frozen DINOv2-S Adapted and EfficientNet-B0. The approved Dataset 1 run and the historical comparisons remain separate evidence. AI assistance produced the acquisition and audit tooling and drafted the reviewer instructions. No model ran on the external sources during preparation.

## Sources and provisional coverage

| Source | Acquired | Proposed | Audit outcome |
|---|---:|---:|---|
| A, original Vegetable Image Dataset test folder | 3,000 | 2,753 | 51 prior perceptual matches and 196 members of uncertain external image groups |
| B, Nattakarn Hugging Face test split | 623 | 0 | 619 exact earlier byte matches, two prior perceptual matches and two image-integrity exclusions |
| C, Kaggle Food or Not test subset | 586 | 400 | One prior perceptual match and 185 eligible reserves. Fourteen selected members were unavailable without an unrestricted download. |
| **Total** | **4,209** | **3,153** | The proposal remains subject to independent label and leakage review. |

Dataset A's local folder matches the publisher's 15 named classes and 200 test images per class. The publisher lists CC BY-SA 4.0 and credits farm and market photography. Cite M Israk Ahmed, Shahriyar Mahmud Mamun and Asif Uz Zaman Asif, *DCNN-based vegetable image classification using transfer learning*, ICCCSP 2021, DOI 10.1109/ICCCSP52374.2021.9465499. Original publisher file-by-file hashes were unavailable. [Publisher listing](https://www.kaggle.com/datasets/misrakahmed/vegetable-image-dataset)

Dataset B was downloaded as the 291,760,607-byte test-only Parquet at revision `dcd4a762672597eb73c630fc9017e8ae93401dc7`. Its published shard SHA-256 `bd412ab49713a6685df9d50c5dbea13d90822fd040fba97426465cd6b2d194f4` verified. The 623 original member images were extracted without re-encoding. Among the 619 exact overlaps, 605 matched a retained multiclass development file. Some files also matched earlier test or quarantine records. The publisher card supplies labels and split counts, but no explicit licence was found. [Dataset card](https://huggingface.co/datasets/Nattakarn/fruit-and-vegetable-image-recognition)

Dataset C's publisher lists MIT, version 1, and states that the photos are augmented and derived from another dataset. The source collection and image-level rights are undisclosed. The test-only public index contained 10,000 files and 500 filename-declared source groups per label. The acquisition ranks these groups with SHA-256 using seed `platera-phase6-external-v1`. It ranks members within each group with the same seed, requests one version from each of the first 300 food and 300 non-food groups, and aborts an individual request if the returned type or range could be an archive. The 586 successful member transfers total 94,340,421 bytes. No full archive or training image was downloaded. The first 200 eligible per cohort enter the provisional roster, with reserves in rank order. Group identities are inferred from filenames. They do not establish the provenance of original photographs. [Publisher listing](https://www.kaggle.com/datasets/sciencelabwork/food-or-not-dataset)

Dataset A contributes 757 supported photos, 1,270 trained-but-unsupported produce photos and 726 provisionally unseen produce photos. The supported counts are carrot 187, eggplant 187, potato 185 and tomato 198. Garlic and ginger have zero proposed examples. The earlier 60-per-supported-class coverage target therefore still has shortfalls of 60 garlic and 60 ginger images. This roster cannot establish performance across all six supported ingredients. C's 200 food and 200 non-food labels remain provisional until independent semantic review. In particular, confirm that the food cohort does not contain a standalone ingredient from the 51 trained classes. Keep Nattakarn images and C's uncertain-provenance material in the private evaluation environment.

## Leakage and label review

The audit checks source-byte SHA-256 and EXIF-oriented RGB pixel digests. A 64-bit dHash distance of at most three, including reflections, flags possible near duplicates. If stored mean colour is available, each RGB mean must be within 18 levels. Confirmed historical exact overlaps are excluded. Historical perceptual matches, linked external image groups and unresolved label conflicts are quarantined. Exact external duplicates with agreement retain at most one representative. Perceptual similarity can miss large edits, changes of viewpoint and related photographs from the same capture series.

The private reference index contains 78,156 unique prior source digests. It covers the multiclass development partitions, historical Mendeley fingerprints, visual development pilots and both previous protected test-folder inputs. Phase 5 unknown-photo records supply exact digests only. The previous 836-photo Phase 6 independent run supplies an aggregate receipt locally. Elnamla must supply or privately compare the per-image fingerprints for that run and the missing Phase 5 perceptual fingerprints before declaring the overlap check complete. The private coverage table distinguishes which checks are supported for each reference cohort. Source independence from the original pretrained corpora cannot be verified here.

An additional fingerprint comparison reconstructed 576 deterministic images from earlier generated development and calibration controls. None matched a proposed row by decoded pixels or the same visual-screen rule.

The private label worksheet preserves each source string, canonical taxonomy label, proposed cohort and reviewer decision. Confirm broad labels such as bean before counting them as an unseen class. Check the C candidates individually and replace unsuitable or mislabeled examples with the next approved reserve from the same cohort. Record every change and its reason. Produce a new immutable proposal and checksum whenever rows, labels or cohorts change. Keep the original proposed file and its `REVIEW_REQUIRED` disposition.

## Approval and scoring plan

Omar Elnamla verifies the labels, full reference matching, exclusions, cohort denominators, source independence and methodology and records independent approval against the exact final manifest SHA-256. General approval of preparation or the earlier Dataset 1 manifest does not authorize this run. Approval must name both frozen candidate receipts and the full evaluation scope. Keep row-level data and the review evidence out of Git.

Measure closed-set cross-entropy and accuracy only for trained labels. Report macro precision, macro recall, macro F1 over represented labels, per-class support and scores and full 51-label confusion matrices. For the supported cohort, report forced recognition over all 51 outputs, accepted accuracy and coverage. Report false acceptance separately for trained unsupported produce, unseen produce, genuinely unfamiliar food and non-food, plus their combined unsupported denominator. Use 95% Wilson intervals for binomial rates, recording denominators and unrepresented groups. Latency is single-image p50 and p95 at frozen precision. Report by source, cohort and appropriate combined scope.

The existing V1–V4 thresholds apply. Accepted supported accuracy is at least 95%, supported coverage is at least 70%, and false acceptance is at most 5%. Use the approved colour/texture logistic baseline and archived Phase 5 CNN gate v3 on the exact same supported rows. Define the best simple method by correctly accepted supported images and use two-sided exact paired McNemar with positive wins and p below 0.05. Also report the paired CNN-versus-ViT exact test on correctly accepted supported decisions, and a separate paired comparison of forced recognition on all eligible trained-class rows. Results from absent categories remain unavailable and cannot establish acceptance coverage.

Full test curves use separately annotated final test accuracy and loss. Loss and accuracy by epoch come only from the signed training histories. Rejection and coverage graphs, confusion matrices, the PDF and numerical tables must come from the eventual authorized outputs. Both candidates remain gated.

## Reproduction

The private work area contains pinned inputs, fingerprints, acquisition inventories, all class counts and exclusions, review sheets and SHA-256 receipts. Run the new scripts using the existing Phase 6 Python environment. For Parquet extraction, install `pyarrow==20.0.0` into a separate target directory with `uv pip install --target <private-reader-directory> --no-deps pyarrow==20.0.0` and set `PYTHONPATH` to that target for the B extraction command. The frozen Python environment and locked scoring configuration remain unchanged.

```powershell
$extPython = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$extCode = 'ai-service/experiments/phase6'
$extPrivate = '<external evaluation work directory>'
$extLocalTest = '<authorized local Vegetable Images/test folder>'
& $extPython "$extCode/multiclass_external_acquire.py" a --source $extLocalTest --out $extPrivate
& $extPython "$extCode/multiclass_external_acquire.py" b --out $extPrivate
& $extPython "$extCode/multiclass_external_acquire.py" c --out $extPrivate --sample 300
& $extPython "$extCode/multiclass_external_references.py" --config "$extPrivate/prior-reference-config.json" --out "$extPrivate/prior-reference-fingerprints.json"
& $extPython "$extCode/multiclass_external_audit.py" --acquisition $extPrivate --references "$extPrivate/prior-reference-fingerprints.json" --frozen artifacts/phase6-multiclass/frozen-v1 --out "$extPrivate/audit-v1"
```

The prior-reference configuration identifies exactly which authorised local folders and metadata were read. Use a fresh audit output path when including new fingerprint evidence or changing the proposal. Do not overwrite an approved roster or a completed evaluation receipt.
