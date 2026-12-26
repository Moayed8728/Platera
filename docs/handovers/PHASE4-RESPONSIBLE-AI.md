# Phase 4: responsible AI, security and evaluation preparation

For Moayed Mohamed (lead), Omar Qaid and Garrah Thabit. 27 December 2026. Part 1 was merged in PR #101. Part 2 measured the private service and part 3 covered the Java features of PRs #102 to #106; both were merged in PR #107. Part 4 is on `feature/admin-phase4-public-routes`, from `main` `943edcc`: public routes, and a review of the camera and consent text. Prepared for Omar Elnamla with AI assistance (Claude Code); no independent human review yet. Refs #31, #33, #41, #42.

**This page describes `main` before PR #110.** The problems were tested again afterwards: see the [acceptance record](PHASE4-ACCEPTANCE.md) for the current state. Problems 1 and 3 to 7 are resolved, 2 partly, and 8 to 10 are open.

**State of the project:** customers can now ask for a meal in Java and move the confirmed result to their cart. Photo recognition answers "enter it manually". Pantry, plans and preferences have tested storage classes, but no tables or endpoints. Cases that still need those are listed as not run.

## Open problems

The first affects customers now.

1. **The ranking often ignores the price (Moayed).** Without pantry food, the same meal for RM29.50 can come before RM13.50. The live route never sends pantry food, so this is its normal case. A one-line fix worked in a trial: break ties with `weighted_score`. [Details](../evaluation/responsible-ai/RESULTS.md).
2. **Quotes can run out, and requests have no limit (Moayed).** A customer can hold 32 quotes, each for up to 10 minutes, and one request can use 3. After about 11 requests, new results cannot be moved to the cart. All customers share 2,048 places, so about 64 accounts could block everyone. Suggested: replace the customer's oldest quote, and limit requests per customer.
3. **Deleted pantry food leaves a copy (Moayed, before V12).** `pantry_create_capability.command` keeps the ingredient, amount, unit and expiry after the entry is deleted. Confirmed with a test. Suggested: store a hash, or delete that row with the entry.
4. **A plan cannot be deleted (Moayed, before the plan endpoint).** The contract has `DELETE /meal-plans/{planId}`; `MealPlanStore` has no such method. Plans contain allergy codes.
5. **Consent has no date (Moayed, before V14).** The test schema has no `updated_at`. ADR 0005 relies on it, because consent is not written to the audit log.
6. **Feedback cannot be sent (Moayed).** It needs a recommendation ID and version. The quote has a plan ID, but it is not accepted as a feedback reference.
7. **Free text can be stored with a plan (Moayed).** `preferences` in the alternatives request accepts any 80 characters. The app does not use it. Use fixed codes.
8. **Photo time limit (Moayed).** Java waits 2 seconds for Python, while the photo contract allows 4. Fix this before recognition is switched on.
9. **On Android, a gallery photo stays on the phone (Omar Qaid).** The app says PLATERA doesn't keep the photo. The photo plugin copies the chosen photo to the app's private cache and makes a smaller second file. The app deletes only the second one. For camera photos the plugin deletes the first file itself. Suggested: also delete the first copy, or empty the plugin's cache folders after reading.
10. **On Android, a photo is sent with its details (Omar Qaid).** The smaller file keeps the phone model, the time and any location stored in the photo. Java does not read photos today, but they still leave the phone. Suggested: remove these details before sending and keep only the orientation. A comment in `photo_source.dart` says no location is requested, which is not enough.

Problems 9 and 10 come from reading `photo_source.dart` and the locked plugin `image_picker_android` 0.8.13+26 (`ImagePickerDelegate`, `ImageResizer`, `ExifDataCopier`). They were not tried on a phone, and iOS was not checked. Newer Android versions may remove the location themselves; the app should not rely on it.

The unsafe allergy wording reported in part 1 is **fixed** (`e488f7e`), and all allergy scenarios pass.

## Delivered

| Part | Where |
|---|---|
| Customer-only rule for all 21 cognitive operations; browser rules for `DELETE` and `Idempotency-Key` | `SecurityConfiguration` |
| Test that compares every contract operation with the running security rules | `ContractAccessIntegrationTest` |
| Test that customers cannot reach each other's cart, intent or order | `CustomerIsolationIntegrationTest` |
| Consent, withdrawal and reset rules, now used by Moayed's `PreferenceStore` | `PersonalizationConsent` |
| Access, consent, photo, log and retention rules for providers | [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md) |
| Evaluation harness, smoke test and protected data check | [HARNESS.md](../evaluation/HARNESS.md) |
| Part 2: planning, repair, what-if and learning compared with separate calculations | [HARNESS.md](../evaluation/HARNESS.md#smoke-test-26-december-2026) |
| Part 2: access and log privacy of the running Python service | `scripts/tests/test_recommendation_privacy.py` |
| Part 3: ended sessions, private text in the Java log, photos and the quote limit | `RecommendationAccessIntegrationTest` |
| Part 3: pantry, plan and preference storage of another customer | `CognitiveStorageIsolationIntegrationTest` |
| Part 4: public recipe and availability routes, with a test of every public operation in the contracts | `SecurityConfiguration`, `ContractAccessIntegrationTest` |
| Part 2: progress of Omar Elnamla in every phase, read by Claude Code | [Progress page](../../.claude/rules/elnamla-progress.md); `.gitignore` now shares this one file |

No migration, dependency, contract file, mobile screen or cognitive algorithm was changed. Part 3 adds tests and documents only. Part 4 opens two routes that the contract declares public: `GET /recipes/{id}`, which Omar Qaid reported as `403`, and `GET /listings/{id}/availability`. Both answer `404` until a provider exists. Moayed can add the recipe provider without a security change, and the app already handles `404`.

## Security review: recommendations, quotes and cart

Moayed and Omar Qaid asked for this review. The code reading and tests were done with AI assistance. **Omar Elnamla still has to confirm it.**

| Question | Answer |
|---|---|
| Whose request is it? | Always the signed-in account. A body that names a customer is refused |
| Can a quote be used by someone else? | No. Another customer's quote gets the same `404` as an unknown one |
| After a password change, or when the account is disabled? | `401`, and the cart stays unchanged. After a password change, the owner can sign in again and use the quote |
| Can the app send its own price or product? | No. Extra fields are refused, and Java checks product, price, stock, expiry and pickup again |
| Can a quote be used twice? | Only with the current cart revision, and every fact is checked again. Nothing is reserved |
| Is private text kept? | No. Text, allergies and tokens appear in neither the Java log nor the answer |
| Is a photo read? | No. Java answers without opening it |
| What remains? | Problem 2. Quotes are kept in memory, so they are lost on a restart and work with one Java instance only |

No problem was found that lets one customer reach another customer's data.

## Review of the camera and consent text

Omar Qaid asked for this. Prepared with AI assistance; **Omar Elnamla still has to confirm it.**

| Text in the app | Result |
|---|---|
| "Your photo is sent only when you tap Identify" | Correct |
| "PLATERA doesn't keep it" | Correct for the server. **Not yet correct on Android** for gallery photos: problem 9 |
| "Your photo wasn't used or saved", while recognition is off | Correct for the server. The photo was sent, but Java does not read it |
| "A photo can't show how much you have or whether it's safe to eat" | Correct, and important to keep |
| Personalization is off at first, with a separate reset that asks first | Correct, as in ADR 0005 |
| "This deletes what PLATERA learned and your feedback. Your orders, pantry and plans stay." | Correct; `PreferenceStore` does this |
| "While it's off, feedback isn't stored" | Correct; tested |
| "It never overrides your budget, allergies or diet" | Correct; these rules run before the ranking |

**Suggested addition (Omar Qaid):** say how long data is kept, for example "Feedback is deleted after 30 days. What was learned stays until you turn this off or reset it." Add it only when the V14 cleanup job exists.

## Integration scenarios

"Passed" means that a named test ran on this branch. The Java and Python tests were repeated on 27 December; the offline evaluation on 27 December gave the same results as on 26 December.

| Scenario | Result | Evidence or reason |
|---|---|---|
| **Authentication:** signed out, expired, revoked, disabled, wrong role | Passed for every cognitive route | `ContractAccessIntegrationTest`. Recommendations and photos have a provider; for the others this proves the entrance only |
| **Ownership:** pantry, plan and preferences of another customer | Passed for storage; HTTP **not run** | `CognitiveStorageIsolationIntegrationTest`. No endpoints yet |
| Ownership: recommendation quote of another customer | Passed | `BasketImportIntegrationTest` (Omar Qaid) |
| Ownership: cart, checkout intent and order of another customer | Passed | `CustomerIsolationIntegrationTest` |
| **Photos:** invalid, too large, unknown, kept or not | **Not run** | Recognition is withheld, so no photo is processed |
| Photos: recognition switched off | Passed | `RecommendationAccessIntegrationTest`: Java never reads the photo. `protected_data_check.py`: every model is withheld |
| **Personalization:** neutral start, consent, withdrawal, reset | Passed for rules and storage; HTTP **not run** | `PersonalizationConsentTest`, `CognitiveStorageIsolationIntegrationTest`. Tested with a temporary schema until V14 exists |
| Personalization: duplicate feedback, other customers | Passed for storage; HTTP **not run** | `PreferenceStorePostgresTest` (Moayed), `CognitiveStorageIsolationIntegrationTest` |
| **Recommendations:** contradicting request | Passed offline | `responsible_ai_scenarios.py` R8 |
| Recommendations: allergy | Passed, 7 of 7 | R7. Part 1 found 2 failures; Moayed fixed them |
| Recommendations: cheaper or preferred meal first | **Failed** | Problem 1 above |
| **Private service:** no token, wrong token, identity in the request | Passed | `test_recommendation_privacy.py`, on a running service |
| Private service: request text, allergy, photo or token in the log | Passed: none found | Same test, with debug logging on |
| Plans: repair and what-if keep budget, stock and allergy rules | Passed offline | `evaluation_smoke.py`: 0 broken rules in 74 cases |
| Recommendations: budget, sold out, expired, unknown diet | Passed offline | R5, R9, R10, R11 |
| Recommendations: a basket needs confirmation | Passed | `BasketImportIntegrationTest` |
| Recommendations: request text or token in the Java log | Passed: none found | `RecommendationAccessIntegrationTest`, at the normal log level |
| **Shopping:** cart by a merchant, administrator or signed-out caller | Passed | `customerCommerceRoutesRefuseOtherRolesBeforeAnyController`, `customerRoutesRequireAuthenticationAndRejectNonCustomerAccounts` |
| Shopping: changed stock, changed price, repeated checkout | Passed | `MerchantCheckoutIntegrationTest` |
| Shopping: a placed order keeps its price and items | Passed for price and cart changes | `CustomerIsolationIntegrationTest`. No saved plan exists yet |
| **Merchants:** unapproved, or another merchant's store | Passed | `MerchantOperationsIntegrationTest`, `MerchantCheckoutIntegrationTest` |

## Checks

| Check | Result |
|---|---|
| Java on the merged code, with PostgreSQL 17.10 and a running FastAPI | 312 passed, 0 skipped (27 December) |
| `pytest` in `ai-service` | 309 passed (27 December) |
| `pytest scripts/tests` | 86 passed, 8 skipped without the image libraries (27 December). With them, on 26 December: 95 passed, 2 skipped |
| `responsible_ai_scenarios.py` | Rules 27 / 27, requests 38 / 38, benchmark 37 / 37 |
| `evaluation_smoke.py` | **2 cases fail** (problem 1), also on 27 December. Matching misses some names, as before. The rest is as expected |
| `protected_data_check.py` | 42 / 42; both final tests closed |
| `git diff --check` | Clean |

Not run: Flutter (no mobile file changed), Docker Compose (Docker was not running) and GitHub CI, which starts with a pull request. CI does not run `scripts/tests`; Moayed owns that workflow. No protected test was scored.

## Next steps

| Who | Action |
|---|---|
| Moayed | Problems 1 and 2 first, 3 to 5 with V12 to V14, then 6 to 8. Review ADR 0005 and the harness format |
| Omar Qaid | Problems 9 and 10, before recognition is switched on. Review sections 1 and 2 of ADR 0005 |
| Garrah | Decide with Moayed how merchants can declare allergens with the 14 contract codes. Today every product is `UNKNOWN`, and Java asks a question instead of recommending when a request mentions an allergy |
| Omar Elnamla | Confirm the two reviews above. Test each new endpoint for ownership and logs as it arrives |

**Rollback:** revert the branch. Nothing is stored and no API was added.

## Issue coverage

All partial; none is ready to close.

| Issue | Covered here | Remaining |
|---|---|---|
| #31 Adaptive preferences | Consent and reset rules; learning measured; storage isolation | V14, endpoints, feedback reference |
| #33 Java cognitive workflows | Role rules; access, log and photo tests of the live routes | Pantry, plan and preference endpoints |
| #41 Checkout and basket integration | Customer isolation, unchanged orders, quotes after a session ends | Independent human review |
| #42 Evaluation | Harness and data checks | Every measured comparison (Phase 5) |
