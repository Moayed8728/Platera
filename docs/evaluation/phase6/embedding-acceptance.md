# Acceptance record: `embedding` (ingredient names)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| M1: At least 80% of names answered correctly | 160 of 405 (39.5%; 95% interval 34.9% to 44.3%) | **Missed** | 164 |
| M2: At most 5% of names without a matching ingredient are given one | 1 of 154 (0.6%; 95% interval 0.1% to 3.6%) | Met | 7 |
| M3: Better than the best simple method on the same names (exact McNemar test, p < 0.05) | only this one right 34, only `rapidfuzz` right 74, p = 0.0001 | **Missed** | 31 |

## All methods on the same cases

| Method | Names right | Precision | Recall | F1 | Without an ingredient, but got one | Time per name (p50 / p95) |
|---|---|---:|---:|---:|---|---|
| `exact` | 154/405 (38.0%) | 0.0% | 0.0% | 0.0% | 0/154 (0.0%) | 0 / 0 ms |
| `alias` | 188/405 (46.4%) | 74.1% | 18.6% | 29.8% | 9/154 (5.8%) | 0 / 0 ms |
| `rapidfuzz` | 200/405 (49.4%) | 56.5% | 33.8% | 42.3% | 32/154 (20.8%) | 0 / 1 ms |
| `logistic` | 196/405 (48.4%) | 53.2% | 42.9% | 47.5% | 57/154 (37.0%) | 27 / 52 ms |
| `embedding` **(this)** | 160/405 (39.5%) | 87.5% | 3.0% | 5.9% | 1/154 (0.6%) | 47 / 138 ms |
| `ann-20261229-risk2-v1` | 207/405 (51.1%) | 58.9% | 41.6% | 48.7% | 43/154 (27.9%) | 46 / 71 ms |
| `dnn-20261228-risk2-v1` | 205/405 (50.6%) | 61.4% | 38.5% | 47.3% | 38/154 (24.7%) | 109 / 180 ms |

**By language:** en 87/204, mixed 1/49, ms 72/152.

**By kind of name:** alias 3/83, hard-negative 73/74, package 2/20, typo 1/40, unsupported 80/80, vague 0/20, variation 1/88.

## What it means

The method almost never gives an answer: it proposed 8 matches for 405 names, 7 of them right. That keeps it under the limit for unsupported names, but it finds hardly any ingredient. Most of its 160 right answers are names where "no ingredient" is right. It has fewer names right than the simple method `rapidfuzz` (160 against 200, p = 0.0001 per name). Counted by group of related names, as a check afterwards, there is no difference (32 to 32), because the test has many names without an ingredient.

**Check of the test itself:** all 405 names reached the model unchanged, and every ingredient that is a right answer is in its catalogue. The 20 vague names can only be right when a method asks back, which none of the seven can do. Without them the model still has 160 of 385 right (41.6%), so they do not change the decision.

**Answers:** the AI sessions agreed with the public database on 234 and 233 of 281 names. 405 of 473 names were kept.

## Identity

| Item | Value |
|---|---|
| Candidate | `embedding`, commit `bc5ea981ef82f1ad5199c34573d5541425bfbc1c` |
| Test | `matching`, checksum `64cb90d9fbf7ddc825ee0312ee38af477fef4ad99418c945906b768776e43491` |
| Data | `8fe6aa8906c27f845d64226d35c1a172aa72d439c542b7d3c0d6cfcbaa5e58a1` |
| Predictions | `57bead5bd105287c69e126d8164ed94979773e144da7e1eae4a3781d75837f26` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `catalog.json` | `82f5930a96f30a2ac9253f65cd3707ed848e63126dc35b589246ff698483230e` |
| `matching/report.json` | `fe8d826a922e54278006c9e5a663434419ac0f518c20bdee4c27672e1789cb5c` |
| `pretrained/e5/model.safetensors` | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |

Full numbers: [matching-results.json](matching-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
