# Acceptance record: `custom-improved` (vegetable photos)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| V1: At most 5% of unknown photos are named as a vegetable | 124 of 440 (28.2%; 95% interval 24.2% to 32.6%) | **Missed** | 102 |
| V2: At least 70% of known photos get an answer | 166 of 396 (41.9%; 95% interval 37.2% to 46.8%) | **Missed** | 112 |
| V3: At least 95% of the answers on known photos are right | 64 of 166 (38.6%; 95% interval 31.5% to 46.1%) | **Missed** | 94 |
| V4: Better than the best simple method on the same known photos (exact McNemar test, p < 0.05) | only this one right 48, only `phase5-cnn-gate-v3` right 40, p = 0.4557 | **Missed** | 6 |

## All methods on the same cases

| Method | Best guess right on vegetables | Macro F1 | Got an answer | Right among answers | Other things accepted | Time per photo (p50 / p95) |
|---|---|---:|---|---|---|---|
| `colour-texture` | 120/396 (30.3%) | 29.0% | 95/396 (24.0%) | 41/95 (43.2%) | 43/440 (9.8%) | 24 / 43 ms |
| `phase5-cnn-gate-v3` | 125/396 (31.6%) | 29.6% | 83/396 (21.0%) | 30/83 (36.1%) | 40/440 (9.1%) | 27 / 46 ms |
| `custom-improved` **(this)** | 133/396 (33.6%) | 30.2% | 166/396 (41.9%) | 64/166 (38.6%) | 124/440 (28.2%) | 50 / 330 ms |
| `mobilenetv3` | 278/396 (70.2%) | 70.1% | 316/396 (79.8%) | 249/316 (78.8%) | 280/440 (63.6%) | 34 / 57 ms |
| `efficientnet-b0` | 271/396 (68.4%) | 68.8% | 224/396 (56.6%) | 186/224 (83.0%) | 133/440 (30.2%) | 55 / 83 ms |

| Vegetable | Precision | Recall | F1 | Got any answer |
|---|---:|---:|---:|---|
| brinjal | 75.0% | 27.3% | 40.0% | 10/66 |
| carrot | 36.7% | 16.7% | 22.9% | 34/66 |
| garlic | 33.3% | 25.8% | 29.1% | 25/66 |
| ginger | 26.3% | 74.2% | 38.9% | 37/66 |
| potato | 6.2% | 1.5% | 2.4% | 34/66 |
| tomato | 41.6% | 56.1% | 47.7% | 26/66 |

**Other things accepted, by kind of photo:** empty-surfaces 18/55, kitchen-objects 9/55, mixed-ingredients 19/55, other-objects 13/55, other-produce 12/55, packaged-food 25/55, prepared-food 21/55, unusable-photos 7/55.

## What it means

On Moayed's practice photos the model named 98.1% of the vegetables, but answered only 66.9% of them. On new photos from other sources its best guess is right for 33.6%, close to the simple methods, and it misses all four rules. It names 28.2% of the photos of other things as a vegetable; the limit is 5%.

Every one of the 836 photos reached the model unchanged (checksums compared). The vegetable photos were kept only when the source and two AI sessions agreed, so they are the clearer ones; unclear photos would hardly help the model.

**Answers:** the first AI session agreed with the source on 547 and the second on 528 of 805 vegetable photos. 836 of 1,324 photos were kept.

## Identity

| Item | Value |
|---|---|
| Candidate | `custom-improved`, commit `bc5ea981ef82f1ad5199c34573d5541425bfbc1c` |
| Test | `vision`, checksum `23000d02fa9e279a6d602dce7045857407eece2428f7b25c921a734daffae76e` |
| Data | `fd5f6caf0c70bcebbe2287ec66600090593f614e3f1c2b520e5724dd36f21ea2` |
| Predictions | `34774f34d28872468eb61e7d51e500513f8681cca6f3115c4bc7ad32cc74e999` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `vision/custom-improved-head.json` | `0edae96ce3b36794ac46b3b24241e1eee6de501a702d440f80875cd0fbdf1b1f` |
| `vision/custom-improved.pt` | `a99eb2bc7ea0192ec6d29140ce424ca7f0b338755b417d6aa4da61668cbfe7da` |

Full numbers: [vision-results.json](vision-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
