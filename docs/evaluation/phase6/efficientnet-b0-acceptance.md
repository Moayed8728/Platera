# Acceptance record: `efficientnet-b0` (vegetable photos)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| V1: At most 5% of unknown photos are named as a vegetable | 133 of 440 (30.2%; 95% interval 26.1% to 34.7%) | **Missed** | 111 |
| V2: At least 70% of known photos get an answer | 224 of 396 (56.6%; 95% interval 51.6% to 61.4%) | **Missed** | 54 |
| V3: At least 95% of the answers on known photos are right | 186 of 224 (83.0%; 95% interval 77.6% to 87.4%) | **Missed** | 27 |
| V4: Better than the best simple method on the same known photos (exact McNemar test, p < 0.05) | only this one right 176, only `phase5-cnn-gate-v3` right 30, p < 0.0001 | Met | 59 |

## All methods on the same cases

| Method | Best guess right on vegetables | Macro F1 | Got an answer | Right among answers | Other things accepted | Time per photo (p50 / p95) |
|---|---|---:|---|---|---|---|
| `colour-texture` | 120/396 (30.3%) | 29.0% | 95/396 (24.0%) | 41/95 (43.2%) | 43/440 (9.8%) | 24 / 43 ms |
| `phase5-cnn-gate-v3` | 125/396 (31.6%) | 29.6% | 83/396 (21.0%) | 30/83 (36.1%) | 40/440 (9.1%) | 27 / 46 ms |
| `custom-improved` | 133/396 (33.6%) | 30.2% | 166/396 (41.9%) | 64/166 (38.6%) | 124/440 (28.2%) | 50 / 330 ms |
| `mobilenetv3` | 278/396 (70.2%) | 70.1% | 316/396 (79.8%) | 249/316 (78.8%) | 280/440 (63.6%) | 34 / 57 ms |
| `efficientnet-b0` **(this)** | 271/396 (68.4%) | 68.8% | 224/396 (56.6%) | 186/224 (83.0%) | 133/440 (30.2%) | 55 / 83 ms |

| Vegetable | Precision | Recall | F1 | Got any answer |
|---|---:|---:|---:|---|
| brinjal | 49.4% | 66.7% | 56.8% | 39/66 |
| carrot | 63.0% | 77.3% | 69.4% | 45/66 |
| garlic | 81.1% | 65.2% | 72.3% | 37/66 |
| ginger | 77.8% | 74.2% | 76.0% | 37/66 |
| potato | 74.6% | 71.2% | 72.9% | 39/66 |
| tomato | 78.7% | 56.1% | 65.5% | 27/66 |

**Other things accepted, by kind of photo:** empty-surfaces 18/55, kitchen-objects 18/55, mixed-ingredients 18/55, other-objects 23/55, other-produce 11/55, packaged-food 17/55, prepared-food 13/55, unusable-photos 15/55.

## What it means

Its best guess is right for 68.4% of the vegetables, more than twice as often as any earlier method here. It is more careful than MobileNetV3, but still names 30.2% of the photos of other things as a vegetable, and 17% of its answers on vegetables are wrong. On Moayed's practice photos it had 99.7% right. It is slower than MobileNetV3 (55 against 34 ms).

Every one of the 836 photos reached the model unchanged (checksums compared). The vegetable photos were kept only when the source and two AI sessions agreed, so they are the clearer ones; unclear photos would hardly help the model.

**Answers:** the first AI session agreed with the source on 547 and the second on 528 of 805 vegetable photos. 836 of 1,324 photos were kept.

## Identity

| Item | Value |
|---|---|
| Candidate | `efficientnet-b0`, commit `bc5ea981ef82f1ad5199c34573d5541425bfbc1c` |
| Test | `vision`, checksum `23000d02fa9e279a6d602dce7045857407eece2428f7b25c921a734daffae76e` |
| Data | `fd5f6caf0c70bcebbe2287ec66600090593f614e3f1c2b520e5724dd36f21ea2` |
| Predictions | `986fad81c55ee736b4c0256ebe4ffdd4aec292332c176876b1d07fbec98cda02` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `vision/efficientnet-b0-head.json` | `cea68622a50e9c23ac87ab78399cddfc27c9abe183afdb551be41a71a16b0d56` |
| `pretrained/efficientnet-b0/model.safetensors` | `d569899762ea9b1384ee07f4af64805cf8caa1c55f9253ebb1080dc40e87a2cd` |

Full numbers: [vision-results.json](vision-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
