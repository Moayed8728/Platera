# Phase 6: independent evaluation and reliability

For Moayed Mohamed (lead). 28 December 2026, Omar Elnamla, branch `feature/admin-phase6-independent-evaluation`, based on `main` `84b5097`. Refs #43. Prepared with AI assistance (Claude Code). **This is not a human approval of anything.**

**Result: the security and reliability work is done, and the model tests are prepared but closed.** No Phase 6 model was submitted, so no model was tested and no model result exists. The ANN, DNN and CNN of Phase 5 stay off.

**Update, 29 December 2026.** Omar Elnamla and Moayed accept all rules, before any test was opened. Still **no result for the ANN, DNN, E5, CNN, EfficientNet or request parser**, so nothing is accepted or rejected in Phase 6. Development numbers are not a test. All neural models stay off. What each test waits for:

| Test | Ready | Missing |
|---|---|---|
| Requests | Test sentences, tool, scoring. **No labels needed, so this can be first** | A Malay speaker's check of 23 sentences on a private page; Moayed declares the parser final, or fixes finding 8 first |
| Matching (ANN, DNN, E5) | 476 names, tool, scoring | Labels by two people; Moayed's model files (544 MB) |
| Photos (CNN, MobileNet, EfficientNet) | Tool, scoring, about 290 of 1,032 photos | The other photos, because the source is overloaded; labels by two people; the model files |

After that, each test needs both acceptances of its final checksum and Moayed's authorisation, which he has given for the request test. It then runs once.

**The request test was rehearsed on 189 public practice sentences**, with the old and the new parser, up to the decision per rule. The tools work. Moayed knows these sentences, so the numbers are not a result. One of the 244 closed test cases, a single word, also stood in a public test file and was removed; the other 243 share nothing with the developers' files.

**Academic approval still missing:** the lecturer's permission to use pretrained models. It concerns E5, the ANN and DNN built on it, MobileNet and EfficientNet. Moayed's reports call it unconfirmed. The exact and alias methods, RapidFuzz, the team's own CNN and the request parser do not need it. Moayed, as project lead, should ask the lecturer; a "no" means that these models are reported as development work only.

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
