# Phase 4 Merchant integration evidence

Garrah Thabit · Refs #41 · merged baseline `62a5af3` (Merchant PR #106 and Cognitive PR #110).

#41 remains partially addressed. The local replay used the running private FastAPI service, Spring API tests and disposable PostgreSQL 17.10. Moayed recorded a separate Android emulator run in the [Cognitive handover](PHASE4-LIVE-COGNITIVE.md). The team still needs to witness one shared run and record its acceptance.

## Order, inventory and pickup

- The real recommendation for “RM20 for two” returned a two-line RM13.50 basket. The customer API returned a quote, imported it with explicit confirmation and the current cart revision, then accepted pickup checkout. Checkout replay returned the same order. Merchant marked the order ready, collected it and retried collection. PostgreSQL assertions confirmed each line lost exactly its purchased quantity, each reservation settled as `COLLECTED`, and the slot still counted one booking.
- A separate Merchant API fixture confirms retrieval through the owned store’s order list and joins the order line to the same listing, product, inventory row, reservation and pickup slot after collection. Each listing ID identifies one sellable inventory batch. The API and persisted order, stock reservation and booking all report `COLLECTED` after replay.
- Cancellation tests cover a recommended basket separately. Checkout replay preserves one order and one hold per line. First cancellation returns `CANCELLED`, restores reserved stock to baseline, and releases the booking. A second cancellation returns `ORDER_STATE_CONFLICT`. Checkout replay returns the same cancelled order.
- The Merchant suite also exercises concurrent checkout for the last packages and pickup place, and an injected checkout receipt failure that rolls back stock, pickup and the order.

The following are exact quantities asserted by the dedicated Merchant API fixtures. On-hand and reserved values are package counts. Pickup is the slot’s booked count.

| Scenario | Before checkout | After checkout | After settlement | After retry |
|---|---|---|---|---|
| Collect 3 packages | 4 on hand, 0 reserved, 0 pickup | 4 on hand, 3 reserved, 1 pickup | 1 on hand, 0 reserved, 1 pickup | 1 on hand, 0 reserved, 1 pickup |
| Cancel 2 packages | 5 on hand, 0 reserved, 0 pickup by fixture setup | 5 on hand, 2 reserved, 1 pickup | 5 on hand, 0 reserved, 0 pickup | 5 on hand, 0 reserved, 0 pickup |

## Quote and snapshot freshness

Confirming a customer-owned quote checks the current cart revision and reloads each listing’s eligibility, stock, product and ingredient identity, package size and unit, and per-line price. It requires a future slot with remaining capacity that ends strictly before the earliest line expiry. This step only updates the cart. Checkout checks the chosen slot and reserves stock and pickup in its order transaction. The replay covered offsetting per-line price changes, stock depletion, expiry and unavailable pickup. The Merchant snapshot test showed that a new capture takes the updated price and drops depleted, expired or deactivated offers and offers without eligible pickup. Distinct batches of the same variant retain distinct listing IDs.

## Allergen and storage evidence

- The Merchant product write API accepts an optional canonical ingredient ID and returns explicit `UNKNOWN` allergen and dietary evidence. It has no declaration fields or persistence for supported allergens. The product name, description and ingredient match do not establish a product-level declaration. The Cognitive vocabulary exists in `ai-service/app/knowledge.py`; it defines supported codes for reasoning and supplies no Merchant declarations.
- The live offer snapshot carries listing, store, product and ingredient IDs, package, price, available stock and expiry. It has no product allergen declaration or applicable storage conditions. `MealPlanFacts` separately reads listing-scoped V13 storage evidence with a source, review timestamp and validity cutoff. The demonstrated positive path uses synthetic reviewed rows. There is no approved Merchant entry and review path for these rows in the merged implementation. Sale expiry and pickup eligibility cannot establish storage validity through a planned meal.
- Moayed and Garrah need to approve which product-level sources and declarations are accepted, how missing, incomplete or outdated evidence stays `UNKNOWN`, how reviewed storage conditions and validity attach to a specific listing, and how both reach the authoritative Cognitive inputs. Moayed coordinates any necessary shared contract or schema change. The merged safety behavior stays in effect while that decision is open.

## Checks

- `mvnw.cmd -B -ntp clean verify` from `backend` passed 317 tests with zero skips, including the amended Merchant test and live Cognitive tests. The live tests used the disposable PostgreSQL database and loopback FastAPI via the `PLATERA_TEST_DB_*` and `PLATERA_TEST_COGNITIVE_*` settings.
- The initial focused Maven run passed 41 tests with zero skips across `CognitiveBasketCheckoutIntegrationTest`, `CognitivePersistenceIntegrationTest`, `BasketImportIntegrationTest`, `MerchantCatalogIntegrationTest`, `MerchantCheckoutIntegrationTest` and `MerchantScenarioFixturesTest`.
- `python -m pytest -q tests/test_knowledge.py tests/test_phase4_recommendation.py tests/test_cognitive_standalone.py` passed 38 tests with zero skips from the locked Cognitive environment.
- The Android evidence linked above comes from Moayed’s run. This branch’s local checks used the Java API and live private service.

## Joint acceptance

Moayed, Omar Qaid and Garrah need to witness the same customer-to-merchant run. Record the quote, order, listing and slot IDs and the stock and booking rows before checkout, after placement, after collection and after retry. Use a separate order for cancellation, then attach the evidence to #41. Elnamla’s security signoff, independent review and final Foundation CI remain with the responsible owners.

Permitted AI assistance supported code inspection, the Merchant test assertions, development verification and this handover. The test amendment and evidence require human review.
