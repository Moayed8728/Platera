# Phase 6: review of the submitted candidates and merged changes

For Moayed Mohamed and Omar Qaid. 28 December 2026, branch `feature/admin-phase6-candidate-review`, based on `main` `9b9843e` (PRs #133–#137). Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). **This is not a human approval, and no protected test was opened.**

**Update, 29 December 2026:** all four findings are fixed in PR #138. See the [review of the fixes](PHASE6-FIX-REVIEW.md), which has three new findings.

**Result: the merged code keeps every hard rule we can check, but three things need a fix or a decision before the request test opens.**

## Findings

| # | Owner | Finding | Effect today |
|---|---|---|---|
| 1 | Moayed | The parser reads some allergies as a wish for that food | None for customers: Java refuses these sentences. The frozen candidate has the same fault |
| 2 | Moayed | The frozen request candidate is not the parser that runs | A test of it would say nothing about the live service |
| 3 | Moayed | "No plan fits" gives the wrong reason when only the budget is too small | Customers are told that safety information is missing |
| 4 | Qaid | `photo_source_test.dart` still fails on Windows | None in the app; the test compares `/` with `\` |

### 1. An allergy read as a preference

| Sentence | Result in Python |
|---|---|
| `RM30 for two, allergic egg` | `PARSED`, egg is **preferred** |
| `RM30 for two, alahan egg` | `PARSED`, egg is **preferred** |
| `RM30 for two, with zero egg` | `PARSED`, egg is **preferred** |

`understand_request` in `understanding.py` (frozen) and `understanding_v3.py` (live) both do this. The parser knows `allergic to` but not `allergic` alone. In the first two cases it does set `allergy_statement` to `UNRESOLVED`, yet still answers `PARSED`.

We tried 1,248 sentences: 52 ways to state or deny a restriction, 3 openings and 8 foods. Python understood 354 and got 66 wrong, all with the three wordings above. Java accepted 72 and got **none** wrong, because `RecommendationIntentV2` refuses the rest. That second check is the only protection, so please keep it.

Suggested fix: ask back whenever `allergy_statement` is `UNRESOLVED`, and treat `zero` like `no`. The protected requests contain none of these wordings, so this report gives nothing away.

### 2. Two parsers

PR #137 connected `understanding_v3` (`en-ms-grammar-v3-dev1`) to the live service. The frozen list in `candidate-submission-v1.json` still names the older `english-malay-parser`. Please decide before the test opens:

- declare the live parser, after the fix above, as its own candidate with commit and checksum; and
- keep `english-malay-parser` for comparison or withdraw it.

Its 92 of 94 correct requests come from public patterns that were read while it was written, so they are not a test result.

### 3. The wrong reason for an impossible plan

`MealPlanController.reasons` now removes `NO_SCHEDULE_WITHIN_VALIDATED_STOCK_AND_BUDGET`, and the default became `UNVERIFIED_FACT`. The app then shows "No plan fits. PLATERA doesn't have enough checked storage, allergy or diet information…". We lowered the budget to 1 sen in invented kitchens that had a plan with something to buy: in 73 of 143 cases the planner answered `INFEASIBLE` with only this reason.

Before the change the answer was `BUDGET`, which can also be wrong when stock is the cause. A reason of its own, such as "No meals fit your budget with today's stock", would be true in both cases. It needs a new code in the contract and a text from Qaid.

## What was checked

| Check | Result |
|---|---|
| Declared source files and scoring tool against their checksums | All match |
| Model files (bundle v4, 544 MB) | **Not checked:** they are only on Moayed's computer |
| Hard rules in 3,000 invented kitchens, two seeds | No rule broken ([1](../evaluation/phase6/invariants-review-20270113.json), [2](../evaluation/phase6/invariants-review-20261228.json)) |
| New: another meal on one day of a saved plan | 948 changes, 489 with a plan: no other day changed, no rule broken |
| Java, complete suite with PostgreSQL and the AI service | 398 passed |
| AI service and evaluation scripts | 571 passed, 11 skipped (they need the training environment); one test was added afterwards and passes |
| Flutter: start-up, session and administration tests | 65 passed |
| Flutter: photo picker test | 3 passed, 1 failed (finding 4) |
| Foundation on GitHub for `9b9843e` | Passed |

The rule checker did not cover the new one-day change, so it was [extended](../../scripts/phase6_invariants.py). A planted fault shows that it notices when another day changes.

**Session and start-up changes (PR #133):** nothing blocks them. The app keeps the sign-in when the server cannot be reached, and deletes it on `401` or `403`. One limit: if the phone cannot delete the token at sign-out, the app now ignores that silently, and the next start may sign the person in again. Omar Elnamla still has to confirm this review.

## State of the tests

All three stay closed.

| Test | Ready | Missing |
|---|---|---|
| Matching | 471 names. 13 of the earlier 476 also appeared in the new development data; they were removed and 8 new names added. No overlap is left | Labels by two people |
| Requests | 244 requests, no overlap with the development data | Findings 1 and 2, a check by a Malay speaker |
| Photos | Collection continues | The rest of the photos, comparison with the development photos, labels by two people |

Also needed for each test: decisions on M2, M3, V2, V3, V4, N2 and N3, the frozen data checksum, both acceptances and the authorisation. **One point for M3:** the submitted logistic regression uses the same E5 embeddings as the neural models. That makes it a much stronger "simple method" than in Phase 5. Please confirm that this is intended.

## What each person must do

| Who | Action |
|---|---|
| Moayed | Fix or answer findings 1 to 3; submit the live parser; send the bundle to Omar Elnamla |
| Moayed and Omar Elnamla | Decide the seven proposed rules |
| Qaid | Fix finding 4; agree the text for finding 3 |
| Omar Elnamla and one person who develops no model | Label the names, each alone and without AI |
| Omar Elnamla | Decide on [ADR 0006](../decisions/0006-conversational-context-proposal.md) |

**Prepared questions for ADR 0006, not a decision.** The draft does not say what happens to a stored conversation when an account is disabled, whether creating and changing contexts is rate limited, or how long a deleted allergy code stays in database backups.
