# Phase 6: Quality and refinement

**Started:** 28 December 2026 (planned: 13–16 January 2027) · **State: in progress** · Previous: [Phase 5](phase-5-scientific-evaluation.md) · [Index](MASTER-INDEX.md)

The [final coordination follow-up](../handovers/PHASE6-COGNITIVE-COORDINATION.md)
tracks the merged owner work, explains why the planner now searches before it
diagnoses, and records the V5 decimal-money candidate and memory approval status.

The final Cognitive review fixes and independent acceptance handoff are recorded
in the [acceptance preparation](../handovers/PHASE6-COGNITIVE-ACCEPTANCE.md).
It covers safety scope, parser identity, structured failure reasons and tests.

The follow-up [language/context study notes](phase-6-language-and-context.md) cover
the next Cognitive branch after PR #136: versioned grammar, in-text corrections,
preference integration and a concrete, unimplemented memory/privacy proposal.

This record covers `main` up to [`a6b7689`](https://github.com/Moayed8728/Platera/commit/a6b7689) (PR [#138](https://github.com/Moayed8728/Platera/pull/138)); sections 6 and 7 describe the work before PR #136. Update it as the phase continues.

Moayed's subsequent Cognitive feature-branch delivery is covered separately in
the [Cognitive engineering study guide](phase-6-cognitive-engineering.md), including
concepts, source files, actual training outcomes, failed approaches and limits.
It has not yet received independent model acceptance or academic pretrained approval.

## 1. Objectives

Make the app reliable, secure and pleasant to use, fix what Phase 5 found, and prepare fair tests for improved AI models. Issue [#43](https://github.com/Moayed8728/Platera/issues/43).

## 2. Implemented features

**Omar Elnamla (PR [#132](https://github.com/Moayed8728/Platera/pull/132))**
- Stronger sign-in limit, request size limit, feedback limit, and clear answers when the database is down.
- An admin page with the final model tests.
- Draft rules and tools for the next model tests.

**Omar Qaid (PRs [#133](https://github.com/Moayed8728/Platera/pull/133), [#134](https://github.com/Moayed8728/Platera/pull/134))**
- Start-up recovers from damaged storage and lost connection instead of loading forever.
- Signing setup for release APKs.
- Faster home page, tablet layout, calmer search, clearer sizes and order times.
- Clearer assistant, plan, repair and feedback messages.
- Collection, repair, what-if and feedback checked on screen with live services.

**Moayed Mohamed (PRs [#136](https://github.com/Moayed8728/Platera/pull/136)–[#138](https://github.com/Moayed8728/Platera/pull/138))**
- Improved matching and photo models, delivered for review and switched off.
- Requests in English, Malay or both, with corrections inside one message.
- Allergy wordings are no longer read as a wish for that food.
- "No plan fits" gives the real reason and the lowest budget that works. A one-day change keeps the other days.

**After PR [#138](https://github.com/Moayed8728/Platera/pull/138), on Omar Qaid's branch `feature/marketplace-phase6-completion`:** plainer plan reasons, a retry that keeps the customer's choices, a Malay example, and the remaining what-ifs checked on screen.

**Garrah Thabit:** no Phase 6 work was on `main` at this point.

## 3. Technologies and concepts introduced

Release signing, [debounce](CONCEPTS.md#debounce), [invariant testing](CONCEPTS.md#invariant-testing), load measurement with percentiles, sample-size planning.

## 4. Algorithms and architectural decisions

- A sign-in attempt is counted **before** the password is compared, so parallel guesses cannot slip through.
- Passwords are hashed without holding a database connection.
- A lost connection keeps the sign-in; only a real refusal (401 or 403) deletes it.
- Prices and stock are never cached for checkout.
- The next model tests use at least 400 names. With 43, a method that is right 75% of the time passes the 80% rule in 22% of cases by luck; with 400, in 1% ([protocol](../evaluation/phase6/PROTOCOL.md)).

## 5. Relevant source files

- [RequestGuard.java](../../backend/src/main/java/com/platera/core/config/RequestGuard.java), [LoginThrottle.java](../../backend/src/main/java/com/platera/administration/auth/LoginThrottle.java)
- [session.dart](../../mobile/lib/core/session/session.dart), [app_router.dart](../../mobile/lib/core/routing/app_router.dart), [marketplace_discovery.dart](../../mobile/lib/features/marketplace/presentation/marketplace_discovery.dart), [build.gradle.kts](../../mobile/android/app/build.gradle.kts)
- [phase6_evaluation.py](../../scripts/phase6_evaluation.py), [phase6_invariants.py](../../scripts/phase6_invariants.py), [reliability_probe.py](../../scripts/reliability_probe.py)

## 6. Dataset and model development

- 471 names collected privately; people have not labelled them.
- 243 closed test sentences for the request parser. A Malay speaker still has to check 23 of them.
- 1,310 photos collected; people have not labelled them.
- 48 request patterns in English, Malay and mixed language for development. No Malay speaker has checked them.
- Moayed submitted five neural candidates and a request parser ([list and decisions](../handovers/PHASE6-INDEPENDENT-EVALUATION.md#decisions-per-candidate)).
- The scoring code was frozen on 29 December, before any test was opened.

## 7. Training and evaluation results

**No independent result exists for any Phase 6 model on 29 December 2026: every decision is blocked by missing labels, declarations or files.** Development measurements of the first part:

| Measure | Before | After |
|---|---|---|
| Wrong passwords compared, 64 at once | 14 | 5 |
| Other users failing during many password changes | 22 of 40 | 0 of 40 |
| Profile page during 400 sign-ins, 95th percentile | 728 ms | 58 ms |
| Offers requested after stores on the home page | 0.8–1.4 s later | Within 0.02 s |

- Rules in 1,500 random kitchens: none broken.
- Request reading: 375 of 512 facts right (73%; minimum 80%). Whole requests right: 51 of 121 English, 3 of 42 Malay, 0 of 24 mixed.
- Customer journeys: as in Phase 5, except that correct refusals rose from 65 to 66 of 67.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| Endless loading when the phone's secure storage was damaged | Opens sign-in |
| Signed-in customers saw the sign-in form when offline | "Can't reach PLATERA", with a retry |
| Real stores' offers were hidden without a demo category | Shown now |
| The app still said "Turn on personalization first" after it was on | Fixed in [`b1237dd`](https://github.com/Moayed8728/Platera/commit/b1237dd) |
| Release APKs were unsigned, which may explain failed installs | Signing set up, but **never built or tested** |

## 9. Failed approaches

- **Finding the tablet crash by reading code.** No tablet or log was available, so the cause is still unknown.

## 10. Commits, pull requests and issues

PRs [#132](https://github.com/Moayed8728/Platera/pull/132)–[#134](https://github.com/Moayed8728/Platera/pull/134). Issue [#43](https://github.com/Moayed8728/Platera/issues/43) (open). [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-6).

## 11. Team contributions

| Person | Work | Commits |
|---|---|---|
| Omar Qaid | App refinement and live screen checks | 5 |
| Omar Elnamla | Security, reliability, admin page, model test preparation | 4 |

## 12. Testing and acceptance evidence

- Java 356 and Python 318 tests passed on Elnamla's branch; Flutter 198 on Qaid's latest branch.
- The four CI jobs passed on `main` [`fe03ecd`](https://github.com/Moayed8728/Platera/commit/fe03ecd).
- Screens: [phone](../evidence/mkt-phase6-phone-before-after.png), [tablet size](../evidence/mkt-phase6-tablet-before-after.png), [live flows](../evidence/mkt-phase6-live-flows.png). All in Chrome.
- No review is recorded on [#132](https://github.com/Moayed8728/Platera/pull/132), [#133](https://github.com/Moayed8728/Platera/pull/133) or [#134](https://github.com/Moayed8728/Platera/pull/134).

Sources: [independent evaluation](../handovers/PHASE6-INDEPENDENT-EVALUATION.md), [customer refinement](../handovers/MKT-PHASE6-REFINEMENT.md).

## 13. Outstanding limitations

- APKs not built, and no test on a physical phone or tablet.
- Start-up time, dropped frames and memory not measured.
- Repair can offer a dear basket: RM35.80 when RM24.60 was enough. The code prefers few changes over price.
- Changing the number of people can change the meals. The same fault for a one-day change, and the budget being blamed for a sold-out product, were fixed in PR [#138](https://github.com/Moayed8728/Platera/pull/138).
- An impossible plan can be reported as an unfinished check ([customer review of PR #141](../handovers/MKT-PHASE6-REFINEMENT.md#customer-review-of-pr-141)).
- Seven proposed rules for the next model tests are not accepted yet.
- Elnamla's review of the changed sign-in start-up code is not recorded.

## 29 December follow-up

The earlier findings above are historical. The public shared replay reached 35/37
under commit 1408da2. The [schedule follow-up](phase-6-schedule-completeness.md)
explains removal of the extra schedule cutoff, the exhaustive comparison and the
lead's revised memory decision requiring Qaid and Elnamla review.

## 30 December: AI-assisted test answers

The team found no Malay speaker and nobody who knows all the regional foods. At Moayed's request, and with the lecturer's
approval as he confirms it, both owners accepted [Amendment 2](../evaluation/phase6/AI-LABEL-AMENDMENT.md): Claude checks the
source answers blind, people decide its questions and check a random sample. The method, the agreement and the weak points are in
the [evaluation report](../handovers/PHASE6-INDEPENDENT-EVALUATION.md#ai-assisted-answers). The pass rules stayed the same, and no
protected test had been opened when this was written.

Later the same day Moayed asked to go on without any human check, and Omar Elnamla confirmed that the lecturer approved this
specific change. [Amendment 3](../evaluation/phase6/AI-ONLY-AMENDMENT.md) replaced the human sample with a second blind AI session.
An AI never changes a source answer; disputed cases were left out. All three tests were then frozen.

## 30 December: results of the final model tests

Both owners accepted the three checksums, Moayed authorised one run of each, and all three tests were run once on new material.
**No candidate passed.** On AI-checked answers, the ANN had 51% and the DNN 51% of 405 names right (rule: 80%), and neither was
clearly better than RapidFuzz (49%). The best photo model named 70% of the vegetables correctly, but every candidate called at least
28% of the other photos a vegetable (rule: at most 5%). The V6 parser read 91% of the facts right, but had 4 unsafe readings
(rule: none).

**Lesson:** the ANN, the DNN and the photo models had 92% to 99.7% on practice data. Most likely that data was too similar to the
training data to show how a model works on new sources. The [failure analysis](../evaluation/phase6/FAILURE-ANALYSIS.md) found
no pipeline fault: 68% of the practice names contain the exact catalogue name against 22% of the test names, and all practice photos
are 128 × 128 pixels from one dataset. Next time, a part of the practice data should come from a source that the training never saw.

All neural models stay off. See the [report](../handovers/PHASE6-INDEPENDENT-EVALUATION.md#decisions-per-candidate) and one
acceptance record per candidate in [docs/evaluation/phase6](../evaluation/phase6/).
