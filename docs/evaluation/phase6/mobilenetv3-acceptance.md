# Acceptance record: `mobilenetv3` (vegetable photos)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| V1: At most 5% of unknown photos are named as a vegetable | 280 of 440 (63.6%; 95% interval 59.0% to 68.0%) | **Missed** | 258 |
| V2: At least 70% of known photos get an answer | 316 of 396 (79.8%; 95% interval 75.6% to 83.5%) | Met | 39 |
| V3: At least 95% of the answers on known photos are right | 249 of 316 (78.8%; 95% interval 74.0% to 82.9%) | **Missed** | 52 |
| V4: Better than the best simple method on the same known photos (exact McNemar test, p < 0.05) | only this one right 171, only `phase5-cnn-gate-v3` right 18, p < 0.0001 | Met | 63 |

## All methods on the same cases

| Method | Best guess right on vegetables | Macro F1 | Got an answer | Right among answers | Other things accepted | Time per photo (p50 / p95) |
|---|---|---:|---|---|---|---|
| `colour-texture` | 120/396 (30.3%) | 29.0% | 95/396 (24.0%) | 41/95 (43.2%) | 43/440 (9.8%) | 24 / 43 ms |
| `phase5-cnn-gate-v3` | 125/396 (31.6%) | 29.6% | 83/396 (21.0%) | 30/83 (36.1%) | 40/440 (9.1%) | 27 / 46 ms |
| `custom-improved` | 133/396 (33.6%) | 30.2% | 166/396 (41.9%) | 64/166 (38.6%) | 124/440 (28.2%) | 50 / 330 ms |
| `mobilenetv3` **(this)** | 278/396 (70.2%) | 70.1% | 316/396 (79.8%) | 249/316 (78.8%) | 280/440 (63.6%) | 34 / 57 ms |
| `efficientnet-b0` | 271/396 (68.4%) | 68.8% | 224/396 (56.6%) | 186/224 (83.0%) | 133/440 (30.2%) | 55 / 83 ms |

| Vegetable | Precision | Recall | F1 | Got any answer |
|---|---:|---:|---:|---|
| brinjal | 75.0% | 81.8% | 78.3% | 58/66 |
| carrot | 72.7% | 60.6% | 66.1% | 48/66 |
| garlic | 67.2% | 62.1% | 64.6% | 45/66 |
| ginger | 66.7% | 78.8% | 72.2% | 62/66 |
| potato | 62.9% | 66.7% | 64.7% | 51/66 |
| tomato | 78.3% | 71.2% | 74.6% | 52/66 |

**Other things accepted, by kind of photo:** empty-surfaces 36/55, kitchen-objects 36/55, mixed-ingredients 34/55, other-objects 36/55, other-produce 32/55, packaged-food 40/55, prepared-food 30/55, unusable-photos 36/55.

## What it means

Its best guess is right for 70.2% of the vegetables, more than twice as often as any earlier method here, so it did learn something useful. But it does not know when to stay silent: it names 280 of 440 photos of other things as a vegetable, also empty tables and unusable photos. About one in five of its answers on vegetables is wrong. On Moayed's practice photos it had 99.6% right.

Every one of the 836 photos reached the model unchanged (checksums compared). The vegetable photos were kept only when the source and two AI sessions agreed, so they are the clearer ones; unclear photos would hardly help the model.

**Answers:** the first AI session agreed with the source on 547 and the second on 528 of 805 vegetable photos. 836 of 1,324 photos were kept.

## Identity

| Item | Value |
|---|---|
| Candidate | `mobilenetv3`, commit `bc5ea981ef82f1ad5199c34573d5541425bfbc1c` |
| Test | `vision`, checksum `23000d02fa9e279a6d602dce7045857407eece2428f7b25c921a734daffae76e` |
| Data | `fd5f6caf0c70bcebbe2287ec66600090593f614e3f1c2b520e5724dd36f21ea2` |
| Predictions | `48538277508d88dc0f8335ade50de77c311faa00cf26bb20c74de8bead3c53d0` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `vision/mobilenetv3-head.json` | `15aca285670c3544b605c7ef397a84de5b3b24808b6783f3938b4227ffb715ed` |
| `pretrained/mobilenetv3/model.safetensors` | `46d2c063b18125884c48937afa4c49e18128869e52e8db96df48bf0a4d7ff697` |

Full numbers: [vision-results.json](vision-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
