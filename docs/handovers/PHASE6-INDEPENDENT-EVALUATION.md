# Phase 6: independent evaluation and reliability

For Moayed Mohamed (lead). 28 December 2026, Omar Elnamla, branch `feature/admin-phase6-independent-evaluation`, based on `main` `84b5097`. Refs #43. Prepared with AI assistance (Claude Code). **This is not a human approval of anything.**

**Status on 30 December 2026, after PR #161: every Phase 6 model decision is still BLOCKED.** All three tests are frozen and accepted by Omar Elnamla. They wait only for Moayed's yes to the three checksums. No protected test was opened, so there is no independent result for any Phase 6 candidate. Nothing is accepted or rejected, and all neural models stay off. All models and files have arrived; what is missing are labels, a language check and acceptances by people ([list](#what-is-still-missing)). The security and reliability work is done.

## Decisions per candidate

"Development" numbers come from Moayed's own practice data. They are not a test result and count for no decision.

| Candidate | Development, from [Moayed's report](../evaluation/phase6/COGNITIVE-REPORT.md) | Independent result | Decision |
|---|---|---|---|
| E5 similarity (`embedding`) | 182 of 308 names (59.09%); 46 of 111 unsupported names accepted | None | **BLOCKED** |
| ANN on E5 (`ann-20261229-risk2-v1`) | 283 of 308 names (91.88%); 0 of 111 unsupported names accepted | None | **BLOCKED** |
| DNN on E5 (`dnn-20261228-risk2-v1`) | 292 of 308 names (94.81%); 2 of 111 unsupported names accepted | None | **BLOCKED** |
| Own CNN (`custom-improved`) | 66.9% of known photos answered. **The rule asks for 70%** | None | **BLOCKED** |
| MobileNetV3 (`mobilenetv3`) | 99.58% of known photos; 99.92% answered | None | **BLOCKED** |
| EfficientNet-B0 (`efficientnet-b0`) | 99.66% of known photos; 98.66% answered | None | **BLOCKED** |
| Request parser (`en-ms-grammar-v6-final1`) | Corrected meat/egg ambiguity, 13 new development regressions passed. V5 retained for provenance | None | **BLOCKED pending independent acceptance** |
| Phase 5 ANN, DNN and CNN | – | ANN 26 of 43 names, DNN 25 of 43, best simple method 28 of 43. CNN accepted 19 of 200 unknown photos | **REJECTED** in Phase 5. Not tested again |

**Recommended for activation: no model.** Matching stays on the simple methods, the camera stays off, and the live request parser stays as it is: written rules, no neural model.

## What each test measures

| Test | Reported | Rules, fixed before any result |
|---|---|---|
| Names | Accuracy, precision, recall, F1; unsupported names accepted; look-alikes, languages and kinds apart; time per name | 80% right; at most 5% unsupported names accepted; better than the best simple method |
| Photos | Accuracy, macro F1 and results per vegetable; share answered and share of answers right; unknown photos accepted, per kind of photo; time per photo | At most 5% of unknown photos accepted; 70% answered; 95% of answers right; better than the best simple method |
| Requests | Whole requests and single facts right; facts missed, wrong and invented; unsafe readings; asked when needed and without need; per language and kind; time per request | 80% of facts right; no allergy, diet or exclusion lost; better than the Phase 5 parser |

**The request test covers single messages only.** Corrections over several messages belong to the conversation memory, which has [its own tests](PHASE6-CONVERSATION-STORAGE.md#second-check-after-pr-151). Recipe coverage, stock and planning are not part of a parser result.

## What is still missing

| Test | Ready | Missing |
|---|---|---|
| Requests | **Frozen:** 239 sentences (153 English, 50 Malay, 36 mixed), both parsers. Checksum `d1b60c90ccaac28e2480d393a1c78c450f781d4ae43c4b693eac604f7bb76c0b` | Moayed's acceptance |
| Names | **Frozen:** 405 names, all seven methods. Checksum `64cb90d9fbf7ddc825ee0312ee38af477fef4ad99418c945906b768776e43491` | Moayed's acceptance |
| Photos | **Frozen:** 836 photos (396 vegetables, 440 others), all five methods. Checksum `23000d02fa9e279a6d602dce7045857407eece2428f7b25c921a734daffae76e` | Moayed's acceptance |

Omar Elnamla accepted all three checksums on 30 December, before any test was opened.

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

**Malay check, AI-assisted, never a human one.** Of the six open sentences, three used another English word for the same food, as Malay dictionaries show. One was read correctly, and asking back there is the project's own rule, also in English. One is right but slightly unusual. One pattern was unclear, so its four sentences were left out. The words stay private, because the test is still closed. No Malay speaker confirmed the sentences.

**Human answers.** Omar Elnamla's 1,064 photo answers missed 5 of 89 controls (5.6%, limit 5%), so they do not count as a human check. They were still respected: every photo they doubt was left out, and 777 of the 836 photos were seen there without doubt. A names file that an AI tool had filled in was refused and not used.

**What this means.** Nobody can say how many test answers are wrong. Two models of one maker can share a mistake. Every decision will be written as "on AI-checked answers", and [phase6_firmness.py](../../scripts/phase6_firmness.py) will say how many wrong answers would change it.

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
| Moayed and Omar Elnamla | The final checksum of each test. Moayed already authorises the name and photo runs once labels, data and checksums are final |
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
