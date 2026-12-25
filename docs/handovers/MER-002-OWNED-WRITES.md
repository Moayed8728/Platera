# MER-002 owned listing and pickup writes

Responsible human: Garrah Thabit. GitHub login verified on 25 December 2026 with `gh auth status`: `GARRAH-10` (Garrah Algalal), push access to `Moayed8728/Platera`. Related tasks: MER-002 #35 (partial), MER-003 #38 (not started here), INT-001 #41 and CORE-005 #47. Claude Code assisted with the audit, implementation, tests and this note; Garrah reviews the result and carries the assistance into assessed disclosures.

Branch `feature/merchant-MER-002-owned-listings`, started from main `af10dee` (PR #71, V9). The working tree was clean; no other member's work was changed.

## Delivered

The three Merchant write operations already in the accepted [business contract](../contracts/business-draft.openapi.yaml), using its exact request and response schemas:

| Operation | Route | Behavior |
|---|---|---|
| `createListing` | POST `/api/v1/merchant/stores/{storeId}/listings` | 201 `Listing`. Creates the listing **inactive** with its inventory row (`reserved = 0`) in one transaction |
| `updateListing` | PATCH `/api/v1/merchant/stores/{storeId}/listings/{listingId}` | 200 `Listing`. Partial: prices, expiry, `onHand` (absolute physical count), `active` |
| `createPickupSlot` | POST `/api/v1/merchant/stores/{storeId}/pickup-slots` | 201 `PickupSlot` with `remaining = capacity` |

Code: `backend/src/main/java/com/platera/merchant/operations/`. No migration, shared contract, security or router change. The security chain already admits only approved merchants to `/api/v1/merchant/**`.

Rules enforced:

- **Ownership.** The store must belong to the caller. Unknown and foreign stores, listings and products all return the same concealed 404. A listing may use a shared product (`merchant_id IS NULL`) or one the caller owns; another merchant's product is 404. A listing does not transfer product ownership.
- **Capability inside the transaction.** The account row is locked and rechecked (MERCHANT, ACTIVE, APPROVED), so a concurrent disapproval or suspension cannot interleave with a write (403 `FORBIDDEN`).
- **Prices.** Reuses `ListingTerms`: positive two-place MYR, discounted strictly below original, max `9999999999.99`. A partial edit validates the merged result. Contract `Money` pattern rejects signs, exponents and other scales.
- **Expiry.** Creation, an expiry change and activation need a deadline strictly in the future, checked after truncating to PostgreSQL microseconds. An expired listing can still be turned off.
- **Stock.** `onHand >= 0`. A recount uses `InventoryBalance.recount` and never drops below reserved packages (409 `STOCK_BELOW_RESERVED`). Merchants cannot write `reserved`.
- **Moderation.** Merchant edits never touch `moderation_status`. Hidden listings stay hidden; price and stock edits keep visibility.
- **Inactive products** cannot be listed or activated (409 `PRODUCT_INACTIVE`).
- **Pickup windows** start in the future, end after they start, have capacity at least 1, and are unique per store window (409 `PICKUP_EXISTS`).
- **Atomicity.** Any rejection rolls back the whole edit. Database outages map to 503 `MERCHANT_UNAVAILABLE`.

The response `availablePackages` keeps `MerchantCatalog`'s meaning: zero while inactive, hidden, expired or out of stock.

## Concurrency strategy

Each write runs in one transaction and takes row locks in the accepted commerce order: account (`FOR SHARE`), store (`FOR SHARE`), product (`FOR SHARE`), listing (`FOR UPDATE`), inventory (`FOR UPDATE`). This is the order the CORE-005 packet sets for checkout, so a merchant recount and a future reservation on the same listing serialize instead of deadlocking. Duplicate creation is decided by the existing unique constraints (`listing(store_id, product_id, expires_at)`, `pickup_slot(store_id, starts_at, ends_at)`).

## Checks

Commands run from `backend/` with Java 21 (Temurin 21.0.13) against disposable embedded PostgreSQL, not an application database.

- `./mvnw -B -ntp -Dtest=MerchantOperationsIntegrationTest test`: **12 run, 0 failures**. Covers create and activate, owned/shared/foreign/missing/inactive products, foreign store and listing concealment, invalid prices, quantities, expiry and malformed JSON, merged partial updates with moderation kept, expired deactivation, recount below reserved, rollback of a half-valid edit, loss of approval, customer 403 and anonymous 401, pickup validation, **8-way concurrent duplicate listing and pickup creation (exactly one 201)**, and **10 rounds of a recount racing a simulated reservation** with the invariant `reserved <= on_hand` held and a clean 409 when the reservation wins.
- `./mvnw -B -ntp clean verify`: **BUILD FAILURE, 183 run, 182 passed or skipped, 1 failure, 7 skipped.** The only failure is the cross-owner assertion below. The 7 skips are the same external-service cases recorded in [MER-002-V9](MER-002-V9.md) (MerchantCatalogPostgresTest 4, KnowledgePostgresTest 1, PhaseTwoSnapshotIntegrationTest 2). Flutter, Compose and remote Foundation CI were not run: no Flutter or infrastructure file changed.

## Cross-owner test update (owner-reported approval)

`administration/merchant/MerchantApprovalIntegrationTest.onlyApprovedMerchantsPassTheMerchantRouteGate` (Elnamla) probed `GET /api/v1/merchant/stores/{id}/listings` and expected 404 because no merchant endpoint existed. The contracted POST now lives on that path, so the GET returns 405. On 25 December 2026 Garrah reported that the affected owners approved proceeding. This is owner-reported approval, not a GitHub review. The only change is that final assertion (`isMethodNotAllowed()`) and its comment; the 403 gate assertions for pending, customer and admin tokens are unchanged. Rerun: `./mvnw -B -ntp -Dtest=MerchantApprovalIntegrationTest test`, **9 run, 0 failures**. Elnamla still reviews it.

## Not delivered and why

- **Owned reads, store and product writes, dashboard, inventory history.** Not in the accepted contract. The old [proposal](MER-002-CONTRACT-PROPOSAL.md) GETs (`/merchant/stores`, owned listings with eligibility, owned slots), store/product writes and inventory adjustments still need Moayed's contract approval (and Elnamla for the store-approval interplay). Without owned reads a Flutter dashboard cannot show real numbers, so none were invented.
- **Optimistic versions and `Idempotency-Key` on these writes.** They need columns or receipt tables, so a migration allocation from Moayed. Today a retried POST after a lost response returns 409 `LISTING_EXISTS` or `PICKUP_EXISTS` rather than replaying.
- **Reservation, release and collection writer; fulfillment; statistics.** Depend on Qaid's V10 orders (still only on `origin/feature/marketplace-MKT-002`) and Garrah's V11.
- **Pickup slot edits.** Not in the contract.
- **Merchant Flutter screens (MER-003).** Blocked on owned reads above and on registering a Merchant route in `core/routing/app_router.dart` (Qaid).
- **AI evaluation catalog scenarios.** Need Moayed's metadata contract and Elnamla's independent-evaluation labels first.

## Next actions

1. Elnamla and the lead: decide the `MerchantApprovalIntegrationTest` change.
2. Moayed: approve the owned read and store/product write packet, and allocate any version/receipt migration.
3. Qaid: merge V10, then Garrah implements V11 and the `ReservationOperations` writer.
4. Lead: review, PR, final-head Foundation CI.
