# Phase 4: Live AI for customers

**Dates:** 26–27 December 2026 (planned: 1–7 January 2027) · **State:** merged; lead reports it accepted, Git has no final sign-off · Previous: [Phase 3](phase-3-commerce-and-ai-components.md) · [Index](MASTER-INDEX.md) · Next: [Phase 5](phase-5-scientific-evaluation.md)

## 1. Objectives

Connect the AI parts to real customers: ask for a meal, plan several days, repair a plan, and move the result safely into the cart.

## 2. Implemented features

- Assistant with live recommendations, recipe details and explanations.
- Pantry with add, edit, use, delete, storage dates and a 90-day removal of unused food.
- Two- and three-day plans with one shared basket; saved plans.
- Plan repair and what-if, always shown before and after, and saved only when accepted.
- Saved ingredient swaps, only after the customer agrees to the exact condition.
- Feedback and personalization: off by default, with reset and withdrawal.
- Recommendation to cart: Java checks product, price, stock and pickup again.
- Stores can confirm the date printed on a product label.
- Camera screen with manual entry. Recognition stays off.

## 3. Technologies and concepts introduced

LangGraph 1.3.6, `image_picker`, migrations V12–V15. Concepts: [workflow graph](CONCEPTS.md#workflow-graph), [quote](CONCEPTS.md#quote), [multi-day planning](CONCEPTS.md#multi-day-planning), [plan repair](CONCEPTS.md#plan-repair), [what-if](CONCEPTS.md#what-if-counterfactual), [preference learning](CONCEPTS.md#preference-learning), [rate limit](CONCEPTS.md#rate-limit).

## 4. Algorithms and architectural decisions

| Topic | Decision |
|---|---|
| Orchestration | A small LangGraph routes each request to one of: recommend, clarify, plan, repair, what-if, feedback. No loop, no memory, no external language model |
| Planning | Tries meal combinations and searches **one** basket for all days, so packages are shared |
| Repair | Prefers fewest changed meals, then fewest changed packages, then lowest price |
| What-if | Exactly one change at a time; allergy and diet rules stay |
| Learning | Accept +1, reject −1 per ingredient, limited to −5…+5. It changes only the ranking |
| Quotes | Kept in memory for up to 10 minutes, for one owner, checked again in Java |
| Missing evidence | An unknown allergen or storage date means refusal or a question |
| Privacy | [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md): consent, photos, logs, retention |

## 5. Relevant source files

- Python: [workflow.py](../../ai-service/app/workflow.py), [recommendation.py](../../ai-service/app/recommendation.py), [planning.py](../../ai-service/app/planning.py), [adaptation.py](../../ai-service/app/adaptation.py), [plan_api.py](../../ai-service/app/plan_api.py)
- Java: [cognitive package](../../backend/src/main/java/com/platera/cognitive), mainly [PublicRecommendations.java](../../backend/src/main/java/com/platera/cognitive/PublicRecommendations.java), [RecommendationQuotes.java](../../backend/src/main/java/com/platera/cognitive/RecommendationQuotes.java), [MealPlanWorkflow.java](../../backend/src/main/java/com/platera/cognitive/MealPlanWorkflow.java), [PantryStore.java](../../backend/src/main/java/com/platera/cognitive/PantryStore.java), [RequestLimits.java](../../backend/src/main/java/com/platera/cognitive/RequestLimits.java)
- Storage: [V12](../../backend/src/main/resources/db/migration/V12__cognitive_pantry.sql), [V13](../../backend/src/main/resources/db/migration/V13__cognitive_meal_plans.sql), [V14](../../backend/src/main/resources/db/migration/V14__cognitive_preferences.sql), [V15](../../backend/src/main/resources/db/migration/V15__cognitive_substitution_consent.sql)
- App: [customer AI screens](../../mobile/lib/features/cognitive)

## 6. Dataset and model development

No training. The Phase 3 models stayed frozen and off. The live assistant uses fixed patterns, reviewed names, rules, search and ranking, **not** the neural networks.

## 7. Training and evaluation results

Development checks only:

- Safety scenarios: 27 of 27 rule cases and 38 of 38 requests as expected.
- Learning on invented customers: average reward 0.95 with learning, 0.38 without.
- 0 broken budget, stock or allergy rules in 74 planning, repair and what-if cases.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| The same meal for RM29.50 could come before RM13.50, because many fuzzy scores were equal | Equal scores are ordered by the weighted score ([`e343b00`](https://github.com/Moayed8728/Platera/commit/e343b00)) |
| "peanuts" and "peanut" did not match, so an unsafe basket was offered in tests | Only 14 fixed allergen codes; other words lead to a question ([`e488f7e`](https://github.com/Moayed8728/Platera/commit/e488f7e)) |
| After about 11 requests, new matches could not reach the cart | The customer's oldest quote is replaced |
| Other accounts could push out a customer's quote, and some routes had no limit | Fair replacement and one limit for all private routes ([`e6584b2`](https://github.com/Moayed8728/Platera/commit/e6584b2)) |
| The browser could not add pantry food (403) | Browser rule corrected ([`90fe88b`](https://github.com/Moayed8728/Platera/commit/90fe88b)) |
| Plans could never buy food, because nothing recorded storage dates | Stores enter and confirm the label date ([`90fe88b`](https://github.com/Moayed8728/Platera/commit/90fe88b)) |
| Android kept photo copies, and photos held location and phone model | Copies deleted and details removed before sending ([`f3930ee`](https://github.com/Moayed8728/Platera/commit/f3930ee)) |
| Unused pantry food was never deleted | Hourly clean-up after 90 days ([`feb991d`](https://github.com/Moayed8728/Platera/commit/feb991d)) |

## 9. Failed approaches

- **Fuzzy ranking without a tie-break.** Without pantry food, one low input fixed the score, so the ID decided the order.
- **Comparing allergy words letter by letter.** Different spellings counted as "no allergy".
- **A test that passed by luck.** The "cheaper first" case passed only because its name came first in the alphabet. It was corrected.

## 10. Commits, pull requests and issues

PRs [#100](https://github.com/Moayed8728/Platera/pull/100)–[#117](https://github.com/Moayed8728/Platera/pull/117). Issues [#29](https://github.com/Moayed8728/Platera/issues/29)–[#33](https://github.com/Moayed8728/Platera/issues/33), [#37](https://github.com/Moayed8728/Platera/issues/37), [#41](https://github.com/Moayed8728/Platera/issues/41). [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-4).

## 11. Team contributions

| Person | Work | Commits |
|---|---|---|
| Omar Elnamla | Access rules, isolation and privacy tests, security reviews | 15 |
| Moayed Mohamed | Recommendations, planning, repair, learning, storage, workflow, Android run | 14 |
| Omar Qaid | Customer AI screens, cart confirmation, photo privacy, closure fixes, request limits, saved swaps (V15) | 9 |
| Garrah Thabit | Catalog and pickup checks, collection evidence | 3 |

Omar Qaid worked in other modules during closure under a temporary authorization from the project lead, as Omar Qaid reported it.

## 12. Testing and acceptance evidence

- On `main` [`8541e49`](https://github.com/Moayed8728/Platera/commit/8541e49): Java 342, Python 318 and Flutter 170 tests passed, plus 86 script tests.
- 22 of 22 Android steps passed in an **automated** emulator run ([screenshots](../evidence/phase4-final-android)).
- One order was followed from recommendation to collection, and another was cancelled; stock was right each time ([closure](../handovers/PHASE4-CLOSURE.md)).
- Reviews on GitHub: [#110](https://github.com/Moayed8728/Platera/pull/110), [#112](https://github.com/Moayed8728/Platera/pull/112), [#113](https://github.com/Moayed8728/Platera/pull/113), [#116](https://github.com/Moayed8728/Platera/pull/116) and [#117](https://github.com/Moayed8728/Platera/pull/117), all made after the merge. The other 13 pull requests have none.

**Contradiction in the records.** [PHASE4-CLOSURE.md](../handovers/PHASE4-CLOSURE.md) still says "PHASE 4 BLOCKED". Its fix was merged later in PR [#117](https://github.com/Moayed8728/Platera/pull/117), the issues were closed on 27 December, and the lead's Phase 5 instructions, as Omar Qaid passed them on, call the phase accepted. There is no `phase-4-complete` tag.

## 13. Outstanding limitations at the end of the phase

- No product has checked allergen information, so any allergy or diet leads to a refusal.
- The assistant understands only a few ways of asking.
- Quotes and limits live in memory: one server only, and lost on restart.
- A joint run signed by Moayed, Qaid and Garrah (#41) is not recorded.
- No physical phone and no iOS test.
