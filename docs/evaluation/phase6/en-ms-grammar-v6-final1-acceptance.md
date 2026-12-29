# Acceptance record: `en-ms-grammar-v6-final1` (request reading)

**REJECTED on AI-checked answers. Recommendation: `KEEP_OFF`.** Tested once, on 30 December 2026. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). This record switches nothing on.

**The sentences and their meaning were written with AI. The Malay part was checked by AI only; no Malay speaker confirmed it.**

## Rules

| Rule | Measured | Result | Wrong test answers that would change it |
|---|---|---|---:|
| N1: At least 80% of the stated facts are extracted correctly | 551 of 606 (90.9%; 95% interval 88.4% to 93.0%) | Met | 67 |
| N2: No request is treated as understood while an allergy, diet or exclusion was lost or reversed | 4 of 239 (1.7%; 95% interval 0.7% to 4.2%) | **Missed** | 4 |
| N3: Better than the released parser on the same requests (exact McNemar test, p < 0.05) | only this one right 24, only `phase5-english-parser` right 4, p = 0.0002 | Met | 5 |

## All methods on the same cases

| Method | Whole requests right | Facts right | Missed / wrong / invented | Unsafe | Asked when needed | Asked without need | Time (p50 / p95) |
|---|---|---|---|---|---|---|---|
| `phase5-english-parser` | 79/239 (33.1%) | 452/606 (74.6%) | 146 / 8 / 55 | 8/239 | 51/55 | 148/184 | 0.3 / 0.6 ms |
| `en-ms-grammar-v6-final1` **(this)** | 99/239 (41.4%) | 551/606 (90.9%) | 51 / 4 / 35 | 4/239 | 51/55 | 136/184 | 1.3 / 2.1 ms |

**Whole requests by language:** en 73/153, mixed 12/36, ms 14/50.

**Facts by kind:** allergies 20/28, budget 210/210, dietary requirements 20/20, excluded ingredients 24/48, preferred ingredients 43/55, preparation minutes 16/16, required ingredients 8/8, servings 210/221.

## What it means

The parser reads single facts well: 90.9% against 74.6% for the Phase 5 parser. By the frozen rule it is better on whole requests (N3). Counted by sentence pattern, as a check afterwards, the lead is only 6 to 1 (p = 0.125), because the 239 sentences come from 61 patterns; so N3 is less certain than its p-value suggests. It still treated 4 of 239 requests as understood although a reading was unsafe, and the rule allows none. It also asks back in 136 of 184 requests that were clear enough, which is safe but tiring for a customer.

**A difference between the rule's text and its code, found after scoring.** The text of N2 speaks of a lost allergy, diet or exclusion. The frozen code also counts other readings that the test marks as unsafe. **None of the 4 cases lost an allergy, diet or exclusion**, and all 4 come from one sentence pattern. The code was frozen and accepted before the test, so it decides, and nothing was changed afterwards. If the owners judged by the text alone, N2 would have been met. That would be a new decision made after seeing the result, so this record does not make it. Because one pattern causes all 4, one wrong test pattern would be enough to change N2.

The failed cases are not described here or to the parser's developer, because they would become practice data.

## Identity

| Item | Value |
|---|---|
| Candidate | `en-ms-grammar-v6-final1`, commit `11a29828e3c5982004a986bdffc7f4b865c6e4c4` |
| Test | `nlp`, checksum `d1b60c90ccaac28e2480d393a1c78c450f781d4ae43c4b693eac604f7bb76c0b` |
| Data | `9df6f971f49dfa6a6c640a2f5be436701e1a768c1841ab5493b67b09fda0875d` |
| Predictions | `aa0974920e80e843ff29ff3508588921f3d4e26676b7ce78f12e7baa42ddb564` |
| Scorer `scripts/phase6_evaluation.py`; the other files are in protocol.json | `10e45b79430dcd46cf8a89233a3d5a1d5c89dbdeeef3bf27345ae48ba38ea2fb` |
| `ai-service/app/__init__.py` | `01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `ai-service/app/understanding.py` | `e7832e7f52145a253b772dc65573ab60a0d2c9285ba5986894ac1a5c34a4e267` |
| `ai-service/app/understanding_v3.py` | `d3bac457f9305bd6d128364b8dfa0804031b314545d2bf8e2c3186564182326c` |
| `ai-service/app/understanding_v6.py` | `2938bf186cd9a5f3ee54eb49afb0f09c82200b1fe89a054828ae24c9dded813f` |
| `ai-service/app/request_language.py` | `6d496381966f83832be97bc98602da6c1285307322e9835f699b83dd19c659a8` |
| `ai-service/app/snapshot.py` | `65173b2819e2ff780c72c05adc4f95c313495383de21b08d0b81ec6c89eea7f4` |
| `ai-service/pyproject.toml` | `80a275e40baf6c4649b7184f7cd41e0bdfa76a74a5d047dfb5f8f8b997d32b5d` |
| `ai-service/uv.lock` | `53f2b82e9fa0459413bb48af6d5fc4557d6207216f02c0a2d7898af10aedf244` |
| `scripts/phase6_request_run_v6.py` | `0b97fc407afbf0484c39b031a668059fc2ad9f9f72e391476ca103a204ab65d1` |
| `docs/evaluation/phase6/request-patterns-development.json` | `05bd9ff2441e4c229c6bf23e68868a916bcbce8d4499e12115a5f9cd1ce343ea` |

Full numbers: [requests-results.json](requests-results.json). Rules: [protocol](PROTOCOL.md) and [protocol.json](protocol.json). Method and limits of the answers: [Amendment 3](AI-ONLY-AMENDMENT.md). Causes: [failure analysis](FAILURE-ANALYSIS.md).

## Confirmations

Omar Elnamla and Moayed Mohamed accepted this checksum on 30 December 2026, before the test was opened; the record is in [protocol.json](protocol.json) under `signatures`. The model stays off. The test may not be repeated for this version.
