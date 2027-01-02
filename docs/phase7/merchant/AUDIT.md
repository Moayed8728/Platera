# Merchant release audit

3 January 2027 · baseline `de72a21` · [#43](https://github.com/Moayed8728/Platera/issues/43) and [#44](https://github.com/Moayed8728/Platera/issues/44) · synthetic local data.

## Requirements and evidence

| Area | What is verified | Evidence boundary |
|---|---|---|
| Merchant identity and approval | Authenticated role routing, pending/denied approval experience, current approval before writes, owner-only stores, products, listings, storage and order operations | `AuthenticationIntegrationTest`, `MerchantApprovalIntegrationTest`, `ContractAccessIntegrationTest`, `MerchantCatalogIntegrationTest`, Flutter Merchant home tests |
| Dashboard and catalog | Store creation/editing, live summary counts, owned product management, canonical ingredient mapping with explicit unknown, and protected identity fields for listed products | `MerchantCatalogIntegrationTest`, `MerchantOperationsIntegrationTest`, Merchant widget tests |
| Listings, surplus, prices and expiry | New batch starts off sale, positive exact prices, discounted below original, whole package stock and valid expiry. Expired/deactivated/moderated lots drop from purchasable snapshots | `MerchantOperationsIntegrationTest`, `MerchantScenarioFixturesTest`, domain tests |
| Inventory | Available stock excludes reservations, recount below reserved is rejected, history keeps prior counts, and concurrent recount and checkout preserve the balance | PostgreSQL Merchant operations and reservation tests |
| Reservations, pickup and fulfillment | Checkout holds stock and pickup atomically; contention, ownership and replay are checked; injected receipt failure rolls back. Collection consumes once and retains booking. Cancellation releases once | `MerchantCheckoutIntegrationTest`, `BasketImportIntegrationTest`, `CognitiveBasketCheckoutIntegrationTest` |
| Cognitive integration | Fresh purchasable snapshots exclude ineligible offers and keep package and ingredient identities. Real recommendation checkout respects stock and price. Two-day plans require confirmed label dates and feasible pickup; the short or withdrawn label case is refused | `MerchantScenarioFixturesTest`, `CognitiveBasketCheckoutIntegrationTest`, `CognitivePersistenceIntegrationTest` |
| Safety and UI accessibility | Synthetic label dates stay distinct from sale expiry, unavailable dietary/allergen evidence remains unknown. Merchant UI tests cover pending/denied state, retries, form errors, long order lists, label confirmation, collection confirmation and 320 px at 2× text | Merchant catalog, Cognitive storage/acceptance and Merchant widget tests |

The traceability covers the Merchant responsibilities within V3-07, V3-09, V3-13 and V3-14, and the earlier Merchant requirements MER-001 through MER-003. The [Phase 5 evidence](../../handovers/PHASE5-MERCHANT-RESULTS.json) remains historical. No protected evaluation or model change was part of this audit.

## Observed runs

| Check | Actual outcome |
|---|---|
| Backend `clean verify` | **479 passed, zero failures or skips** with disposable PostgreSQL 17.10 and the private FastAPI service. This includes 13 Merchant checkout tests, 9 catalog tests, 12 operations tests, 5 Merchant snapshot fixture tests, 6 live Cognitive checkout tests and 5 live persistence tests. |
| Flutter 3.47.9 | Locked dependencies resolved. Analysis reported no issues. **231 tests passed, 1 skipped**. The opt-in live conversation-memory test was outside this Merchant run. The debug web build succeeded. |
| Focused Cognitive tests | **66 passed, zero skips** for recommendation, planning, knowledge and basket contracts. |
| Protected-data repository check | **42/42 passed** using `python scripts/protected_data_check.py` after staging the synthetic Merchant screenshots. |
| Browser and live services | Edge headless at 412 × 915 and Kuala Lumpur time. Merchant signed in, opened the dashboard, products, listings, pickup and orders, then marked a real order ready and collected it. The customer order was prepared via the real recommendation/checkout API. The product form rejected blank required fields, and saved the synthetic 300 g product with its ingredient deliberately left unknown. |

### Live stock and safety evidence

| Moment | Chicken 400 g, on hand / reserved | Broccoli 250 g, on hand / reserved | Pickup |
|---|---:|---:|---|
| Before checkout, fresh fixture | 4 / 0 | 6 / 0 | 0 of 2 |
| After checkout, queried in PostgreSQL | 4 / 1 | 6 / 1 | 1 of 2 shown in Merchant pickup |
| After Merchant collection and API retry, queried in PostgreSQL | 3 / 0 | 5 / 0 | 1 of 2, booking status `COLLECTED` |

The RM13.50 checkout used the active synthetic batches. The original stock reservation rows settled as `COLLECTED`, and the customer API reported `COLLECTED` for the same order after the retry. The separately verified cancellation and contention scenarios are in the backend suite. The live planning API returned `STORAGE_UNVERIFIED` with unconfirmed labels, created a RM27.00 draft after both simulated label confirmations, and returned `STORAGE_UNVERIFIED` after withdrawing the broccoli label.

Screenshots from the live local demo: [dashboard](../../evidence/phase7-merchant/01-dashboard.png), [listings and reserved stock](../../evidence/phase7-merchant/03-listings.png), [pickup](../../evidence/phase7-merchant/04-pickup.png), [placed](../../evidence/phase7-merchant/05-placed.png), [collected](../../evidence/phase7-merchant/06-collected.png), [product validation](../../evidence/phase7-merchant/07-product-validation.png) and [product saved](../../evidence/phase7-merchant/08-product-saved.png). The [baseline Products tab](../../evidence/phase7-merchant/02-products.png) starts empty because demo listings reference shared seeded products while Products lists merchant-owned records.

## Reproduction

- From `backend`, run `.\mvnw.cmd -B -ntp clean verify` with `PLATERA_TEST_DB_URL`, `PLATERA_TEST_DB_USER`, `PLATERA_TEST_DB_PASSWORD`, `PLATERA_TEST_COGNITIVE_URL` and `PLATERA_TEST_COGNITIVE_TOKEN` pointed to disposable PostgreSQL 17.10 and the matching live loopback FastAPI service. The backend tests also create embedded PostgreSQL instances.
- From `mobile`, run Flutter 3.47.9 with `pub get --enforce-lockfile`, `analyze`, and `test`. For the development browser, build with `flutter build web --debug --no-pub --dart-define=PLATERA_API_BASE_URL=http://127.0.0.1:18473` and serve the result on loopback port 7357.
- From `ai-service`, run `uv sync --locked` and `uv run --locked pytest -q tests/test_phase4_recommendation.py tests/test_phase4_planning.py tests/test_knowledge.py tests/test_basket_contract.py`.

## Release boundaries and proposed follow-ups

- The final walkthrough needs a pickup window ahead of the first planned meal. The current customer explanation for a missing qualifying slot is generic. Use the [demo preflight](DEMO.md) for release rehearsal. If the team requires a dedicated reason, Moayed and Qaid can expose the pickup cause across the Java response and customer UI, with a regression that offers an otherwise feasible basket.
- The narrow product form clips the tail of the package-size validation message at 412 px. Submission is blocked and the field is highlighted. A targeted UI follow-up can allow the message to wrap and assert its full visibility at 320 px with 2× text. [Observed validation](../../evidence/phase7-merchant/07-product-validation.png)
- Merchant creation and recommendations assume the supplied synthetic catalog and ownership model. Live retailer ingestion and verified real-product evidence are outside the release scope. Keep the current refusal for required, unavailable safety facts.
- Run the final presentation-device rehearsal and independent human review. The lead owns Foundation CI on the final synchronized head, signed release and course submission. This audit supplies Merchant evidence for #43 and #44.

No Merchant release-blocking defect reproduced in these checks. Native Android/iOS and physical-device acceptance were outside the verified browser scope. The signed release artifact, official submission deadline and course hand-in remain for the lead to verify.
