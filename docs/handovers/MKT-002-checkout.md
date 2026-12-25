# MKT-002 checkout implementation handover

- **Issue:** [#34](https://github.com/Moayed8728/Platera/issues/34), assigned to Omar Qaid (Marketplace).
- **Branch:** `feature/marketplace-MKT-002`, based on synchronized `origin/main` at `60dca46`.
- **Coverage:** Partial. Java cart, intent, order and customer history persistence plus the Flutter Java repository are implemented. Checkout intentionally fails with `503 CHECKOUT_UNAVAILABLE` while Garrah's production reservation writer is absent.
- **Related issues:** #35 (Merchant reservation writer), #41 (atomic checkout integration), #47 (CORE-005 contract and migration allocation).

## Implemented

- Allocated V10 PostgreSQL tables for customer carts, immutable intent/order line snapshots and scoped checkout receipts.
- Customer-only cart replacement, one-store and package validation, current listing checks, frozen intent prices, 24-hour intent expiry, order listing/detail/cancel, idempotency replay and safe conflict handling.
- Checkout uses Java only and delegates stock/pickup writes through `ReservationOperations`. No production provider is registered; order writes are not attempted when it is unavailable.
- Marketplace read projections now carry the ingredient ID needed for durable order snapshots.
- Flutter cart/checkout/order repository uses the approved `/api/v1/cart`, `/api/v1/checkout/intents`, `/api/v1/checkout` and `/api/v1/orders` paths. CORS allows `Idempotency-Key` only on checkout commit for configured development origins.

## Checks

- `backend/.\mvnw.cmd -q -DskipTests compile` — passed before the final integration run.
- `backend/.\mvnw.cmd -q -Dtest=MarketplaceCheckoutIntegrationTest test` — passed, 4 tests: cart and intent persistence, fail-closed checkout with no reservation writer, customer-only access, and scoped checkout CORS preflight.
- `mobile/flutter test test/features/marketplace/checkout_repository_test.dart` — passed.
- Java/PostgreSQL tests use the repository's embedded PostgreSQL 17 fixture and synthetic catalog accounts/listings.

## Pending criteria and decisions

- **#34 remains partial:** Garrah's V11 reservation receipts/provider and #41 PostgreSQL concurrency, replay, cancellation, collection and injected rollback tests are required before claiming atomic end-to-end checkout. No Merchant-owned files were changed.
- V10 is allocated after V9 in the shared ledger. The lead must preserve migration ordering when integrating this branch.
- **Shared security review:** Omar Elnamla must review the customer route authorization and development CORS changes before acceptance.
- Independent human review and the required Foundation CI jobs remain outstanding. This handover does not create or update a PR.

## Next action

Review and accept the V10/cart contract and security changes, then stack or merge in the migration order. After Garrah's reservation provider is available, complete #41 against PostgreSQL and remove the fail-closed limitation only after the atomic provider path is verified.
