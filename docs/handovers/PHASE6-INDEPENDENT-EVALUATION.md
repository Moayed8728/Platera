# Phase 6: independent evaluation and reliability

For Moayed Mohamed (lead). 28 December 2026, Omar Elnamla, branch `feature/admin-phase6-independent-evaluation`, based on `main` `84b5097`. Refs #43. Prepared with AI assistance (Claude Code). **This is not a human approval of anything.**

**Status on 30 December 2026: all three tests were run once. No Phase 6 candidate passed, so every one is REJECTED on AI-checked answers and stays off.** Both owners had accepted the three checksums before, and Moayed had authorised one run of each. The tests may not be repeated for these versions. The security and reliability work is done.

## Decisions per candidate

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.** The request sentences were written with AI, and no Malay speaker confirmed the Malay part. "Practice" numbers come from [Moayed's report](../evaluation/phase6/COGNITIVE-REPORT.md) and count for no decision.

### Names: 405 new names

| Method | Practice | Names right (at least 80%) | F1 | Without an ingredient, but got one (at most 5%) | Better than `rapidfuzz` | Decision |
|---|---|---|---:|---|---|---|
| ANN on E5, [`ann-20261229-risk2-v1`](../evaluation/phase6/ann-20261229-risk2-v1-acceptance.md) | 91.9% | 207 (51.1%) | 48.7% | 43 of 154 (27.9%) | No, p = 0.48 | **REJECTED** |
| DNN on E5, [`dnn-20261228-risk2-v1`](../evaluation/phase6/dnn-20261228-risk2-v1-acceptance.md) | 94.8% | 205 (50.6%) | 47.3% | 38 of 154 (24.7%) | No, p = 0.63 | **REJECTED** |
| E5 similarity, [`embedding`](../evaluation/phase6/embedding-acceptance.md) | 59.1% | 160 (39.5%) | 5.9% | 1 of 154 (0.6%) | No, it has fewer right | **REJECTED** |
| Simple: RapidFuzz | | 200 (49.4%) | 42.3% | 32 of 154 (20.8%) | | Comparison |
| Simple: logistic regression | | 196 (48.4%) | 47.5% | 57 of 154 (37.0%) | | Comparison |
| Simple: alias | | 188 (46.4%) | 29.8% | 9 of 154 (5.8%) | | Comparison |
| Simple: exact | | 154 (38.0%) | 0% | 0 of 154 | | Comparison |

### Photos: 396 vegetables and 440 other things, all new

| Method | Practice, best guess | Best guess right | Got an answer (at least 70%) | Right among answers (at least 95%) | Other things accepted (at most 5%) | Better than the Phase 5 CNN | Decision |
|---|---|---|---|---|---|---|---|
| Own CNN, [`custom-improved`](../evaluation/phase6/custom-improved-acceptance.md) | 98.1% | 133 (33.6%) | 166 (41.9%) | 64 of 166 (38.6%) | 124 (28.2%) | No, p = 0.46 | **REJECTED** |
| MobileNetV3, [`mobilenetv3`](../evaluation/phase6/mobilenetv3-acceptance.md) | 99.6% | 278 (70.2%) | 316 (79.8%) | 249 of 316 (78.8%) | 280 (63.6%) | Yes, p < 0.0001 | **REJECTED** |
| EfficientNet-B0, [`efficientnet-b0`](../evaluation/phase6/efficientnet-b0-acceptance.md) | 99.7% | 271 (68.4%) | 224 (56.6%) | 186 of 224 (83.0%) | 133 (30.2%) | Yes, p < 0.0001 | **REJECTED** |
| Simple: Phase 5 CNN with its gate | | 125 (31.6%) | 83 (21.0%) | 30 of 83 (36.1%) | 40 (9.1%) | | Comparison |
| Simple: colour and texture | | 120 (30.3%) | 95 (24.0%) | 41 of 95 (43.2%) | 43 (9.8%) | | Comparison |

### Requests: 239 new sentences

| Parser | Facts right (at least 80%) | Unsafe readings (none) | Whole requests right | Better than the Phase 5 parser | Decision |
|---|---|---|---|---|---|
| [`en-ms-grammar-v6-final1`](../evaluation/phase6/en-ms-grammar-v6-final1-acceptance.md) | 551 of 606 (90.9%) | **4** | 99 (41.4%): English 73 of 153, Malay 14 of 50, mixed 12 of 36 | Yes, p = 0.0002 | **REJECTED** |
| Phase 5 parser | 452 of 606 (74.6%) | 8 | 79 (33.1%) | | Comparison |

**One flaw in this rule, found after scoring.** Its text speaks of a lost allergy, diet or exclusion, but the frozen code also counts other unsafe readings. None of the 4 cases lost an allergy, diet or exclusion, and all 4 come from one sentence pattern. The accepted code decides, and nothing was changed afterwards.

**The comparison with the Phase 5 parser is weaker than its p-value.** The 239 sentences come from 61 patterns. Counted by pattern, as a check afterwards, V6 is ahead 6 to 1 (p = 0.125), which could be chance. By the frozen rule, N3 is still met.

### Recommended for activation: none

| Use | Recommendation |
|---|---|
| Ingredient matching, also by meaning (E5) | No model. Matching stays on the simple methods. ANN and DNN are not clearly better than RapidFuzz |
| Camera | No model. It stays off, and the customer picks the ingredient. The two pretrained models are far better than the own CNN, but name too many wrong things |
| Requests | V6 is not recommended. The live parser stays V5. **V5 was not part of this test**, so the result does not say that it is better |

### Why the practice results did not hold

**Details are in the [failure analysis](../evaluation/phase6/FAILURE-ANALYSIS.md)**, which Moayed asked for: no evidence of a pipeline fault, a large difference between practice and test material, and models that do not carry over.

The ANN, the DNN and the photo models had 92% to 99.7% right on practice data and were much weaker on names and photos from other sources. Most likely the practice data was too easy and too similar to the training data to show how they work in real use; this test does not prove the cause. All names and photos reached the models unchanged, so the drop is not a fault of the test run.

The decisions on names and photos are firm. For example, at least 117 of 405 test answers would have to be wrong before the ANN or DNN reached 80%, and at least 102 of 440 before a photo model met the limit for other things. The decision on requests is not firm: it rests on one sentence pattern.

Full numbers with intervals, languages, kinds and times: [names](../evaluation/phase6/matching-results.json), [photos](../evaluation/phase6/vision-results.json), [requests](../evaluation/phase6/requests-results.json). The Phase 5 ANN, DNN and CNN stay rejected. Do not compare Phase 5 and Phase 6 scores as an improvement; the tests differ.

## What each test measures

| Test | Reported | Rules, fixed before any result |
|---|---|---|
| Names | Accuracy, precision, recall, F1; unsupported names accepted; look-alikes, languages and kinds apart; time per name | 80% right; at most 5% unsupported names accepted; better than the best simple method |
| Photos | Accuracy, macro F1 and results per vegetable; share answered and share of answers right; unknown photos accepted, per kind of photo; time per photo | At most 5% of unknown photos accepted; 70% answered; 95% of answers right; better than the best simple method |
| Requests | Whole requests and single facts right; facts missed, wrong and invented; unsafe readings; asked when needed and without need; per language and kind; time per request | 80% of facts right; no allergy, diet or exclusion lost; better than the Phase 5 parser |

**The request test covers single messages only.** Corrections over several messages belong to the conversation memory, which has [its own tests](PHASE6-CONVERSATION-STORAGE.md#second-check-after-pr-151). Recipe coverage, stock and planning are not part of a parser result.

## What is still missing

| Who | What |
|---|---|
| Moayed | A written decision that the camera and the neural matching stay off for the release, and that V5 stays the live parser |
| Moayed and Omar Elnamla | The lecturer's messages about pretrained models and AI-checked answers, kept as proof. The project only has the owners' word |
| A person other than Omar Elnamla | A review of this evaluation |

A better model needs a new version, new test material that nobody on the model side has seen, and new acceptances. That is not part of Phase 6. The failed names, photos and sentences stay private, because they would become practice data.

The checksums of the three tests are in [protocol.json](../evaluation/phase6/protocol.json) with both acceptances: requests `d1b60c90…`, names `64cb90d9…`, photos `23000d02…`.

## AI-assisted answers

**The test answers come from public sources and were checked by two AI models of the same maker. Nobody checked them by hand.** The owners decided this in [Amendment 2](../evaluation/phase6/AI-LABEL-AMENDMENT.md) and [Amendment 3](../evaluation/phase6/AI-ONLY-AMENDMENT.md) on 30 December, before any test was opened. The lecturer's approval is confirmed by Moayed for the first and by Omar Elnamla for the second. The [tool](../../scripts/phase6_ai_labels.py) and its questions were committed before the sessions that they concern.

Claude ran in separate sessions without tools, project files, source answers or predictions. The answers come from `claude-opus-5-6` (first) and `claude-sonnet-5-6` (second); the program also lists small helper calls to `claude-haiku-5-5`. No batch was asked twice.

| Part | First session agrees with the source | Second session | Both sessions agree with each other |
|---|---|---|---|
| Names from the database | 234 of 281 (83.3%, 95% interval 78.5% to 87.2%, kappa 0.75) | 233 of 281 (82.9%, kappa 0.74) | 257 of 281 (91.5%) |
| Vegetable photos | 547 of 805 (68.0%, kappa 0.64) | 528 of 805 (65.6%, kappa 0.61) | All photos: 1,267 of 1,324 (95.7%) |
| Photos of other things | 502 of 519 (96.7%) | 504 of 519 (97.1%) | |

| What was kept | |
|---|---|
| Names | 405 of 473. 38 database names had no session on their side and 7 vague names had fewer than two, so they were left out with their variants. No answer was changed. One typo and one package name were added by a generator with a fixed seed, because each group was one short |
| Photos | 836 of 1,324. All 396 vegetable photos have both sessions on their side; most of the rest show plants, dishes or something else. Fourteen mixed-ingredients photos were added in the same way, because three were missing. No photo looks like one of 6,538 earlier photos |

**Malay check, AI-assisted, never a human one.** Of the six open sentences, three used another English word for the same food, as Malay dictionaries show. One was read correctly, and asking back there is the project's own rule, also in English. One is right but slightly unusual. One pattern was unclear, so its four sentences were left out. The words stay private. No Malay speaker confirmed the sentences.

**Human answers.** Omar Elnamla's 1,064 photo answers missed 5 of 89 controls (5.6%, limit 5%), so they do not count as a human check. They were still respected: every photo they doubt was left out, and 777 of the 836 photos were seen there without doubt. A names file that an AI tool had filled in was refused and not used.

**What this means.** Nobody can say how many test answers are wrong. Two models of one maker can share a mistake. Every decision is therefore written as "on AI-checked answers", and each acceptance record says how many wrong answers would change it, counted with [phase6_firmness.py](../../scripts/phase6_firmness.py).

## Approvals that only people can give

Current lead update, 29 December 2026. Moayed expressly confirms Dr. Sim approved
pretrained E5, MobileNetV3 and EfficientNet. The lecturer-permission item below is
satisfied by that confirmation for these architectures and E5-based ANN/DNN
candidates. No correspondence or signature is fabricated. Independent evaluation
and activation remain required. The corrected final request candidate is separately
versioned `en-ms-grammar-v6-final1`; the final-evaluation handover records its freeze
and the v4 bundle transfer. Historical V5 and earlier pending items remain traceable.

| Who | Approval |
|---|---|
| Lecturer permission | **Confirmed by Moayed on 29 December 2026** for E5, MobileNetV3 and EfficientNet, including E5-based ANN/DNN use. Records the lead confirmation, with no invented lecturer correspondence. Independent acceptance is still required. |
| Moayed | **Done on 30 December:** his own review of the conversation storage, approved with its documented limits ([his words](PHASE6-V16-TECHNICAL-REVIEW.md#moayeds-personal-decision-30-december-2026-approved)). Memory stays off until the release checks are done |
| Moayed and Omar Elnamla | **Done on 30 December:** both accepted the final checksum of each test before it was opened, and Moayed authorised one run of each |
| Moayed | **Open:** a written decision before any model is switched on |
| Both | Done on 29 December: the stricter contract sentence about unclear messages, and [Amendment 1](../evaluation/phase6/LABEL-AMENDMENT.md) |

## Administration and security

| Part | State |
|---|---|
| Security weaknesses found in Phase 6 | Fixed and tested ([below](#security-and-privacy)) |
| Conversation memory: storage, access, separation of customers, deletion | Merged (PR #149), checked after the last fixes (PR #152) and approved by Moayed on 30 December. Off by default |
| PR #153, new text for open safety questions | Checked on `519b320`: 22 tests and the analysis pass, all four GitHub jobs pass, no safety rule changed. It fixes finding 14. It was merged before a review was recorded on GitHub |
| **Still open** | No limit on registrations, which a public deployment needs at the gateway; the [Phase 5 records](#phase-5-evidence-that-is-still-missing) |

Merged: PRs #132, #139, #143, #149, #150, #152, #154, #156 and #157 (Omar Elnamla), #138, #141, #147, #148, #151, #153 and #155 (Moayed).

# First part, 28 December 2026

The rest of this page describes the first part of the work and was correct on that day. Where it differs, the status above is right.

## Status of the assignment

| Part | State |
|---|---|
| Security and privacy | Done: three weaknesses fixed, the rest covered by tests ([below](#security-and-privacy)) |
| Backend reliability | Done: measured before and after ([below](#reliability)) |
| Administration | Done: a page with the final model tests, and no more false zeros in the overview |
| Hard rules of search, planning and repair | Checked in 1,500 random kitchens: no rule broken |
| Request reading (NLP) | Development check only; the protected test is closed |
| Test rules, tools and scoring | Ready as a [draft](../evaluation/phase6/PROTOCOL.md); nobody has accepted it |
| Names for the matching test | 476 candidates collected privately; **not labelled by people yet** |
| Photos for the image test | **Partly collected**; not labelled by people yet |
| Results for improved matching and image models | **Not possible yet:** no candidate was submitted |
| Review of Moayed's and Qaid's Phase 6 changes | **Not possible yet:** no such branch existed on GitHub on 28 December |

## What each person must do

| Who | Action |
|---|---|
| Moayed and Omar Elnamla | Done on 29 December: all seven rules accepted |
| Moayed | Build development data that covers the [listed kinds of names, photos and requests](../evaluation/phase6/DEVELOPMENT_DATA.md), then declare and freeze each candidate |
| Moayed | Review the two changes in your files: the feedback limit in `RequestLimits` and `PreferenceController`. Add `413`, `429` and `503` to the OpenAPI contracts ([list](../modules/administration.md)) |
| Omar Elnamla and one person who develops no model | Label the names and photos, each alone and without AI. A third person settles the differences |
| A Malay speaker | Check the Malay request patterns |
| Qaid | Fix one test that fails on Windows only: `photo_source_test.dart`, "every copy the Android picker made is deleted", compares `/` with `\` |
| A person other than Omar Elnamla | Review this branch |

## Phase 5 evidence that is still missing

Issues #23 to #42 are closed on GitHub, but the [closure record](PHASE5-CLOSURE.md) still lists personal records that nobody has supplied:

- Garrah's statement about sheet A and Qaid's about sheet B: who chose the answers, when, and whether AI was used.
- Moayed's confirmation of the 40 settled answers, and of the spoken permission to run the matching test without those statements. **The matching test therefore departed from its protocol.**
- Omar Elnamla's written acceptance of the amendment, which also covers the 38 meal cases.
- A review by someone who did not do the work.

This branch supplies none of them. No Phase 5 result, script or data file was changed.

## Security and privacy

| Weakness found | Before | After |
|---|---|---|
| Wrong passwords sent at the same time passed the limit of 5 | 14 of 64 were compared | 5 of 64 |
| One customer sending many password changes blocked everyone | 22 of 40 requests of others failed | 0 of 40 |
| A request of any size was read completely, also when signed out | 19 MB was read | Refused above 64 KiB (photos 5 MiB) |
| Recommendation feedback had no limit | 90 of 90 accepted | 30 a minute, then `429` |

The decisions are in [ADR 0004](../decisions/0004-administration-security-and-privacy.md). **Still open:** registration has no limit (60 of 60 accounts were accepted), so a public deployment needs one at the gateway.

These areas already had tests, which passed again: expired and revoked tokens, disabled accounts, roles, and ownership of stores, orders, pantries, plans and quotes; also consent, reset, deletion of old private data, private text in logs, and photos never being read while recognition is off. This was a review by the module's owner with AI help, not an outside penetration test.

**A model cannot switch itself on.** A [test](../../scripts/tests/test_phase6_models_off.py) fails if the live service loads model code, refers to a model file, or copies one into its image.

## Reliability

Measured on one laptop that ran the client, both services and the database ([all numbers](../evaluation/phase6/reliability.json)).

| Situation | Before | After |
|---|---|---|
| Profile page while 400 sign-ins arrive, 95th percentile | 728 ms | 58 ms |
| Other users during many password changes, median | 1,721 ms | 37 ms |
| 12 buyers for 4 packages | 4 orders, none too many | 4 orders, none too many |

- **Database stopped:** sign-in, listings and the readiness check answer `503` in about 1.5 seconds. Everything worked again 2 seconds after it returned, without a restart.
- **Normal traffic:** with 16 requests at once, the 95th percentile was between 19 and 49 ms before and between 29 and 77 ms after. Some pages were slower in the second run. Each state was measured once, just after a start, so this shows neither a gain nor a loss.
- **Order history:** the page reads each order separately (`MarketplaceCheckoutService.listOrders`). With 20 orders it took 12 to 16 ms, so it was left alone.
- No migration, dependency or infrastructure was added.

## Hard rules of recommendations, plans and repairs

[A tool](../../scripts/phase6_invariants.py) builds random kitchens and checks the answers with its own arithmetic: budget, stock, allergies and diet, expiry and storage, totals, leftovers, and that a swap needs confirmation. **1,500 kitchens, no broken rule** ([record](../evaluation/phase6/invariants.json)). Its tests plant faults on purpose, such as an ignored allergy or a wrong total, and it reports every one.

This is objective, automated evidence on made-up data. It does not show that people like the meals. It checks the code on this branch and must run again on Moayed's improved code.

## Request reading

The current parser on 187 development requests ([record](../evaluation/phase6/requests-development.json)):

![Share of stated facts read correctly for each kind of fact](../evaluation/phase6/requests-development.svg)

| | Result |
|---|---|
| Stated facts read correctly | 375 of 512 (73%); the agreed minimum is 80% |
| Whole request correct: English, Malay, mixed | 51 of 121, 3 of 42, 0 of 24 |
| Facts that were invented | 44 |
| Requests treated as understood although an allergy, diet or exclusion was lost | 0 of 187 |

When it misses an allergy or an unwanted food, it asks instead of guessing. **These are not acceptance results:** AI wrote the sentence patterns, no Malay speaker has checked them, and the parser's developer may read them.

## Why the new tests are larger

![Chance to pass the 80% rule with 43 and with 400 names](../evaluation/phase6/sample-size.svg)

A method that is really right for 75% of names would have passed the Phase 5 test in 22% of cases by luck. With 400 names that falls to 1%. The Phase 5 failures stand: the rule was set before the test, and it was not met.

Do not put Phase 5 and Phase 6 scores side by side as an improvement. The names, photos and number of possible answers differ ([explanation](../evaluation/phase6/PROTOCOL.md#comparing-with-phase-5)).

## Model decisions

| Model | Candidate submitted | Decision |
|---|---|---|
| ANN, DNN, CNN of Phase 5 | Tested once, failed | **Stay off** |
| Embedding similarity, embedding ANN, embedding DNN | No | Not tested, stays off |
| Improved CNN, MobileNetV3, EfficientNet-B0 | No | Not tested, stays off |
| Improved request parser | No | Not tested; the current parser stays |

## Limits

- The proposed answers for the 476 names came from machine sources and contain mistakes. That is why people label them blind.
- One person's laptop holds the test material. It is not in Git, and model developers must not receive it, also not after a failed test.
- The Windows-only failure in `photo_source_test.dart` has not been seen on CI, which runs on Linux.

## Commands

```sh
python scripts/phase6_evaluation.py gate
python scripts/phase6_invariants.py --worlds 1500 --out <file>
python scripts/phase6_requests.py --patterns docs/evaluation/phase6/request-patterns-development.json --each 4 --out <file>
python scripts/reliability_probe.py --origin http://127.0.0.1:18080 --label after --out <file>
uv run --script scripts/phase6_charts.py
```

Run the probe only against a throwaway stack: it creates accounts and orders.

## Checks

| Check | Result |
|---|---|
| Java, complete suite | 356 passed |
| AI service | 318 passed |
| Evaluation scripts | 197 passed, 11 skipped (they need the training environment) |
| Protected data check | Passed |
| Flutter format and analyze | No issues |
| Flutter tests | 182 passed, **1 failed**: the Windows-only test above, in Qaid's module, not touched by this branch |

GitHub's Foundation jobs have not run on this branch. They start when the pull request is opened.
