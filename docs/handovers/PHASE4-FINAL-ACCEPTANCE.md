# Phase 4 final acceptance follow-up

Owner Moayed Mohamed. Base main `62a5af3`, containing PR #110 and delivered commit `e343b00`. PR #110 and its merged main Foundation run passed all four jobs. The lead subsequently confirmed in this work session that teammates had approved the implementation. GitHub has no review entries for #110. That confirmation is recorded as the lead's report. It supplies no protocol signature or evidence of a jointly witnessed run.

## Problem register

| Reported problem | Classification | Evidence and remaining action |
|---|---|---|
| RM29.50 precedes RM13.50 for the same meal | Already fixed and verified | `test_affordability_breaks_fuzzy_tie_without_pantry` now uses those exact amounts with zero pantry coverage and adversarial identifier order. |
| Quotes stop being issued after 32 | Already fixed and verified | Oldest-owner replacement is merged. The additional regression issues 33 quotes for each of 65 accounts, checks ownership, global capacity replacement, expiry and renewed issuance. |
| New baskets cannot reach the cart | Already fixed and verified | Live Java/Python checkout integration exercises quote import, fresh cart revision, per-line price checks, checkout and collection replay. |
| Recipe details return 403 | Already fixed and verified | `CognitivePersistenceIntegrationTest` reads the skillet recipe through the authenticated customer route. Security regression tests cover declared public operations and wrong-role access. |
| Missing pantry, plans and feedback | Already fixed and verified | Live persistence tests create and use owner-scoped pantry, list/read/delete plans, propose repairs, require confirmation, issue plan quotes and change ranking through consented feedback. |
| Deleted pantry leaves a private capability copy | Already fixed and verified | `PantryStore.delete` deletes the matching owner-scoped capability in the same transaction and consumption receipts cascade. Live persistence regression checks the capability is gone. |
| Plans cannot be deleted | Already fixed and verified | Owner and expected version are required. Dependent drafts and allocations cascade. |
| Consent timestamp missing | Already fixed and verified | V14 `adaptation_consent.updated_at` records consent/reset changes. A regression checks timestamp presence and preservation during feedback retention. |
| Other missing updated_at fields | Already fixed and verified | Pantry API maps `last_confirmed_at` to `updatedAt`. Current plan contracts require identity and version, with no plan `updatedAt` field. Existing V12–V14 are unchanged. |
| Missing expired-data cleanup | Fixed in this assignment in part | The existing hourly job covers personal replay, plan and feedback records. Additional coverage verifies expired plan cascades and preference preservation. Expired reviewed listing-storage evidence is now removed too. Inactive pantry deletion awaits its customer notice. |
| Free-text preferences in saved plans | Already fixed and verified | Persisted restrictions allow fixed allergy/diet codes. Unsupported request fields fail strict parsing. No free-text preferences column exists. |
| Budget, servings, recipe and pantry what-if | Already fixed and verified | Live persistence test now explicitly exercises all four choices and checks that the selected plan and cart stay unchanged until confirmation. |
| Saved-plan substitutions | Genuine unresolved blocker pending V15 reservation merge | Requires durable recipe/ingredient/replacement consent bound to the exact curated rule. A proposed V15 reservation was pushed separately before SQL development, under #29/#30. |
| Inactive pantry notice | Waiting for Omar Qaid | Display the agreed 90-day retention text before enabling removal of pre-existing inactive lots. Confirm the notice/acknowledgment contract with Moayed. Existing inactive lots are excluded from reasoning. |
| Missing merchant allergen/storage metadata | Waiting for Garrah and Moayed | Supply reviewed product-level facts and distinct storage validity. Recipe names, sale expiry and ingredient aliases cannot establish allergen absence or safe storage. |
| Image timeout mismatch | Fixed in this assignment | The image route now has a four-second transport read deadline. Other Cognitive calls retain their configured deadline. The public recognition provider still returns the manual-entry gate before reading the upload. |
| scripts/tests absent from CI | Already fixed and verified | #110 adds `uv run --locked pytest -q ../scripts/tests` to the Cognitive Foundation job. Its successful GitHub run includes that step. |
| Android camera/gallery privacy | Waiting for Omar Qaid | `photo_source.dart` deletes the returned resized file. Independently verify and clean up the original Android picker cache copy as reported by Elnamla. |
| Joint #41 acceptance | Waiting for Moayed, Qaid and Garrah | The Android demonstration and automated full workflow are recorded. Team members still need to witness and personally sign the same final run. |
| ANN/DNN/CNN activation and final scores | Reserved for approved Phase 5 evaluation | Keep protected sets closed. Model-evidence checks validate existing records and checksums without scoring held-out examples. |

## Natural-language findings

The private extractor and the public admission boundary have different responsibilities. Extraction can identify fields while Java asks for missing or unverified facts. A clarification carries zero purchasable results.

| Request | Verified behavior |
|---|---|
| I have RM20 and want dinner for two. | Live recommendation with the synthetic purchasable skillet. |
| What can I cook using rice and eggs? | The extractor identifies both required ingredients when those canonical ingredients exist. It requests budget and servings. The current development catalog has neither canonical ingredient. Public Java returns `CONFIRM_BUDGET_SERVINGS_AND_INGREDIENTS`. |
| Recommend a meal without seafood. | Seafood is an unresolved group. Java returns `AUTHORITATIVE_EVIDENCE_REQUIRED`. Garrah's reviewed metadata is needed before treating any product as seafood-free. |
| Plan meals for three days under RM40. | The extractor identifies 3 days and RM40, with servings missing. Java returns `USE_MEAL_PLAN_WORKFLOW`. The authenticated structured planner owns persistence and hard restrictions. |
| Use ingredients already in my pantry. | Java returns `CONFIRM_PANTRY_QUANTITIES`. The client loads owned pantry quantities and lets the customer confirm them. |
| Find a meal for someone with an allergy to broccoli. | The extractor retains a reported broccoli allergy. Java withholds a purchase using `AUTHORITATIVE_EVIDENCE_REQUIRED`. Budget, servings and reviewed safety facts are still required. |

The follow-up adds harmless request vocabulary used in those sentences to the existing bounded extractor. Unknown exclusions and allergies still require clarification. No allergy constraints were relaxed.

## Review findings for Moayed

- Elnamla's security section matches the owner-filtered quote lookup and the authenticated cart boundary. Personal values are excluded from the production errors/logs tested by the privacy suite. Same-owner feedback is fenced by consent generation and learning revision.
- PR #105 locks the cart, checks its expected revision, re-reads listing/product/package facts and unit price, then verifies pickup before replacing the cart in one transaction. Checkout performs fresh validation and Merchant owns reservations. The integration regression now also checks Merchant order visibility and updated customer history after collection.
- `image_picker` 1.2.4 is pinned and the camera code requests reduced metadata. Deleting the returned path alone does not resolve the reported original Android gallery copy. Camera activation still requires Qaid's privacy verification.
- ADR 0005 correctly specifies ownership, default-off learning, reset/withdrawal erasure, personal-data logging rules and retention. Its statements that V14 and most providers do not exist are historical after #110. The preference conflict code is already translated to `PREFERENCES_VERSION_CHANGED`. Disabled accounts remain blocked while retention applies.
- LangGraph 1.3.6 is pinned. Typed dispatch invokes existing algorithms. Transitions are acyclic, the recursion limit is six, tracing is disabled, and Python receives no database credentials or user identity.
- V12–V14 are deployed immutable migrations. V15 is proposed for saved substitution consent. The reservation must merge before SQL, per the lead's selected coordination workflow.
- The final Phase 5 protocol remains incomplete. The matching dataset/export paths and hashes, CNN/OOD manifests and result paths remain unset. Both named reviewers' checksum-bound signatures and run authorizations are empty. Current matching exports use v0.2 while the final protocol calls for reviewed v0.3. Elnamla must finish that release and the frozen protocol inputs. Moayed and Elnamla must personally confirm the resulting exact checksums. The existing 5% OOD cap remains intact. The gate is a readiness check and performs no final scoring.

## Exact customer API examples

All customer calls use the ordinary Java bearer session. UUID placeholders below are taken from preceding responses. Quantities and MYR prices are decimal strings. Use a new UUID idempotency key for each distinct mutation, and reuse it only for an identical retry.

1. `GET /api/v1/pantry/ingredients` returns an array such as `[{"id":"30000000-0000-4000-8000-000000000001","name":"chicken breast"}]`.
2. `POST /api/v1/pantry/create-capabilities` with no body returns 201 `{"id":"<capability>"}`.
3. `POST /api/v1/pantry` with `Idempotency-Key` and `{"createCapabilityId":"<capability>","ingredientId":"30000000-0000-4000-8000-000000000001","quantity":"700","unit":"G","expiresAt":"2030-01-01T00:00:00Z","storageUntil":"2030-01-01T00:00:00Z","source":"MANUAL","confirmed":true}` returns 201 with the entry `id`, `version:1`, confirmed amount, expiry/storage timestamps and `updatedAt`. The capability is also the entry ID.
4. `GET /api/v1/pantry?page=0&size=20` returns `{"items":[...],"page":0,"size":20,"total":1}`. `GET /api/v1/pantry/<entry>` returns the owned entry.
5. `PATCH /api/v1/pantry/<entry>` accepts the complete entry input without `createCapabilityId`, plus `"expectedVersion":1`. It returns version 2. `POST /api/v1/pantry/<entry>/consumptions` with `Idempotency-Key` and `{"expectedVersion":2,"quantity":"100","confirmed":true}` returns `eventId`, `entryId`, `version:3`, `remainingQuantity` and `exhausted`. `DELETE /api/v1/pantry/<entry>?expectedVersion=3` returns 204.
6. `POST /api/v1/meal-plan-snapshots` with no body returns 201 with `snapshotId`, `expiresAt`, `storageNoticeVersion:"allergy-storage-v1"` and its notice text.
7. `POST /api/v1/meal-plans` accepts `{"snapshotId":"<snapshot>","days":2,"servings":2,"budget":"30.00","allergyStatement":"USER_STATED_NONE","allergies":[],"dietaryRestrictions":[],"acceptedStorageNoticeVersion":"allergy-storage-v1","pantry":[{"entryId":"<entry>","version":1}]}`. A feasible result has `outcome:"DRAFT"`, `plan:{planId,version:0}`, `drafts:[{draftId,budget,servings,basket,entries,leftovers}]` and `reasons:[]`. Missing storage evidence produces clarification with zero drafts.
8. `GET /api/v1/meal-plans?page=0&size=20` returns an array of owned plan results. `GET /api/v1/meal-plans/<plan>` returns that plan's selected draft.
9. `POST /api/v1/meal-plans/<plan>/revalidate` or `/repair` accepts `{"snapshotId":"<fresh-snapshot>","expectedVersion":0}`. A changed result contains `outcome:"CHANGED"`, `previousDraftId`, `evidence`, and `explanation:{before,after}`. It proposes a draft and preserves the selected version.
10. `POST /api/v1/meal-plans/<plan>/alternatives` accepts the same reference and exactly one `change`, such as `{"budget":"40.00"}`, `{"servings":1}`, `{"recipe":{"day":2,"recipeId":"<recipe>"}}`, or `{"includePantry":true}`.
11. `POST /api/v1/meal-plans/<plan>/confirm` with `Idempotency-Key` accepts `{"snapshotId":"<proposal-snapshot>","expectedVersion":0,"draftId":"<proposal>","userConfirmed":true}`. It returns version 1 and an optional `cartQuote` with `id,planId,planVersion,snapshotId,expiresAt,storeId,items,total`. A pantry-only plan has no purchase quote.
12. `PUT /api/v1/cart` accepts `{"recommendationQuoteId":"<quote>","expectedCartRevision":"<revision from GET /cart>","confirmed":true}`. Marketplace returns the saved cart with current revision and total. Refresh a changed or expired quote before confirmation.
13. `DELETE /api/v1/meal-plans/<plan>?expectedVersion=1` returns 204 and cascades personal drafts.
14. `GET /api/v1/cognitive-preferences` initially returns `{"enabled":false,"version":0,"hasLearnedState":false}`. `PATCH` with `{"expectedVersion":0,"enabled":true}` returns enabled at version 1.
15. `POST /api/v1/recommendations` accepts `{"contractVersion":2,"text":"RM20 for two"}`. Each actionable result includes `recommendationId`, `recommendationVersion:0`, and its quote. `POST /api/v1/recommendations/<recommendationId>/feedback` with `Idempotency-Key` and `{"event":"ACCEPT","recommendationVersion":0}` returns 204. `REJECT` is also supported. `CORRECT` additionally requires `correction:{"ingredientId":"<known unselected ingredient>"}`.
16. `DELETE /api/v1/cognitive-preferences?expectedVersion=1` resets learned state and returns version 2 with consent preserved. `PATCH` with `{"expectedVersion":2,"enabled":false}` returns version 3 and erases learning/feedback.
17. `GET /api/v1/recipes/60000000-0000-4000-8000-000000000001` returns the skillet name, `baseServings:2`, preparation time, and ingredient quantities/units. `GET /api/v1/ingredients/<ingredient>/substitutions` returns `items` containing curated replacements, ratio, unit, condition and rationale.

The examples above describe the accepted public shapes. Full response fixtures and constraints remain in `docs/contracts`. Customer pantry, saved-plan restoration and quote parsing changes belong to Qaid's client. Qaid should display the 90-day pantry notice and the 30-day feedback retention notice using the existing screen design.

An exact manual-entry response example, using synthetic identifiers and timestamps, is below. Its timestamp varies with creation time in the live service.

```json
{
  "id": "80000000-0000-4000-8000-000000000001",
  "ingredientId": "30000000-0000-4000-8000-000000000001",
  "quantity": "700",
  "unit": "G",
  "expiresAt": "2030-01-01T00:00:00Z",
  "updatedAt": "2026-12-27T04:00:00Z",
  "version": 1,
  "source": "MANUAL",
  "confirmed": true,
  "storageUntil": "2030-01-01T00:00:00Z"
}
```

The corresponding exact positive saved-plan response fixture with daily source allocations and leftovers is in [planning-adaptation.json](../contracts/fixtures/planning-adaptation.json). [pantry.json](../contracts/fixtures/pantry.json) supplies complete correction and consumption responses. [The version 2 recommendation fixtures](../contracts/fixtures/phase4-recommendations.json) supply the complete typed explanation/evidence envelope. Server-issued IDs and expiring capabilities must come from the live preceding calls.

## Checks and issue coverage

The focused baseline passed 26 Java cases. The expanded focused run passed 41 with zero skips, including the live private service and PostgreSQL. Python passed 312 cases. Script tests passed 86 with eight optional image/training checks skipped in the service environment. The frozen model-evidence verifier passed 24 checks. The final protocol gate reported both studies CLOSED with their missing declarations and signatures.

`backend/mvnw.cmd -B -ntp clean verify` passed 322 tests with zero failures, errors or skips, with PostgreSQL at port 18461 and the authenticated private FastAPI service at port 18472. The focused run used `-Dtest=CognitivePersistenceIntegrationTest,CognitiveBasketCheckoutIntegrationTest,PantryStorePostgresTest,MealPlanStorePostgresTest,PreferenceStorePostgresTest,RecommendationQuotesTest,CognitiveHealthClientTest,PublicRecommendationsTest test`. Python and script commands were `ai-service/.venv/Scripts/python.exe -m pytest -q` from `ai-service` and the same command with `../scripts/tests`. `git diff --check` passed. Flutter implementation is unchanged in this follow-up. Existing Android and Flutter evidence is retained from #110.

The accepted #110 Foundation run is [52000203129](https://github.com/Moayed8728/Platera/actions/runs/52000203129). Merged main `62a5af3` passed [52000715050](https://github.com/Moayed8728/Platera/actions/runs/52000715050). These runs establish the prerequisite baseline. This follow-up still needs its own independent review and final-head Foundation acceptance.

GitHub issues #24, #25, #29, #30, #31, #32, #33, #37, #41 and #42 are OPEN and partially covered. #40 is CLOSED in GitHub, while the separate final evaluation protocol still has incomplete inputs and signatures. Issue state does not satisfy those gates. No issue was closed by this follow-up.

## Joint integration record

Use the already demonstrated real private recommendation and synthetic catalog. Qaid witnesses request, recipe details, basket prices, explicit import, pickup selection, checkout and customer history. Garrah witnesses Merchant order visibility, ready/collected transitions, repeated collection, one stock decrement and the retained booking. Moayed records the exact build commit, order and slot IDs, timestamps and screenshots. Each person records their own acceptance or finding. Existing automated evidence covers those steps, and the Android screenshots from #110 remain available. No joint attendance or personal signatures are claimed here.

Permitted AI assistance contributed to this review and the targeted regressions. The human project lead owns PRs, review acceptance, merging and issue closure.
