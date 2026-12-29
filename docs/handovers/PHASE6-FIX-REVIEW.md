# Phase 6: review of the fixes in PR #138

For Moayed Mohamed and Omar Qaid. 29 December 2026, branch `feature/admin-phase6-candidate-review`, checked on `main` `a6b7689`. Refs #43. Prepared for Omar Elnamla with AI assistance (Claude Code). **This is not a human approval, and no protected test was opened.**

**Update, after PR #148:** 1,500 small and 180 large invented kitchens, no rule broken, all 155 existing plans found ([record](../evaluation/phase6/invariants-conversation-review.json)). Findings 9 to 14 are in the [storage handover](PHASE6-CONVERSATION-STORAGE.md#second-check-after-pr-151). Finding 8 is still open after PR #151, and the parser is not declared final.

**Update, 29 December 2026, after PR #141 (`d5a2d62`):** findings 5 and 6 are fixed, and 7 is almost gone. See [the second check](#second-check-after-pr-141).

**Result: all four findings of the [first review](PHASE6-CANDIDATE-REVIEW.md) are fixed. The fix for finding 3 causes a new problem: the planner now misses plans that it found before. Please fix that first.**

## The four earlier findings

| # | Finding | Now |
|---|---|---|
| 1 | Allergy read as a wish for that food | **Fixed.** 1,248 sentences with 52 ways to state a restriction: 180 wrong with the old parser, 0 with the new one |
| 2 | The declared parser was not the live one | **Fixed.** The live parser is [declared](../evaluation/phase6/parser-safety-v1/candidate.json), and a test compares its checksums |
| 3 | Wrong reason when only the budget is too small | **Fixed.** The named lowest cost was right in every kitchen where we calculated it ourselves. See finding 5 |
| 4 | Photo test failed on Windows | **Fixed.** It passes on Windows |

The sentences are a new set, so 180 cannot be compared with the 66 in the first review.

## New findings

| # | Owner | Finding | Effect |
|---|---|---|---|
| 5 | Moayed | Explaining the budget uses up the search limit of the plan itself | Customers get no plan, or a dearer one, although a good plan exists |
| 6 | Moayed | `RM30.0` is no longer understood | The service asks back although the budget is clear |
| 7 | Moayed | "No plan fits" sometimes does not say that allergy or diet information is missing | Small: the answer is safe but incomplete |

### 5. The planner misses plans that exist

When a set of meals is over budget, `plan_meals` searches it a second time without the budget, to find the lowest cost. Both searches share the same 20,000 steps. With several recipes, the explanations use up the steps before the affordable meals are tried.

We calculated the exact answer for 360 invented kitchens with 3, 5 or 8 recipes. A plan within the budget exists in 302.

| | Before PR #138 | Now | Trial: explain last |
|---|---:|---:|---:|
| Plan found | 279 | **228** | 279 |
| Plan exists but not found | 23 | **74** | 23 |
| Found at the lowest cost | 219 | **147** | 219 |

The development catalogue has one recipe, so today's demo does not show this. We saw it from three recipes on.

**Suggested fix:** try every set of meals within the budget first. Only when none fits, use the remaining steps for the explanation. We tried this in a private copy: it gave the numbers in the last column and still explained the budget correctly. Moayed's code was not changed.

Check it with `uv --directory ai-service run --locked python ../scripts/phase6_invariants.py --worlds 1500 --large 60`; `existsButNotFound` should fall to 0, 0 and 10.

### 6. `RM30.0`

`EXCLUSION` in `understanding_v4.py` treats `0` followed by a space as "without". In `RM30.0 for two` it matches the last zero. `RM30`, `RM30.5` and `RM30.50` work. Suggested fix: do not match a `0` that follows a digit, point or comma.

This changes a declared file. **Please fix it before the parser is frozen**, and declare the new checksum.

### 7. A missing hint

In 4 of 220 "no plan fits" answers for customers with an allergy or diet, a plan would exist if a product without checked information turned out to be safe. The answer names other reasons only. Before PR #138 the app asked for more information here.

## What was checked

| Check | Result |
|---|---|
| Hard rules in 3,000 invented kitchens, two seeds | No rule broken ([1](../evaluation/phase6/invariants-fix-review-20270113.json), [2](../evaluation/phase6/invariants-fix-review-20261229.json)) |
| New: is the reason for "no plan" and the named lowest cost true? | Yes in all of them |
| Moayed's new development sentences against the closed request test | No overlap |
| AI service tests | 402 passed |
| Evaluation script tests | 199 passed, 11 skipped (they need the training environment); afterwards 4 tests were added and all 15 of the rule checker pass |
| Java: request and meal plan tests | Passed. The complete suite was not repeated here |
| Flutter on Windows: photo, recommendation and customer flow tests | 68 passed |
| Foundation on GitHub for `a6b7689` | Passed |

The [rule checker](../../scripts/phase6_invariants.py) now calculates the lowest cost itself and compares it with the answer. Planted faults show that it notices a wrong cost and a false reason. It was also corrected: it used to trust an allergen list with a code that nobody can match, which the service rightly refuses.

## What each person must do

| Who | Action |
|---|---|
| Moayed | Fix finding 5, then 6; declare the parser again; answer finding 7; send the model bundle |
| Moayed and Omar Elnamla | Decide the seven proposed rules in the [draft protocol](../evaluation/phase6/PROTOCOL.md) |
| Qaid | Confirm the new texts for "no plan fits" |
| Omar Elnamla | Confirm this review, the session review and [ADR 0006](../decisions/0006-conversational-context-proposal.md) |

All three model tests stay closed.

## Second check, after PR #141

| # | Finding | Now |
|---|---|---|
| 5 | The planner misses plans that exist | **Fixed.** 279 of 302 found, 23 missed, 219 at the lowest cost: the same as before PR #138 |
| 6 | `RM30.0` | **Fixed**, also for `RM5.0` and `RM12.0`. No wrong reading in the 1,248 allergy sentences |
| 7 | Missing hint about unchecked information | **Almost.** 1 of 186 answers, before 4 of 220. We accept this |
| 8 | **New, Moayed, small:** "chicken" can mean the wrong food | See below |

**Finding 8.** "Chicken" or "ayam" now means the only catalogue entry whose name is or starts with "chicken". If that entry is "chicken egg" or "chicken stock", the customer gets that. The demo catalogue has only "chicken breast", so it does not happen there. Java uses the same rule. Suggested fix: a list of the names that count as chicken meat.

**The 35 of 37 shared sentences** are a real improvement, but the parser was changed after reading them. They are development evidence and do not replace the closed request test. We did not repeat the live run. None of these sentences overlaps with the closed test.

Checked: 3,000 invented kitchens with no broken rule; 416 AI service tests and 42 Java request tests passed. The 5 Java tests that need the AI service were skipped here; they are part of Foundation, which passed on GitHub for `d5a2d62`.

**Android:** at `a6a149e`, before PR #141, the debug and the release APK were built on Omar Elnamla's computer and both opened the sign-in screen on an Android 16 emulator. The release was signed with a temporary key, which was deleted, so the signing setup works. Not tested: signing in, a real phone or tablet, and the reported tablet crash.
