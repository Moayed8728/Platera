# Phase 6 model tests: protocol

29 December corrected-candidate update, before any protected test was opened.
The NLP candidate is now `en-ms-grammar-v6-final1`, source commit `11a2982`, with
the separately frozen `scripts/phase6_request_run_v6.py` runner. The baseline,
criteria and scoring algorithms are unchanged. Existing V5 source/runner remain
available for provenance. See the [final packet](../../handovers/PHASE6-FINAL-EVALUATION-PACKET.md)
for exact hashes, reconstruction and the lead's academic approval confirmation.
Final private-data freeze and both resulting checksum acceptances remain required.

Refs [QA-001 #43](https://github.com/Moayed8728/Platera/issues/43). Evaluation owner: Omar Elnamla. Written with AI assistance (Claude Code). **Status, 29 December 2026: Omar Elnamla and Moayed Mohamed accept all rules. Every test was still closed then.** On 30 December 2026 each test was run once. The scoring code is frozen since 29 December; what each test still waits for is in the [report](../../handovers/PHASE6-INDEPENDENT-EVALUATION.md#what-is-still-missing).

The values are in [protocol.json](protocol.json) and the tool is [phase6_evaluation.py](../../../scripts/phase6_evaluation.py). See what still blocks each test with:

```sh
python scripts/phase6_evaluation.py gate
```

The Phase 5 tests are finished. Their rules, data, results and scripts stay as they are and are never run again. Their names and photos are never used to tune or accept a Phase 6 model.

## The three tests

| Test | Cases | Compared methods |
|---|---|---|
| Matching | 400 names or more: English, Malay and mixed; aliases, typos, variations, packages, look-alikes, unsupported and vague names. Each is answered against all 48 ingredients | Exact and alias, RapidFuzz, logistic regression; embedding similarity, embedding ANN, embedding DNN |
| Photos | 60 or more for each of the six vegetables, and 400 without any of them | Colour and texture features, the Phase 5 CNN; improved CNN, MobileNetV3, EfficientNet-B0 |
| Requests | 200 or more: English, Malay and mixed. Several share one sentence pattern, so the number of patterns is reported too | The parser released with Phase 5; the improved parser |

## Rules a model must meet

| Rule | | Status |
|---|---|---|
| M1 | At least 80% of names answered correctly | Agreed (proposal, section 2.1) |
| M2 | At most 5% of names without a matching ingredient are given one | Accepted 29 December |
| M3 | Better than the best simple method on the same names | Accepted 29 December |
| V1 | At most 5% of unknown photos are named as a vegetable | Agreed (Phase 5: 10 of 200) |
| V2 | At least 70% of known photos get an answer | Accepted 29 December |
| V3 | At least 95% of the answers on known photos are right | Accepted 29 December |
| V4 | Better than the best simple method on the same known photos | Accepted 29 December |
| N1 | At least 80% of the stated facts are extracted correctly | Agreed (proposal, section 2.1) |
| N2 | No request is treated as understood while an allergy, diet or exclusion was lost or reversed | Accepted 29 December |
| N3 | Better than the released parser on the same requests | Accepted 29 December |

Omar Elnamla accepted the seven new rules personally. Moayed Mohamed accepted them in the team chat, passed on by Omar Elnamla. **No test had been opened, so nobody had seen a result.** The agreed limits are the ones the Phase 5 models missed; they are not lowered. "Better" means an exact McNemar test on the same cases with p < 0.05.

Meeting every rule means only that a model may be considered. It stays off until the project lead decides otherwise in writing. Missing one rule keeps it off.

**Why these sizes.** With 43 names, a method that is right 75% of the time still passed the 80% rule in 22% of cases by luck. With 400 names that is 1%. With 200 unknown photos, a model that accepts 7% passed the 5% rule in 17% of cases; with 400 it is 7%.

## Order of work

1. Moayed declares each candidate: name, commit, artifact checksums, settings, training data, pretrained source and licence. A candidate is frozen before its test opens.
2. Omar Elnamla freezes the test data: `freeze` prints the checksum and what is still missing. `leaks` compares the cases with Moayed's development files.
3. **For names and photos, [Amendment 1](LABEL-AMENDMENT.md) replaces this step; both accepted it on 29 December.** [Amendment 2](AI-LABEL-AMENDMENT.md), AI-assisted labels checked by people and an AI-assisted Malay check, was accepted by both on 30 December and replaces the parts that it names. [Amendment 3](AI-ONLY-AMENDMENT.md), without human checks, is in force since 30 December and replaces the human checks of Amendment 2. The first version was: two people label the names and photos alone, on [blind pages](../../../scripts/phase6_labels.py) that show no proposed answer. Neither may develop the models. Each file needs a statement of how the person worked; without it the tool refuses the file. A third person settles the differences. Generated requests need no labels, because the answer follows from the sentence pattern. A Malay speaker who develops no model checks the Malay and mixed patterns before the data is frozen.
4. Both accept the checksum that `gate` prints. Moayed authorises the run. **For the request test he has said yes in the team chat (29 December), and the parser is final (V6).**
5. `open` writes the inputs without answers and records that the test was used. This happens once, even if something fails afterwards.
6. Omar Elnamla runs each frozen candidate and saves one line per case: `{"id": ..., "answer": ..., "ms": ...}`, for photos also `"forced"`. A missing answer refuses the whole file, so failures cannot be left out. For requests, [phase6_request_run_v6.py](../../../scripts/phase6_request_run_v6.py) does this for both parsers.
7. `score` writes counts, rates with 95% intervals, comparisons and the decision per rule. It contains no name, photo or request.

## Who sees what

| | Omar Elnamla | Moayed and other model developers |
|---|---|---|
| Rules, tools, sizes, checksums | Yes | Yes |
| Test names, photos, requests, answers | Yes | Never, not even after a failed test |
| Where the test material was collected | Yes | After scoring |
| Results | Everything | Counts and rates only |

Test material is in a private folder outside Git. Git holds only checksums. A failed case is never described to a developer: it would become training data.

## Comparing with Phase 5

Phase 5 and Phase 6 numbers must not be put side by side as "improvement". Phase 5 scored 43 names, each against its own answer and a few others; Phase 6 scores 400 names against all 48 ingredients, which is harder. The photos come from other sources. A fair comparison is between methods on the same Phase 6 cases, which is why the Phase 5 CNN and the simple methods run again as baselines on the new data.

## Acceptance record per model

One file per candidate, `docs/evaluation/phase6/<name>-acceptance.md`, after scoring: candidate identity and artifact checksums; data and protocol checksums; results; comparison with the simple methods; each rule met or missed; limits; recommendation (`KEEP_OFF` or `MAY_BE_CONSIDERED`); links to the personal confirmations of Omar Elnamla and the decision of Moayed Mohamed. Written on 30 December 2026 for all seven candidates.
