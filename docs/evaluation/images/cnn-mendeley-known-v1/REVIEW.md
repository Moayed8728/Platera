# Evidence review: ingredient CNN, 25 December 2026

> This page covers the first candidate. The later rejection method has its own [revision 2 review](OOD-GATE-V2-REVIEW.md).

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40); model from COG-006 [#25](https://github.com/Moayed8728/Platera/issues/25), trained by Moayed Mohamed. Checked by Omar Elnamla with AI assistance (Claude Code). The model, its threshold and its code were not changed. **Neither the protected known-class test nor an OOD set was opened or scored.**

## Result

- **The records are consistent.** All 24 checks passed for the CNN and the ANN/DNN: checksums, split hashes, metrics recomputed from the counts, and "test not scored" flags.
- **The unknown-image rejection does not work well enough to use.** The calibrated candidate named a vegetable for 275 of 600 generated images that contain none.
- **Nothing unsafe is live.** The default manifest still answers "unknown" for every image, and no endpoint uses this model.

## Rejection probe

The images are generated from a fixed seed: 100 of each kind.

| Image | Accepted as a vegetable | Mostly as |
|---|---|---|
| Pixel noise | **100** | potato (100) |
| Random rectangles | **68** | brinjal (57) |
| Two-colour gradient | **56** | brinjal (51) |
| Flat colour | **51** | potato (24), brinjal (23) |
| Flat grey | 0 | — |
| Blurred noise | 0 | — |

**Why it matters.** The threshold was chosen so that at most 5% of onion and chilli image groups are accepted. It was 4.95% on those images. It does not carry over to other images, because the network can be more certain about noise than about a real carrot. A stricter threshold will not help: pixel noise had a median confidence of 1.0.

**What the probe does not show.** These are not photographs, so 275 of 600 is not an error rate for real use. The probe can show that rejection fails, not that it works. It must not be used to tune the threshold.

## Reading the published figures

| Figure | Value | Note |
|---|---|---|
| Known-class accuracy, validation | 0.980 on 1,190 images | From always taking the top class, without rejection |
| Accepted with the candidate threshold | 360 of 1,190 (30.3%) | About 70% of real vegetable photos get "not sure" |
| Unknown groups accepted | 66 of 1,333 (4.95%; 95% interval 3.9–6.3%) | The interval crosses the 5% cap, and the threshold was chosen on these images, so expect more on new ones |
| Baseline, colour histogram | 0.874 accuracy | Colour alone explains much of the result. One source with similar photos makes this task easier than a kitchen |

Capture sessions are unverified for every image, so near-identical photos of one vegetable may sit in both training and validation.

## Suggestions for Moayed

1. Keep `productionActivation: WITHHELD` and do not enable the validation candidate in Phase 4.
2. Give the network examples of "none of these" while training, such as noise, plain surfaces and other food, or use a rejection score other than the top probability. Either needs a new version and calibration.
3. Use several kinds of unknown images for calibration, not only onion and chilli.

## Before the final test

- Omar Elnamla confirms in person the two approvals that the records report through Moayed: the split at `481b45a` and the onion and chilli pool. Neither has a signature.
- An OOD set from a **different source** is [collected](../OOD_COLLECTION.md) and frozen.
- The [final test protocol](../../FINAL_TEST_PROTOCOL.md) is accepted: threshold, methods, metrics and who runs it. It also says how a revised rejection method will be reviewed. If the rejection method changes first, score the new version, not this one.

## Not verified

The images and the lists of which image is in which split are on Moayed's machine. Image checksums, grouping and the calibration scores were not recomputed.

## Reproduce

```sh
uv run --no-project --python 3.12 python scripts/verify_model_evidence.py
uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --out <new file>.json
```

Records: [evidence checks](../../model-evidence-2026-12-25.json), [probe](generated-rejection-probe-2026-12-25.json).
