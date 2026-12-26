# Phase 4 Merchant catalog and checkout

Garrah Thabit owns this delivery. Codex assisted with implementation, tests and documentation. Branch `feature/merchant-phase4-cognitive-integration` starts from `main` at `898d123` and includes the merged Phase 3 Merchant services, V11 reservations and Phase 4 quote work. The earlier local reservation draft is preserved in its own checkout. The separate V3 handbook is documented as unavailable in PROJECT_STATUS.md.

The shared Phase 4 contract was already frozen in [PHASE4.md](../contracts/PHASE4.md) and its [snapshot schema](../contracts/snapshot-validation.schema.yaml). This delivery uses that revision with the CORE-005 commerce decisions. No migration, shared wire change or new endpoint is needed for this work. Marketplace and Cognitive consume the existing PostgreSQL-backed projections. The lead coordinates review with Moayed, Qaid and Elnamla.

| Consumer | Existing boundary and semantics |
|---|---|
| Moayed | CatalogSnapshotAssembler.assemblePurchasable captures listings and recipe knowledge within a repeatable-read transaction at the supplied reference time. Recommendation v2 assigns the snapshot UUID. The next capture reads current data. A snapshot or quote ID identifies an observation, not a stock hold. |
| Qaid | The browse adapter groups by store and product ID. Product IDs identify sellable variants and listing IDs identify purchasable batches. Confirmed quotes and order lines retain exact listing references. Prices, package quantities, eligibility and unreserved stock are evaluated per listing. |
| Elnamla | A product linked to another merchant is ineligible even if the listing row says active and visible. A null product owner is an allowed shared catalog entry. The reservation provider rechecks product ownership on its locked row. The private snapshot contains no seller account IDs, emails or customer data. |

The existing schema represents the batch by listing ID and the variant by product ID. A representative example offer is `{"id":"a7300000-0000-4000-8000-000000000001","storeId":"a7100000-0000-4000-8000-000000000001","productId":"a7200000-0000-4000-8000-000000000001","ingredientId":"30000000-0000-4000-8000-000000000001","name":"Chicken breast, 500 g","packageQuantity":"500.000","packageUnit":"G","discountedPrice":"9.60","availablePackages":4,"expiresAt":"2030-01-20T12:00:00Z"}`. See [the existing synthetic snapshot examples](../contracts/fixtures/phase4-recommendations.json) for the surrounding recommendation contract. Inclusion establishes the accepted sale eligibility and at least one future non-full pickup window ending strictly before expiry. Checkout rechecks the selected slot and stock inside the transaction. The provider now checks the authoritative clock after locking pickup, so a window that starts during the wait is rejected.

The development fixture uses the existing chicken, broccoli and cauliflower IDs and exact stored G, ML and EACH package quantities. Two chicken pack sizes share the chicken ingredient ID and stay separate variants. Chicken-flavour noodles and milk in the fixture have no agreed mapping and retain null. Free-text names and missing metadata provide no allergen evidence. Vocabulary corrections remain with Moayed.

| Reproducible scenario | Expected result |
|---|---|
| Same product with two valid batches, plus a distinct package size for the same ingredient | Two batch IDs share one product ID and keep separate stock and prices. The third has its own product ID. |
| Depletion or deactivation after a recommendation | Refresh excludes the affected listing. A valid alternate batch remains eligible. |
| Price rises after a draft | Fresh snapshot shows MYR 11.20 for the affected listing. The original snapshot retains MYR 9.60. |
| Expired batch or expiry exactly at pickup end | Excluded while a later-expiring batch stays eligible. |
| Insufficient stock and full pickup | Existing checkout tests contest the final package or place. Refresh excludes offers with no eligible pickup window. |
| Merchant suspension or wrong owner | Snapshot excludes affected offers. Direct reservation rejects the mismatched product without modifying stock or pickup. Existing fulfillment tests reject cross-merchant access. |
| Pickup starts after request creation and before locked validation | Reservation refuses the slot and preserves stock and pickup counts. |
| AI basket through checkout | Existing live-provider tests cover accepted recommendations, stock and pickup reservation, replay, cancellation and stale price/stock/expiry conflicts. Existing quote tests cover explicit confirmation and owner isolation before checkout. |

Run `MerchantScenarioFixturesTest` to reproduce the fixed-time snapshot cases against disposable PostgreSQL. The tests roll back their synthetic rows and leave the accepted demo and evaluation datasets intact. Merchant's fixture outputs are inputs for COG-010 repair and do not establish automatic repair behavior. Saved-plan confirmation, repair triggers and final integrated review remain coordinated under #29, #33, #37 and #41.

## Verification

From `backend`, Java 21 `.\mvnw.cmd -B -ntp clean verify` passed **301 tests with zero skips** using a disposable PostgreSQL 17.10 container and the real private FastAPI service. That includes five live Cognitive basket/checkout tests and eight quote import tests. Both disposable external services were stopped afterward. The full run included all production changes and snapshot regressions.

On the final code and tests, `.\mvnw.cmd -B -ntp "-Dtest=MerchantCheckoutIntegrationTest,MerchantScenarioFixturesTest" test` passed **17 tests with zero skips**. The additional late receipt-write failure case verified rollback of order, stock, pickup and replay receipts and a successful retry with the same key. `git diff --check` passed. Remote Foundation CI and independent affected-owner review remain due. No PR was opened by the implementing agent.
