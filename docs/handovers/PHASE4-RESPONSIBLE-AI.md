# Phase 4: responsible AI, security and evaluation preparation

For Moayed Mohamed (lead), Omar Qaid and Garrah Thabit. Branch `feature/admin-phase4-responsible-ai` from `main` `3a9eb30`, 26 December 2026. Prepared for Omar Elnamla with AI assistance (Claude Code); no independent human review yet. Refs #31, #33, #41, #42.

**State of the project at this commit:** no recommendation, pantry, plan, photo, feedback or preference endpoint exists, in Java or in Python. This branch prepares the rules, tests and tools that those providers must pass. Cases that need a provider are listed as not run.

## Must be fixed before going live

1. **An allergy spelled differently is treated as safe (Moayed).** With "peanuts" declared as "peanut", or "prawn" as "crustaceans", the rules offer a basket that contains the allergen. The plan contract and the request parser already use different words. [Details and suggested fix](../evaluation/responsible-ai/RESULTS.md#finding-3-an-allergy-spelled-differently-is-treated-as-safe-safety-needs-a-fix).
2. **Feedback cannot be sent (Moayed).** `POST /recommendations/{recommendationId}/feedback` needs an ID and a version, but no recommendation response returns them.
3. **Free text can be stored with a plan (Moayed).** `preferences` in the alternatives request accepts any 80 characters, although plans may hold no raw text. Use fixed codes.
4. **Photo time limit (Moayed).** Java waits 2 seconds for Python (`platera.cognitive.timeout`), while the photo contract allows 4. Give photos their own limit.
5. **No request limit for recommendations (Moayed).** Photos have one; recommendations, which also run a search, have none.

## Delivered

| Part | Where |
|---|---|
| Customer-only rule for all 21 cognitive operations; browser rules for `DELETE` and `Idempotency-Key` | `SecurityConfiguration` |
| Test that compares every contract operation with the running security rules | `ContractAccessIntegrationTest` |
| Test that customers cannot reach each other's cart, intent or order | `CustomerIsolationIntegrationTest` |
| Consent, withdrawal and reset rules (not stored yet) | `PersonalizationConsent` |
| Access, consent, photo, log and retention rules for providers | [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md) |
| Evaluation harness, smoke test and protected data check | [HARNESS.md](../evaluation/HARNESS.md) |

No migration, dependency, contract file, mobile screen or cognitive algorithm was changed. For a signed-in customer, the unbuilt routes now answer `404` instead of `403`.

## Integration scenarios

"Passed" means that a named test ran on this branch on 26 December.

| Scenario | Result | Evidence or reason |
|---|---|---|
| **Authentication:** signed out, expired, revoked, disabled, wrong role | Passed for every cognitive route | `ContractAccessIntegrationTest`. The routes have no provider, so this proves the entrance only |
| **Ownership:** pantry, plan, feedback and preferences of another customer | **Not run** | No provider. ADR 0005 states the test each one needs |
| Ownership: cart, checkout intent and order of another customer | Passed | `CustomerIsolationIntegrationTest` |
| **Photos:** invalid, too large, unsupported, unknown, kept or not | **Not run** | No upload route |
| Photos: recognition switched off | Passed | `protected_data_check.py`: every model is withheld, and the service has no image code |
| **Personalization:** neutral start, consent, withdrawal, reset | Rules passed; storage **not run** | `PersonalizationConsentTest`. No table allocated |
| Personalization: duplicate feedback, other customers | **Not run** | No storage |
| **Recommendations:** contradicting request | Passed offline | `responsible_ai_scenarios.py` R8 |
| Recommendations: allergy | **Failed 2 of 7** | Point 1 above |
| Recommendations: budget, sold out, expired, unknown diet | Passed offline | R5, R9, R10, R11 |
| Recommendations: a change needs confirmation | **Not run** | In the contract; no provider |
| **Shopping:** cart by a merchant, administrator or signed-out caller | Passed | `customerCommerceRoutesRefuseOtherRolesBeforeAnyController`, `customerRoutesRequireAuthenticationAndRejectNonCustomerAccounts` |
| Shopping: changed stock, changed price, repeated checkout | Passed | `MerchantCheckoutIntegrationTest` |
| Shopping: a placed order keeps its price and items | Passed for price and cart changes | `CustomerIsolationIntegrationTest`. Plan repair does not exist |
| **Merchants:** unapproved, or another merchant's store | Passed | `MerchantOperationsIntegrationTest`, `MerchantCheckoutIntegrationTest` |

## Checks

| Check | Result |
|---|---|
| Java, with PostgreSQL 17.10 and a running FastAPI | 236 passed, 0 skipped |
| `pytest` in `ai-service` | 266 passed |
| `pytest scripts/tests`, with the image libraries | 70 passed, 2 skipped (they need torch) |
| `responsible_ai_scenarios.py` | Rules **25 / 27** (point 1), requests 38 / 38, benchmark 37 / 37 |
| `protected_data_check.py` | 41 / 41; both final tests closed |
| `git diff --check` | Clean |

Not run: Flutter (no mobile file changed), Docker Compose (Docker was not running) and GitHub CI, which starts with a pull request. CI does not run `scripts/tests`; Moayed owns that workflow. No protected test was scored.

## Next steps

| Who | Action |
|---|---|
| Moayed | Points 1 to 5. Allocate a migration for consent, learned state and feedback. Review ADR 0005 and the harness format |
| Omar Qaid | Review sections 1 and 2 of ADR 0005: error answers and the consent switch |
| Garrah | Confirm that merchants can declare allergens with the 14 contract codes. Today no product has a reviewed declaration, so every allergy leads to a question |
| Omar Elnamla | Review this branch, then test each provider for ownership, photos and logs as it arrives |

**Rollback:** revert the branch. Nothing is stored and no API was added.

## Issue coverage

All partial; none is ready to close.

| Issue | Covered here | Remaining |
|---|---|---|
| #31 Adaptive preferences | Consent and reset rules | Storage, learning, feedback, isolation |
| #33 Java cognitive workflows | Role rules and their tests | All providers |
| #41 Checkout and basket integration | Customer isolation, unchanged orders | Recommendation to cart |
| #42 Evaluation | Harness and data checks | Every measured comparison (Phase 5) |
