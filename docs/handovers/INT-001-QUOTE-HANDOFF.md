# INT-001 checkout verification and cart quote proposal

Moayed Mohamed, branch `feature/integration-INT-001-quote-handoff` from main `ec4d9a7`. Refs #41, #37 and #33. The public recommendation branch `feature/cognitive-COG-003-public` is a separate delivery. This branch exercises the private provider merged in #100 and can be reviewed independently.

## Implemented evidence

[CognitiveBasketCheckoutIntegrationTest](../../backend/src/test/java/com/platera/integration/CognitiveBasketCheckoutIntegrationTest.java) uses PostgreSQL 17.10, the live private FastAPI service, Spring MVC's real security and a signed-in synthetic customer. It creates a disposable pickup window for the existing synthetic recipe store. Java verifies a MYR 13.50 recommendation from database listings and projects the confirmed read-only draft to the existing cart API. Creating the quote, cart and intent leaves stock and pickup capacity available. Checkout reserves once, replay returns the same order, and cancellation releases the reservation once. A replay after cancellation returns the existing cancelled order.

The negative cases exercise expiry, stock depletion and offsetting price changes after an intent was issued. Each leaves the saved cart revision and total intact and creates no order, success receipt or pickup booking. A separate case verifies `PICKUP_UNAVAILABLE` when a still-visible listing expires before the chosen window ends, with no inventory or pickup hold. The test fixtures and requests run in rollback-scoped transactions. These scenarios exercise actual query and reservation logic. The existing Merchant transaction suite supplies separate rollback and concurrency coverage.

This evidence checks the existing checkout protection after the user has added the selected lines through the current cart API. The active cart API takes quantities and listing IDs and prices a replacement at current catalog prices. It does not compare those prices with the earlier Cognitive quote.

## Verification

| Command | Result |
|---|---|
| `.\mvnw.cmd -B -ntp clean verify` from `backend` with the private FastAPI and PostgreSQL test environment variables | 252 passed, zero skipped. All five new recommendation-to-checkout scenarios passed. |
| `uv --directory ai-service run --locked pytest -q` | 301 passed. The draft schema and fixtures validate independently of the active cart endpoint. |
| `flutter test test/features/marketplace/marketplace_repository_test.dart` from `mobile` | Four passed, including the existing shared basket fixture. |
| `git diff --check` | Passed. |

Local runtime tests used disposable PostgreSQL on port 18451 and FastAPI on port 18452. Production Java, Flutter and Docker configuration are outside this diff. The Compose smoke was not repeated for this test and contract increment.

## Pending interface review

The [cart quote proposal](../contracts/CART_QUOTE_PROPOSAL.md) specifies an optional v2 quote and a disjoint request shape for the existing cart endpoint. The quote is owner-scoped, short-lived and matched line by line inside the prospective Marketplace transaction. A revision precondition protects the cart the user reviewed. The schema and [fixture](../contracts/fixtures/cart-quote-proposal.json) are for review. The active OpenAPI, persistence, Java providers, authentication and Flutter implementation retain their existing behavior.

| Issue | Coverage | Outstanding |
|---|---|---|
| #41 INT-001 | Partial | Real private recommendation through existing checkout and failure tests. The production confirmation transaction, quote receipt lifecycle and Flutter end-to-end flow still need approval and implementation. |
| #37 MKT-004 | Coordination | Qaid reviews the UI and cart transaction and consumes the approved shapes. |
| #33 COG-003 | Coordination | Moayed adds the public quote projection after the receipt contract is reviewed and the separate public recommendation branch lands. No new migration is allocated here. |

Qaid reviews expected cart revision and explicit replacement. Garrah reviews how line identity, price, availability and pickup are locked and checked in the transaction. Elnamla reviews quote ownership, expiry and deletion. The project lead owns PR creation, review coordination and final-head Foundation acceptance. Permitted AI assistance contributed to the proposal and tests.
