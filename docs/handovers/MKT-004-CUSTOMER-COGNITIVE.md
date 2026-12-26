# MKT-004 customer cognitive experience

Date: 27 December 2026
Owner: Omar Qaid
Branch: `feature/marketplace-MKT-004-verification`, synchronized with main `a89a8e4` (PR #113)
Earlier parts: PR #105 (screens and cart confirmation) and PR #108 (Chrome checks). No review is recorded on #105.
Refs #37 (MKT-004) and #41 (INT-001). Related: #29, #30, #31, #33, #25.

All customer AI screens now use the Java APIs from the [live Cognitive handover](PHASE4-LIVE-COGNITIVE.md). The app keeps no pantry, plan or preference of its own and does no planning or matching.

This answers the customer app findings in the [acceptance record](PHASE4-ACCEPTANCE.md): problem 1 (the app could not add pantry food, which also broke the camera's manual alternative), the screen text in problem 5, and problem 7 (photos on Android) in code and tests only. It also adds the pantry notice that the [final follow-up](PHASE4-FINAL-ACCEPTANCE.md) waits for.

## What works with live Java

| Area | Behaviour |
|---|---|
| Pantry | Add, search, edit, use, remove. Ingredients come from `GET /pantry/ingredients`. A form asks for one create capability and keeps it, so a repeated save after a lost answer can't add an item twice |
| Storage date | Sent only after the customer ticks that the item was stored as the label says. It is never taken from the use-by date alone |
| Inactive pantry notice | The pantry explains the 90-day rule. An item warns 14 days before, and "Still have it" confirms it again |
| Assistant | Budget, people, and ingredients to use or leave out, picked by their exact names. Only pantry lots with a confirmed date and storage are sent, added up per ingredient and unit |
| Unsupported requests | Several days lead to the planner. Seafood, allergies and unclear ingredients get an explanation, never a match |
| Allergen note | A match, a plan and a basket ready for the cart say that allergens weren't checked |
| Results | Recipe name, time, ingredients, what comes from the pantry, reviewed swaps |
| What-if, one meal | Budget, people or pantry. Offered only when the request held no other requirement |
| Plans | Two or three days, one shared basket, saved list, reopen, delete. An unconfirmed plan is listed as a draft |
| Check and repair | Opening a plan checks it. A change is shown before and after, and applied only when accepted |
| What-if, plan | One change at a time: budget, people, pantry, or another meal |
| Plan to cart | "Confirm and review basket" rechecks the plan, confirms it and uses its quote in the same revision-checked cart confirmation as a recommendation |
| Feedback and consent | Accept, reject, correct, once each. Turning personalization on, off and reset. A match from before the choice can't be rated, so the app offers a fresh one |
| Camera | Recognition stays off. Java answers `RECOGNITION_UNAVAILABLE` and the app leads to manual entry |

## Photo privacy fixes

These answer problems 9 and 10 of the [responsible AI review](PHASE4-RESPONSIBLE-AI.md).

- Every copy the Android photo plugin makes in the app cache is deleted after reading, including ones left by an interrupted earlier try.
- Place, time, phone model, captions, thumbnails and anything after the picture are removed from JPEG and PNG before sending. Only the direction to turn a JPEG is kept. A damaged file is refused.

Both are covered by tests on files. **They still need a run on a real Android device or emulator** before the camera path is approved.

## The problems reported earlier

| Problem | Result with live services | Owner of what remains |
|---|---|---|
| A dearer meal listed first | Fixed: RM2.00 came before RM12.50 | — |
| Quotes running out | Fixed: 30 requests in a minute all had a quote and the newest reached the cart. The 31st gets 429, and the app says to wait | — |
| Recipe details | Shown | — |
| "RM20 for two using broccoli" | Works | — |
| "What can I cook using rice and eggs?" | Clarification: needs a budget and people. Rice and eggs aren't in the ingredient list | Moayed: broader requests |
| "Recommend affordable meals without seafood." | Clarification: no checked evidence | Moayed and Garrah: allergen evidence |
| "Plan meals for three days." | Leads to the planner | — |
| "Use ingredients already in my pantry." | Java answers `CONFIRM_PANTRY_QUANTITIES`. The app asks for a budget and people and points to "Use my pantry" | — |

## Gaps to decide

1. **Browser access (Omar Elnamla).** `SecurityConfiguration` puts `POST /api/v1/pantry/create-capabilities` under the `/api/v1/pantry/*` rule, which allows only GET, PATCH and DELETE. A browser preflight from `localhost:7357` gets 403, so adding a pantry item fails in the web preview. Expected: allow POST on that path. Android and iOS are not affected. Not changed here because security changes need the owner's review.
2. **Storage evidence (Garrah and Moayed).** `cognitive_listing_storage_evidence` has no provider. Without a row for each product, any plan that needs a purchase returns `NEEDS_CLARIFICATION` with `UNVERIFIED_FACT`. The [Merchant evidence](PHASE4-MERCHANT-ACCEPTANCE.md) confirms there is no approved way to enter it yet. The checks below inserted synthetic rows.
3. **Applying a substitution (Moayed).** `GET /ingredients/{id}/substitutions` works and the app shows the swap with its condition. Nothing accepts a confirmed one, and the proposed V15 migration only reserves the storage: recommendations always refuse `confirmedInputs.substitutions` and plan alternatives have no such change. Needed: for example `change: {substitution: {day, ingredientId, replacementId, condition, confirmed: true}}` on `POST /meal-plans/{id}/alternatives`, returning the usual `CHANGED` proposal.
4. **Choosing another meal (Moayed).** `alternatives` accepts a recipe ID, but no endpoint lists recipes. The app offers only recipes already seen in a match or in the plan. Needed: for example `GET /api/v1/recipes?page&size` returning `{items: [{id, name}]}`.
5. **Price change reason (Moayed).** A repair after a price change reports `BUDGET` even when the plan still fits. The app then says "A price changed". A separate `PRICE` reason would be clearer. `evidence.subjectId` is the old draft, so the app can't name the product.
6. **Allergies and diets.** No plan or match can be made with one until reviewed evidence exists. The app says so and gives no result.
7. **Pantry deletion after 90 days (Moayed).** The customer notice now exists, which the timed deletion was waiting for. Omar Elnamla should confirm its text.

## Verification

Live runs used an isolated Compose stack with synthetic data, storage evidence and pickup times. Because of gap 1, the browser reached the app and Java through one local address, so no cross-origin rule applied. No security setting was changed.

| Check | Result |
|---|---|
| `flutter test` | 167 passed |
| `flutter analyze`, `dart format` | Clean |
| Java suite in two halves, PostgreSQL 17.10 and live private FastAPI | 333 passed, 0 skipped |
| `pytest` in `ai-service`; `pytest scripts/tests` | 312 passed; 86 passed, 8 skipped (optional image libraries) |
| Live API script: ranking, limits, quotes, pantry replay and isolation, plans, four what-ifs, repair, feedback, consent, reset | 27 of 27 passed |
| Chrome 159: pantry, new sign-in, assistant, details, consent, feedback | Worked |
| Chrome: planner, save, what-if, plan basket to cart | Worked |
| Chrome: allergy refusal, saved list, price change, reject and accept repair, delete | Worked |
| Chrome: Java restarted, then signed in again | Pantry item and plan still there |
| Chrome: recommendation, confirmed basket, pickup, order, then ready and collected through the Merchant API | Customer saw "Collected" |
| Chrome: a second order cancelled | Customer saw "Cancelled" |

This branch changes no Java, Python, contract, migration or dependency. The suites were run because main changed. The ranking check used a second listing and a second recipe, both synthetic and local.

Products show a placeholder instead of a photo because the development catalog has no product category.

Every screen is also tested at 320 px with 2x text, 360 px, and 800 px with 1.3x text.

Evidence from the running app at phone width:

- [Pantry, request, match, consent and feedback](../evidence/mkt004-chrome-live-pantry-feedback.jpg)
- [Planner, plan, what-if, repair, saved list and allergy refusal](../evidence/mkt004-chrome-live-plans.jpg)
- [Plan basket, cart, pickup, collected and cancelled orders](../evidence/mkt004-chrome-live-orders.jpg)

**Not checked:** the Android emulator. Camera and permission prompts are tested only with a fake photo source.

**Existing issue, not changed:** in the web build, editing the address by hand after opening the cart changes the URL but not the screen.

## Coverage and review

- **#37 MKT-004: partial.** Remaining: Android evidence, the substitution workflow (gap 3), and review.
- **#41 INT-001: partial.** The journey works. The joint run witnessed by Moayed, Omar Qaid and Garrah remains.

Reviews needed: Garrah for the stock and pickup checks in `confirmQuote` (#105), Omar Elnamla for quote ownership, the camera and consent text, the pantry notice and gap 1, Moayed for the #105 cart contract and `image_picker` 1.2.4.

The project lead owns the PR, reviews, merge and issue status. AI assistance was used for code, tests and documentation; Omar Qaid remains responsible for review and the assessed disclosure.
