# COG-006 Mendeley known-class development model

Refs #25 and #40. On 25 December 2026, project lead Moayed confirmed Garrah Thabit's approval
of the ingredient mappings and Omar Elnamla's approval of the prepared partitions at
[review revision `481b45a`](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-CNN-LOCAL-REVIEW.md).
That approval covers the recorded known-class development protocol. It does not attest to original
capture-session independence or completion of human matching annotations.

The six classes are brinjal, carrot, garlic, ginger, potato and tomato. 3,559 training images,
1,190 known validation images, 1,189 protected test images and 245 quarantined images were
reviewed. Training verifies the three approved membership hashes, quarantine count and group
isolation. It reads and verifies train/validation bytes only. The checks deliberately work with
test image files absent. No original publisher split assignments are used. Image similarity and
file hashes are verified, with capture sessions unverified. Thus the results are source-only
development validation rather than an independent final generalization result.

Source: AKSHAT karwal, Avantika Som, Aryan Singh Patel and Divesh Sisodia,
[Vegetable Recognition Dataset V1](https://data.mendeley.com/datasets/chv7dmvtfm/1), DOI
`10.17632/chv7dmvtfm.1`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
PLATERA selected six classes, removed exact duplicates, audited perceptual groups, quarantined
mixed-label components and applied train-only augmentation. Raw images remain outside Git.
See the [audit summary](../../ai-service/review/evidence/cnn-local-audit-v1.json).

## Reproduce on the approved local data

Use the [audited local import procedure](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-CNN-LOCAL-REVIEW.md)
with the checked-in importer and splitter. The review worktree and artifact assume the local
folders below. Select a new output path for each experiment.

```powershell
uv --directory ai-service/training run --locked python train_cnn.py --known-mendeley-development --manifest C:\Platera-review\mendeley-v1-split-proposal --images C:\Platera-review\mendeley-v1 --out C:\Platera-review\cnn-mendeley-known-v1-replay --epochs 30 --batch-size 16 --device cuda
uv --directory ai-service/training run --locked python verify_mendeley_checkpoint.py --manifest C:\Platera-review\mendeley-v1-split-proposal --images C:\Platera-review\mendeley-v1 --model C:\Platera-review\cnn-mendeley-known-v1-replay --out C:\Platera-review\cnn-mendeley-known-v1-replay\inference.json
```

Configuration: Ryzen 7 6800H, 31.2 GiB visible RAM, RTX 3050 Ti Laptop GPU with 4,096 MiB VRAM,
deterministic FP32 CUDA, 128×128 RGB, seed 20261225, batch 16, one process and no loader workers.
Custom convolutions and dense classifier, Adam .001 with .0001 decay, cross-entropy, 30-epoch
cap and patience ten. Restore the checkpoint with lowest known validation loss, then fit
temperature on known validation logits only. Inference restore verifies SHA-256 and uses
`weights_only=True`. This checkpoint's camera interface abstains until independent unknown
validation establishes a threshold. Raw argmax is available in developer validation only.

Final OOD evaluation still needs an approved independent unknown validation pool to fit rejection,
and separate held-out OOD images. Freeze that protocol before scoring the known test and OOD sets.
An independent reviewer must accept the model evidence and source/session limitations. Phase 4
camera API/UI activation remains outside this branch.

## Actual CUDA run and CPU verification

The run completed all 30 epochs in **578.20 s**. The lowest validation loss was at epoch 30.
Train/validation loss changed from **1.33518 / 1.04261** to **.07595 / .08643**. The 40,422-parameter
network used **131,706,368 bytes** peak CUDA tensor allocation (125.6 MiB) and about 1,234 MB
peak process RAM. Known validation temperature was **1.25358**. Metrics on 1,190 known validation
images were accuracy **.97983**, macro precision **.98018**, macro recall **.97986** and macro F1
**.97998**. The recorded confusion matrix and all epochs are in the [training report](../../ai-service/models/cnn-mendeley-known-v1/report.json).

| Class | Precision | Recall | F1 | Validation images |
|---|---:|---:|---:|---:|
| Brinjal | .9902 | 1.0000 | .9951 | 203 |
| Carrot | .9846 | .9846 | .9846 | 195 |
| Garlic | .9581 | .9717 | .9649 | 212 |
| Ginger | .9896 | .9646 | .9770 | 198 |
| Potato | .9637 | .9688 | .9662 | 192 |
| Tomato | .9947 | .9895 | .9921 | 190 |

Garlic and potato were the most frequently exchanged class pair. The [trained checkpoint](../../ai-service/models/cnn-mendeley-known-v1/cnn.pt)
has SHA-256 `c2d015984337da42145242ddb37272932061d943c4cf43cdeed17765d1c3d219`.
CPU reload agreed with the GPU validation probabilities within **2.38e-5** on the first 16
images. A separate 50-image validation sample verified end-to-end CPU inference in **5.65 ms
median / 7.99 ms p95** with two threads. The public-facing prediction method returned `UNKNOWN`
for every sample with calibration pending, including a raw confidence of 1.0, and rejected malformed
bytes. The sample's raw argmax classified 49/50 correctly. See [inference evidence](../../ai-service/models/cnn-mendeley-known-v1/inference.json).
The known-class confusion matrix uses raw argmax, with no calibrated rejection or OOD metric claimed.

Verification on the scoped branch: **176** locked Python runtime tests and **11** CNN pipeline/
partition tests passed. The CUDA/CPU verification and actual training run completed separately.
The training report identifies the source tree used at training time. The subsequent scoped
inference guard was verified with the same checkpoint bytes. `git diff --check` passed.

PR sequence: review the [original scoped stack](https://github.com/Moayed8728/Platera/blob/481b45a/docs/handovers/PHASE3-PR-SEQUENCE.md),
then review `feature/cognitive-COG-006-mendeley` against `feature/cognitive-COG-006` or against main
after the pipeline lands. This follow-up and request-understanding refinements are sibling reviews
after the pipeline and can proceed in either order. Elnamla independently reviews model/evaluation,
Garrah reviews the mapped labels and Qaid reviews consumer confirmation semantics. The human lead
opens the PR and requires four Foundation jobs. #25 remains partial pending protected final evaluation
and rejection acceptance. #40 independent human annotation remains separate. Codex assistance was
used for the training, code, verification and handover, with Moayed retaining human authorship.
