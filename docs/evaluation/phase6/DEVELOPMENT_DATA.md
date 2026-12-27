# Development data for Phase 6 models

For Moayed Mohamed. From Omar Elnamla, written with AI assistance (Claude Code). Refs [QA-001 #43](https://github.com/Moayed8728/Platera/issues/43).

This says what helps the models and what I need from you before a test. It describes the kinds of test cases only. Please do not ask for examples of them.

## What the Phase 5 results point to

| Model | What failed | What would help |
|---|---|---|
| ANN and DNN | 0 of 8 Malay names and 0 of 4 other names for the same food on **validation** data | Meaning, not spelling: an alias table with Malay names, or a multilingual embedding |
| CNN | Named 19 of 200 unknown photos as a vegetable; answered on only 45% of known photos | Training photos of other foods, packets, kitchen objects and empty surfaces; vegetables from more than one source |
| Request parser | 54 of 187 development requests fully right, 3 of 42 in Malay ([record](requests-development.json)). It never misread an allergy, diet or exclusion; it asks back | More sentence forms and Malay words. Keep asking back when unsure |

## Free to use

- The Phase 5 training and validation data. Not its test names, and not the 200 unknown photos.
- [48 request patterns](request-patterns-development.json) in English, Malay and mixed language. A Malay speaker has not checked them yet. Run them with `scripts/phase6_requests.py`.
- [Random kitchens](../../../scripts/phase6_invariants.py) that check budget, stock, whole packages, one store, allergy, diet, expiry, storage and confirmation after a change to search, planning or repair.

## Please send with each candidate

1. Commit, artifact files and their SHA-256.
2. Fixed settings and thresholds, chosen on validation data.
3. The full list of training and validation texts, or the photos or their hashes. I compare them with the test. Overlapping test cases are replaced before freezing.
4. Pretrained model: exact version, licence, source and what it was trained on.
5. One command that reads the `inputs.jsonl` of the [protocol](PROTOCOL.md) and writes the answers.

## Rules for splitting your data

- Keep one ingredient family, one product line, and all spellings and translations of one name in the same split.
- Keep all photos of one session, one photographer or one source in the same split.
- Split first. Only then add typos, crops or colour changes, and only to training data.
- Fit scaling, vocabulary and thresholds on training or validation data only.
