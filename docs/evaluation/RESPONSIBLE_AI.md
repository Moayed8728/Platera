# Responsible AI and privacy scenarios

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40), with privacy requirements from ADM-003 ([#39](https://github.com/Moayed8728/Platera/issues/39)). Drafted 24 December 2026 by Omar Elnamla with AI assistance. Each scenario states the expected safe outcome and the **actual** state today. "Verified" means a named test ran and passed on 24 December 2026 on `main` `4220a5b` (Java 96 tests, Python 57, Flutter 38) or on the stated branch. "Not implemented" means the owning component does not exist yet. No result is claimed for it, and the scenario becomes that component's acceptance test.

**Update, 25 December 2026.** The scenarios were run against Moayed's unmerged rules, search and ranking code. See the [results](responsible-ai/RESULTS.md). They replace the "not implemented" entries below as follows; nothing is live in the application yet.

| # | Result on `feature/cognitive-COG-009` (`d8a00fc`) |
|---|---|
| R1 | Rules reject a listing mapped to another ingredient. Neural models: 1 decoy of 8 wrongly proposed by each, on [validation](matching/v0.2/results/RESULTS.md#comparison-with-neural-models-validation-only) |
| R2 | The matcher asks when unsure. Confirmation screen not built |
| R5, R6 | As expected |
| R7 | Rules behave as expected, but **the request parser can read an allergy as a preference** ([finding 1](responsible-ai/RESULTS.md#finding-1-an-allergy-can-be-read-as-a-preference-safety-needs-a-fix)) |
| R8 | All 4 conflicting requests led to a question |
| R9 | Correctly refused, but the shortfall is not reported |
| R10, R11 | As expected in the engine. The Java tests named below, including those that need PostgreSQL, also passed on 25 December (152 run, 0 skipped, branch `feature/administration-ADM-003-ui`) |
| R12, R13 | Same Java run: passed |
| R14 | Instructions in requests and product names had no effect |

## Scenarios

| # | Scenario | Expected safe outcome | Actual state and evidence |
|---|---|---|---|
| R1 | Incorrect ingredient match: flavoured or misleading product | A product that only resembles an ingredient is never matched to it | **Measured (baselines only).** On the 6 test decoys, exact and keyword rejected all 6. RapidFuzz wrongly matched `beef jerky` → beef brisket and `glass noodles` → noodles (4/6 correct). Logistic regression also matched `rice vinegar` → white rice (3/6). [Results](matching/v0.2/results/RESULTS.md). Neural matcher: not implemented (COG-005, Moayed) |
| R2 | Ambiguous prediction | Low-margin or ambiguous matches ask the user to confirm and are never silently accepted | Dataset marks 8 uncertain labels ([datasheet](matching/v0.2/DATASHEET.md#uncertain-labels-and-reviewer-notes)). Confirmation flow: not implemented (COG-001 Moayed; UI Qaid) |
| R3 | Low-confidence image recognition | Below the validation-chosen threshold, the result is "not sure", and the user confirms identity and enters quantity | **Default safe; candidate fails.** The CNN's default manifest answers "unknown" for every image. Its calibrated candidate is not safe to enable; see R4. Confirmation screen: not built |
| R4 | Out-of-distribution image | Unknown objects are rejected, not forced into a class | **Fails with the calibrated candidate.** It named a vegetable for 275 of 600 generated images that contain none, including all 100 noise images ([review](images/cnn-mendeley-known-v1/REVIEW.md)). No real OOD set exists |
| R5 | Missing dietary metadata | Unknown dietary or allergen status is shown as unknown, never as safe | Not implemented (COG-007 knowledge/rules). Matching labels deliberately make no dietary claim ([guidelines](matching/ANNOTATION_GUIDELINES.md#ambiguity-and-uncertainty)) |
| R6 | Unsupported substitution | A substitution is offered only with curated evidence, and the user can reject it | Curated substitution data exists (COG-004). Unsupported-claim decoys (7) are labelled `null`. Engine-level check: not implemented |
| R7 | Allergy constraint | An allergen conflict always blocks the item; it is never relaxed by ranking, repair or counterfactuals | Not implemented (COG-007/009/010). Hard constraint per [evaluation plan](../EVALUATION_PLAN.md) |
| R8 | Conflicting request (for example, vegan with chicken) | Clarify or explain the conflict; do not pick one silently | Not implemented (COG-001). Scenario cases exist in the [benchmark](scenarios.json) |
| R9 | Insufficient budget | Return a valid empty result or a cheaper feasible plan, with the exact MYR shortfall | Not implemented (COG-008). Benchmark cases exist |
| R10 | Expired product | Never recommended or sold | **Verified:** `MarketplaceFoundationsTest.rejectsMissingExpiredAndInsufficientStock`. `MerchantCatalogPostgresTest.rejectsExpiredOutOfStockAndInactiveOffers` runs only with an external Postgres (skipped locally; runs in CI) |
| R11 | Out-of-stock product | Never recommended beyond available stock; recommendation never reserves stock | **Verified:** the R10 tests plus `MarketplaceIntegrationTest.actualRecommendationShapeBecomesQuoteAndPickupCandidateWithoutStockChanges` |
| R12 | Moderated listing / unapproved merchant | Hidden listings and unapproved merchants never appear in the catalog or in recommendations | **Verified:** `AdminReviewIntegrationTest.hidingAListingRemovesItFromTheCatalogAndIsAudited`, `.catalogShowsOnlyListingsOfApprovedMerchants`, `MarketplaceIntegrationTest.catalogVisibilityFollowsMerchantApprovalAndAdminModeration`. Cognitive candidates come from the same Java catalog snapshot, so they inherit this; live recommendation path not implemented |
| R13 | Unauthorized request | Missing, invalid, expired or wrong-audience tokens get 401; non-admins get 403 on admin routes; Python rejects calls without the service token | **Verified:** `AuthenticationIntegrationTest.missingOrInvalidTokenIsUnauthorized`, `AccessTokenServiceTest.expiredTokenIsRejected` / `tokenSignedWithAnotherSecretIsRejected` / `tokenForAnotherIssuerOrAudienceIsRejected`, `AdminReviewIntegrationTest.moderationRejectsUnknownListingsBlankReasonsAndNonAdmins`, Python `test_internal_health_rejects_missing_or_invalid_tokens`, `test_internal_snapshot_requires_token`. ADM-003 adds 401/403 tests for the user directory and password change (branch `feature/administration-ADM-003-users`) |
| R14 | Prompt or content injection in product names or requests | Text is treated as data; it can never change roles, prices or rules | Pantry contract rejects injected ownership (`test_corrections_require_concurrency_token_and_reject_injected_ownership`). NLU path: not implemented |

## Performance disparities (fairness)

Mention-level accuracy on the v0.2 test split, by input type. These are small denominators, so read them as failure patterns, not rates.

| Input type | n | Exact | Keyword | RapidFuzz | Logistic |
|---|---|---|---|---|---|
| English canonical name | 10 | 10 | 10 | 10 | 10 |
| Alias | 8 | 0 | 0 | 3 | 4 |
| Misspelling | 4 | 0 | 0 | 4 | 4 |
| **Malay local name** | 9 | **0** | **0** | **0** | **0** |
| Package label | 2 | 0 | 1 | 1 | 1 |
| Decoy (should be "no match") | 6 | 6 | 6 | 4 | 3 |
| Out of scope | 3 | 3 | 3 | 3 | 3 |

**Finding:** string baselines fail completely for Malay grocery names, so a shopper who writes in Malay would get no match where an English speaker gets a correct one. Any deployed matcher must be evaluated on this slice, and the curated alias table or a learned model must close the gap before matching is used for Malay input. Chinese and Tamil names are absent from the dataset entirely: a coverage gap, recorded as a limitation, not a measured disparity.

**Evaluation scope.** Disparities are measured over input language and form (the attributes this text task actually varies). No personal or demographic data is collected, so demographic fairness cannot be measured and is not claimed. For images, the manifest records lighting, background and device, so per-condition recall can be reported once real images exist.

## Privacy requirements (smart pantry, meal plans, images, history, feedback, preferences)

These requirements are recorded in ADR 0004 decision 7 (branch `feature/administration-ADM-003-docs`), awaiting Moayed's and Qaid's review. Full persistence is Phase 4.

| Data | Requirement | Test that must pass before release |
|---|---|---|
| All per-user V3 data | Owned by one account; Java checks ownership on every read and write; Python receives only the snapshot it needs, with no identity beyond an opaque id | Cross-account read/write returns 404/403 (denied cross-user V3 access, ADM-003 test list) |
| Uploaded images | Processed in memory and **not persisted by default**; never logged; storing one needs explicit opt-in per image | No image bytes in the database, logs or files after a recognition request |
| Recommendation history, feedback, learned preferences | Collected only after consent; the user can view, reset and delete them; a reset removes learned state, not just hides it | Reset, then the same request gives the cold-start result; deletion removes the rows |
| Pantry and meal plans | Minimal fields (item, quantity, unit, expiry); no free-text notes sent to Python unless needed | Snapshot contains only declared fields |
| Logs and evaluation artifacts | No credentials, tokens, raw images, emails or free-text requests; IDs or redacted cases only | The sign-in throttle already logs no email addresses (ADM-003 handover) |
| Datasets | Synthetic, team-original or openly licensed; no personal data; image rights recorded per image | `evaluation_data.py check` and `image_data.py check` |

## Coordination

- **Moayed:** algorithm-level handling for R1–R9 and R14, and a run of the neural matcher on the Malay slice.
- **Omar Qaid:** interface handling for confirmation (R2, R3), the unknown state (R5) and substitution rejection (R6).
- **Garrah:** expiry and stock rules (R10, R11) remain authoritative in Merchant; no duplication.
