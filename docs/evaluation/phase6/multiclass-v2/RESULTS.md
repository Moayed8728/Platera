# Multiclass camera development results

Refs #25 and #43. Six models completed training on 56,055 images. The 4,544-image grouped validation set and 4,138-image calibration set were kept separate from training. Both protected test folders remain unopened.

Adapted DINOv2-S is the primary frozen candidate. EfficientNet-B0 is the secondary candidate for its smaller model and lower CPU latency while retaining stronger multiclass validation performance than MobileNetV3. Both remain disabled.

## Model comparison

| Candidate | Validation accuracy | Macro precision | Macro recall / balanced accuracy | Macro F1 | Weighted F1 | Selected / total epochs | Parameters |
|---|---:|---:|---:|---:|---:|---:|---:|
| DINOv2-S adapted | 94.28% | 91.65% | 91.37% | 0.9137 | 0.9427 | 10/10 | 22,075,827 |
| DINOv2-S frozen | 92.12% | 89.46% | 89.84% | 0.8927 | 0.9214 | 3/7 | 22,075,827 |
| EfficientNet-B0 | 90.25% | 87.71% | 86.61% | 0.8682 | 0.9020 | 10/10 | 4,072,879 |
| MobileNetV3 | 85.81% | 82.49% | 81.16% | 0.8151 | 0.8576 | 14/15 | 1,570,131 |
| Improved custom CNN | 69.32% | 67.42% | 63.95% | 0.6447 | 0.6934 | 8/9 | 201,987 |
| Custom CNN | 54.53% | 50.12% | 43.66% | 0.4408 | 0.5303 | 8/9 | 27,011 |

Macro metrics average the classes with observed support. Per-class counts, scores and confusion matrices for both development evaluation partitions are included in the local JSON and PDF. Class/source image counts are in the tracked [CSV](class-and-source-counts.csv). Duplicate, conflict and exclusion aggregates are in the [audit](audit.json).

| Candidate | Training accuracy at selection | Training loss | Validation loss | Run duration | CPU p50 / p95 | CUDA p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| DINOv2-S adapted | 97.14% | 0.5058 | 0.2546 | 4.13 min | 49.99 / 59.06 ms | 19.29 / 28.65 ms |
| DINOv2-S frozen | 91.08% | 0.7571 | 0.3404 | 0.34 min | 51.23 / 59.50 ms | 23.28 / 30.76 ms |
| EfficientNet-B0 | 96.05% | 0.5933 | 0.3891 | 3.43 min | 22.86 / 31.72 ms | 29.59 / 39.03 ms |
| MobileNetV3 | 88.07% | 0.8345 | 0.5629 | 2.46 min | 12.00 / 18.86 ms | 19.00 / 27.28 ms |
| Improved custom CNN | 73.97% | 1.2558 | 1.0972 | 8.54 min | 4.67 / 8.76 ms | 4.53 / 6.21 ms |
| Custom CNN | 49.61% | 2.1008 | 1.7666 | 3.17 min | 2.31 / 3.00 ms | 2.74 / 3.47 ms |

Training uses weighted smoothed cross-entropy. Validation uses ordinary cross-entropy. Run duration includes frozen feature extraction when needed and excludes reused feature extraction. Timing is single-image cached RGB to logits, 60 iterations after warm-up on the Ryzen 7 laptop CPU with four Torch threads and the 4 GB RTX 3050 Ti Laptop GPU. Image decoding, networking and application overhead are outside these latency measurements. The CPU timing uses FP32 and does not substitute for the frozen CUDA scoring configuration.

Partial adaptation improved validation macro F1 for all three pretrained backbones in these runs. Adapted DINOv2-S reached 94.28% validation accuracy with 97.14% training accuracy at the selected epoch. The improved custom CNN achieved higher validation accuracy than the simpler custom CNN. For the improved model, training accuracy rose in the final epoch while validation accuracy and macro F1 fell, so epoch 8 was kept. The simpler custom network was still substantially below the pretrained candidates on both training and validation accuracy.

## Application calibration check

| Candidate | Selected score | Correct among accepted supported images | Supported-image coverage | Trained unsupported images accepted | Synthetic unfamiliar controls accepted |
|---|---|---:|---:|---:|---:|
| DINOv2-S adapted | softmax | 366/366 (100.00%) | 366/386 (94.82%) | 11/1647 (0.67%) | 2/192 (1.04%) |
| DINOv2-S frozen | energy | 363/366 (99.18%) | 366/386 (94.82%) | 20/1647 (1.21%) | 4/192 (2.08%) |
| EfficientNet-B0 | prototype | 358/359 (99.72%) | 359/386 (93.01%) | 31/1647 (1.88%) | 9/192 (4.69%) |
| MobileNetV3 | energy | 344/349 (98.57%) | 349/386 (90.41%) | 39/1647 (2.37%) | 3/192 (1.56%) |
| Improved custom CNN | prototype | 322/327 (98.47%) | 327/386 (84.72%) | 76/1647 (4.61%) | 4/192 (2.08%) |
| Custom CNN | prototype | 187/214 (87.38%) | 214/386 (55.44%) | 98/1647 (5.95%) | 0/192 (0.00%) |

These are development checks, including 192 held-aside generated controls. They cannot certify unknown-object rejection on real camera photos. The simplest CNN misses the development screening targets even though it rejected all 192 generated controls.

## Source transfer and the archived CNN

| Source removed from DINO head training | Same validation images | With source | Without source |
|---|---:|---:|---:|
| archive50 | 668 | 90.57% | 63.92% |
| final_dataset | 463 | 97.41% | 79.27% |
| mendeley | 426 | 98.83% | 64.32% |

The source-removal experiment scores shared classes only. It compares two fixed frozen-feature heads and demonstrates that source shift remains material.

| Candidate | Forced accuracy on the same 604 development photos | Correct and accepted out of 604 |
|---|---:|---:|
| DINOv2-S adapted | 94.70% | 572/604 (94.70%) |
| DINOv2-S frozen | 93.21% | 560/604 (92.72%) |
| EfficientNet-B0 | 89.24% | 537/604 (88.91%) |
| MobileNetV3 | 88.74% | 530/604 (87.75%) |
| Historical CNN gate v3 | 36.92% | 36/604 (5.96%) |

The common development comparison uses supported classes from the two new sources and excludes Mendeley-linked groups. The new candidates trained on other images from these sources. It establishes a same-image development comparison only. The study cannot establish that public photos were absent from the pretrained backbones’ original training corpora.

## Checkpoints and frozen receipts

| Candidate | Training source commit | Checkpoint SHA-256 |
|---|---|---|
| DINOv2-S adapted | `a12e7fd1ba23cbfdee90c5c62f8040433ead6413` | `8f2e545722acc29ad88676b5b83ab7a960d0411a2bf78a2cf5effb9963776f38` |
| DINOv2-S frozen | `6afef934fea4d60b46bd9d49f33536f023992500` | `9f84708a5209ceca734bc83c6380361691276c0d7c6e465d2cbd95da0854b5a3` |
| EfficientNet-B0 | `d41e2217e6e88e8142d74ed23bf71186b677853c` | `230425787e3e25a0b75998cf62c627558a30b977ed52482599fa9dcf6e461be5` |
| MobileNetV3 | `d41e2217e6e88e8142d74ed23bf71186b677853c` | `828af57dca7afaff7a7c7152a017ccd3cd9ba5b9729340df8d45a1a37ac744c0` |
| Improved custom CNN | `d41e2217e6e88e8142d74ed23bf71186b677853c` | `9b31909ee932565ff62381fe76369f5138f806daed053c37cd7bf0a5f0fdd736` |
| Custom CNN | `d41e2217e6e88e8142d74ed23bf71186b677853c` | `d0f5f4759cbd8098437ec9a138251b6937fad48b59dd328481d3302a1caf754b` |

| Frozen candidate | Local bundle | Receipt SHA-256 |
|---|---|---|
| DINOv2-S adapted | `artifacts/phase6-multiclass/frozen-v1/dino-adapted` | `9cf085dc97bb2dcd448aa50581908bdb7b6c2f28573b0e2e0e6914f584e786aa` |
| EfficientNet-B0 | `artifacts/phase6-multiclass/frozen-v1/efficientnet-b0` | `203d9f37cce6e044d4913514cfae6944ed6698ba2fa2ca7f47fa0f81f8616a3e` |

Evidence is under `artifacts/phase6-multiclass/evidence-v2`. The 14-page PDF contains comparison charts, individual loss and accuracy curves, source accuracy and confusion matrices. The machine-readable results preserve observations for all six models. The source probe, paired comparisons and isolated timing receipt sit alongside the evidence folder. Raw images, private row manifests and candidate weights stay local.

Local checks recorded on the development branch include 9 synthetic experiment checks, 469 AI service tests, and 224 script tests with 11 skipped and 9 subtests. The offline bundle and scoring path also passed a synthetic two-folder fixture with an unfamiliar label. The initial Foundation run collected the GPU-only experiment checks in its lightweight environment. The optional checks were moved outside Foundation discovery, and subsequent Foundation jobs passed. The [reproduction and protected evaluation instructions](../MULTICLASS-VISION.md) are maintained with the source.

[#25](https://github.com/Moayed8728/Platera/issues/25) is the closed original bounded CNN issue. [#43](https://github.com/Moayed8728/Platera/issues/43) remains open for independent acceptance. The protected test results, baseline comparison under the approved protocol, and representative real unfamiliar-photo evidence are pending. The six-class application contract and model activation gates remain in force.
