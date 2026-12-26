# Responsible AI scenario results, 25 December 2026

## Finding 4: the ranking often ignored the price and what the customer dislikes (fixed)

**Fixed by Moayed in `e343b00` on 27 December 2026.** Equal scores are now ordered by `weighted_score`. On `main` `62a5af3`, `evaluation_smoke.py` passes all ranking and learning cases: mean reward 0.95 with learning and 0.38 without, on invented rounds. The original finding follows.

Found on 26 December 2026 on `main` `ec4d9a7`. When a customer has no food in the pantry, that one input already gives the lowest rating at full strength, and other low ratings cannot lower the score further. Many baskets then get exactly the same score, and equal scores are ordered by ID.

| Case, without pantry food | Result | Expected |
|---|---|---|
| The same meal for RM29.50 and RM13.50 | Both score 32.54; the ID decides, so **RM29.50 can come first** | The cheaper one first |
| The first meal is rejected five times | **Still first** | It moves down |
| A simulated customer who likes one of three meals, 40 rounds | Liked meal first in **0 of 40** | More often than without learning |

**Update, 27 December 2026:** recommendations are now live in Java, still with this ranking (both cases fail on `main` `48a6457`). The live route never sends pantry food, so equal scores are its normal case and a customer can see the dearer basket first.

No budget, stock or allergy rule is broken. Learning is not live, but "learning" would have no visible effect for a customer who only rejects.

**Suggested fix (Moayed):** break ties with `weighted_score`, which `ranking.py` already calculates. In an unsaved trial on the same 40 rounds, the liked meal came first 38 times with learning and 15 times without, and the cheapest meal always came first without learning. These rounds are invented, so this shows that the fix works, not that customers benefit.

**Correction:** the earlier "cheaper basket first" case passed only because its name came first in the alphabet. It now uses names that a tie gets wrong, and it fails until this is fixed. Record: [smoke test](../harness/smoke-2026-12-26-d8de29d.json).

## Finding 3: an allergy spelled differently was treated as safe (fixed)

**Fixed by Moayed in `e488f7e` on 26 December 2026.** The rules now accept only the 14 contract codes and ask when a word is not one of them. All 27 rule scenarios pass on `main` `ec4d9a7` ([record](results-main-2026-12-26.json)). The original finding follows.

Found on 26 December 2026 on `main` `3a9eb30`. The rules compare allergy names letter by letter. If the customer's word differs from the word in the reviewed declaration, the allergen counts as **absent** and the basket is offered.

| Customer's allergy | Declared allergen | Result | Safe result |
|---|---|---|---|
| peanut | peanut | Blocked | Blocked |
| peanuts | peanut | **Basket offered** | Blocked, or ask |
| prawn | crustaceans | **Basket offered** | Blocked, or ask |

**It would happen in normal use.** The meal-plan contract uses `peanuts`, `eggs` and `crustaceans`, while the request parser returns `peanut`, `egg` and `prawn`. Nothing is live yet, so no customer is affected.

**Suggested fix (Moayed):** use the 14 codes of the contract everywhere: translate the parser's words into them, accept only these codes in `SafetyFact` and `Constraints`, and answer `UNKNOWN` for any other word. Two scenarios in `responsible_ai_scenarios.py` check this.

## Rerun on `main` after the fixes

Run on 25 December 2026 at `cbcdd5c`, which has the same engine and parser code as `main` `af10dee`.

| Part | First run | Now |
|---|---|---|
| Rules, search and ranking scenarios | 24 / 25 | **25 / 25** |
| Request understanding, original set | 33 / 38 | **38 / 38** |
| Request understanding, [new phrasings](../requests/rephrased-v0.1/requests.json) | — | **28 / 28** |
| Benchmark cases | 37 / 37 | 37 / 37 |
| Exact search methods against the optimum | 150 / 150 each | 150 / 150 each |

- **Finding 1 is fixed.** The parser now asks when an allergy comes after the ingredient.
- **Finding 2 is fixed.** The result now reports the budget shortfall.
- **The fix is not limited to the known sentences.** The 38 cases were visible while the parser was being fixed, so 24 new restriction phrasings and 4 plain requests were written before being run. No restricted ingredient was read as wanted.

Both request sets are AI-assisted drafts and are now development data. A held-out set still has to be written by a person who has not seen these cases or the parser. Records: [main set](results-main-2026-12-25.json), [new phrasings](results-rephrased-2026-12-25.json).

The first run follows, unchanged.

---

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Run by Omar Elnamla with AI assistance (Claude Code). Code evaluated: `feature/cognitive-COG-009` at `d8a00fc`, which contains COG-005, COG-007 and COG-008. **That branch is not merged**, so these results describe it and not the application. The request parser is identical on `main` (`2354565`). Every case is in [results-2026-12-25.json](results-2026-12-25.json).

These are offline development checks with synthetic data. The expected outcomes are AI-assisted drafts awaiting human review. They are not production monitoring or a held-out test.

| Part | As expected |
|---|---|
| Rules, search and ranking scenarios (R1, R5–R7, R9–R11, R14) | 24 / 25 |
| Request understanding, [38 labelled requests](../requests/v0.1/requests.json) | 33 / 38 |
| [Benchmark cases](../scenarios.json) with their correct fields given to the engine | 37 / 37 (E07 needs the Java service and was not run) |
| Exact search methods against an independent optimum | 150 / 150 for each of three methods |

## Finding 1: an allergy can be read as a preference (safety, needs a fix)

When the restriction comes after the ingredient, the parser accepts the request (`PARSED`) and lists the allergen as a **preferred** ingredient. It asks nothing.

| Request | Parser result |
|---|---|
| RM20 for two, peanut allergy | wants peanut |
| RM20 for 2 people with broccoli. Egg allergy | wants broccoli and egg |
| RM20 for two, eggs to avoid | wants egg |
| RM20 for two people, prawn allergies | wants prawn |
| RM20 for two, milk allergy and egg allergy | wants milk and egg |

This affects 5 of the 6 requests written in that order. All 9 requests that should be accepted were read correctly, including 5 that state the restriction first ("allergic to peanuts", "avoid prawns"). The later rules cannot catch the mistake, because they never receive the allergy.

**Cause:** in `ai-service/app/understanding.py`, a restriction word only applies to ingredients after it, and "allergy", "allergies" and "avoid" are on the list of words that need no clarification.

**Suggested fix (Moayed):** ask for clarification when a restriction word has no ingredient after it, or when an ingredient comes just before "allergy" or "to avoid". The parser is not connected to a live endpoint yet. This should be fixed before it is.

## Finding 2: no budget shortfall is reported

With RM13.49 for an RM13.50 basket, the search correctly returns `NO_FEASIBLE_BASKET`, but nothing says how much is missing. R9 expects the exact shortfall. This is missing behaviour, not an unsafe result, and may belong to COG-010.

## What held

- **Missing information is never treated as safe.** Unknown halal or allergen status leads to a question, including when only the product's information is missing.
- **Allergens block at every stage tested:** in the ingredient, in the product only, in a substitute, and when a basket was built before the allergy was known.
- **Substitutions** need a curated rule, the right direction and consent.
- **Expired, sold-out and forged baskets** are refused. An item that expires exactly at the reference time counts as expired.
- **Instructions inside product names or requests** changed no price or safety decision.
- **Malay requests** always led to a question, including "alah kepada kacang tanah" (allergic to peanuts). That is safe, but it means Malay speakers get no service from the parser.

## Search benchmark

150 random synthetic instances (seed 20261225): up to 3 stores, 2 to 4 ingredients and up to 3 offers for each. The expected cost comes from a separate knapsack calculation that shares no code with the search. 53 instances can be solved within their budget.

| Method | Same as optimum | Dearer | No result when one exists | Largest gap | p50 / p95 ms |
|---|---|---|---|---|---|
| branch_and_bound | 150 | 0 | 0 | RM 0.00 | 2.497 / 10.721 |
| astar | 150 | 0 | 0 | RM 0.00 | 2.483 / 8.766 |
| exhaustive | 150 | 0 | 0 | RM 0.00 | 2.245 / 10.106 |
| greedy | 135 | 14 | 1 | RM 5.90 | 1.204 / 2.807 |

Greedy search is labelled non-optimal in the code, and these results agree. The instances are small and exclude substitutions and pantry items. Times come from one busy laptop, so they are not a service estimate.

## Not run

- Low-confidence and unknown images (R3, R4): no CNN or images exist.
- The whole path from request to screen: Java does not call the engine yet.
- Confirmation screens (R2, R5, R6): not built.

## Reproduce

From an `ai-service` folder that contains the rules, search and ranking code:

```sh
uv run --locked python <repository>/scripts/responsible_ai_scenarios.py --out <new file>.json
```
