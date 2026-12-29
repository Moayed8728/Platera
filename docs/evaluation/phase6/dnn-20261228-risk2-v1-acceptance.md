# Acceptance record: `dnn-20261228-risk2-v1` (ingredient names)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| M1: At least 80% of names answered correctly | 205 of 405 (50.6%; 95% interval 45.8% to 55.5%) | **Missed** | 119 |
| M2: At most 5% of names without a matching ingredient are given one | 38 of 154 (24.7%; 95% interval 18.5% to 32.0%) | **Missed** | 31 |
| M3: Better than the best simple method on the same names (exact McNemar test, p < 0.05) | only this one right 37, only `rapidfuzz` right 32, p = 0.6305 | **Missed** | 7 |

## All methods on the same cases

| Method | Names right | Precision | Recall | F1 | Without an ingredient, but got one | Time per name (p50 / p95) |
|---|---|---:|---:|---:|---|---|
| `exact` | 154/405 (38.0%) | 0.0% | 0.0% | 0.0% | 0/154 (0.0%) | 0 / 0 ms |
| `alias` | 188/405 (46.4%) | 74.1% | 18.6% | 29.8% | 9/154 (5.8%) | 0 / 0 ms |
| `rapidfuzz` | 200/405 (49.4%) | 56.5% | 33.8% | 42.3% | 32/154 (20.8%) | 0 / 1 ms |
| `logistic` | 196/405 (48.4%) | 53.2% | 42.9% | 47.5% | 57/154 (37.0%) | 27 / 52 ms |
| `embedding` | 160/405 (39.5%) | 87.5% | 3.0% | 5.9% | 1/154 (0.6%) | 47 / 138 ms |
| `ann-20261229-risk2-v1` | 207/405 (51.1%) | 58.9% | 41.6% | 48.7% | 43/154 (27.9%) | 46 / 71 ms |
| `dnn-20261228-risk2-v1` **(this)** | 205/405 (50.6%) | 61.4% | 38.5% | 47.3% | 38/154 (24.7%) | 109 / 180 ms |

**By language:** en 103/204, mixed 23/49, ms 79/152.

**By kind of name:** alias 23/83, hard-negative 44/74, package 5/20, typo 18/40, unsupported 72/80, vague 0/20, variation 43/88.

## What it means

On Moayed's practice data the model had 292 of 308 names right (94.8%) and matched 2 of 111 unsupported names. On new names it has 50.6% right and gives an ingredient to 24.7% of the names that have none, far above the limit of 5%. It is not clearly better than the simple method `rapidfuzz`. So the practice result did not carry over to names from other sources.

**Check of the test itself:** all 405 names reached the model unchanged, and every ingredient that is a right answer is in its catalogue. The 20 vague names can only be right when a method asks back, which none of the seven can do. Without them the model still has 205 of 385 right (53.2%), so they do not change the decision.

The decision is firm: at least 119 test answers would have to be wrong, all in the model's disfavour, before it reached 80%.

**Answers:** the AI sessions agreed with the public database on 234 and 233 of 281 names. 405 of 473 names were kept.

## Identity

| Item | Value |
|---|---|
| Candidate | `dnn-20261228-risk2-v1`, commit `bc5ea981ef82f1ad5199c34573d5541425bfbc1c` |
| Test | `matching`, checksum `64cb90d9fbf7ddc825ee0312ee38af477fef4ad99418c945906b768776e43491` |
| Data | `8fe6aa8906c27f845d64226d35c1a172aa72d439c542b7d3c0d6cfcbaa5e58a1` |
| Predictions | `47e462304df5380a39f4824a03cf11610de8b41d9b09955f3e7bed08980bf240` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `catalog.json` | `82f5930a96f30a2ac9253f65cd3707ed848e63126dc35b589246ff698483230e` |
| `matching/report.json` | `fe8d826a922e54278006c9e5a663434419ac0f518c20bdee4c27672e1789cb5c` |
| `calibration/dnn-20261228-risk2-v1.json` | `3d42a2159dfeca52bfdad1480b083b15e018bb9b1ca2f4fa7c7320b4672f1c3c` |
| `calibration/report.json` | `db1f4c8412fb875fff35e1b7409824902305ec6b5fd9c22fb3049197fcd23ed6` |
| `pretrained/e5/model.safetensors` | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |

Full numbers: [matching-results.json](matching-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
