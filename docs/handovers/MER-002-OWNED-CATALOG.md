# MER-002 owned catalog: stores, products, owner reads and dashboard summary

Responsible human: Garrah Thabit (GitHub `GARRAH-10`). Related: MER-002 #35, MER-003 #38 (provides its data), CORE-005 #47. Claude Code assisted; Garrah reviews and discloses.

Branch `feature/merchant-MER-002-owned-catalog`, stacked on `feature/merchant-MER-002-owned-listings` ([owned writes](MER-002-OWNED-WRITES.md)). Merge that branch first.

## Approval record

On 25 December 2026 Garrah reported that the affected owners approved proceeding with the remaining Merchant Phase 3 contract and changes: Moayed for the shared contract additions, Elnamla for the administration test assertion. This is owner-reported approval, not a GitHub review; the lead and owners still review the diff.

## Contract additions

Added to [business-draft.openapi.yaml](../contracts/business-draft.openapi.yaml), each marked `x-implementation-status: implemented-mer-002`. Existing operations and schemas are unchanged.

| Operation | Route |
|---|---|
| `listOwnedStores`, `createStore` | GET/POST `/api/v1/merchant/stores` |
| `getOwnedStore`, `updateStore` | GET/PATCH `/api/v1/merchant/stores/{storeId}` |
| `getStoreSummary` | GET `/api/v1/merchant/stores/{storeId}/summary` |
| `listOwnedListings` | GET `/api/v1/merchant/stores/{storeId}/listings` |
| `listOwnedPickupSlots` | GET `/api/v1/merchant/stores/{storeId}/pickup-slots` |
| `updatePickupSlot` | PATCH `/api/v1/merchant/stores/{storeId}/pickup-slots/{slotId}` |
| `listOwnedProducts`, `createProduct` | GET/POST `/api/v1/merchant/products` |
| `getOwnedProduct`, `updateProduct` | GET/PATCH `/api/v1/merchant/products/{productId}` |

New schemas: OptionalText, StoreInput, StoreChange, MerchantStore(Page), MerchantStoreSummary, Eligibility, MerchantListing(Page), PickupChange, MerchantPickupSlot(Page), ProductInput, ProductChange, SafetyEvidence, MerchantProduct(Page). Every `$ref` resolves.

## Behavior

- **Stores.** Owner derived from the token. Multiple stores per merchant allowed. Validation reuses `StoreDetails` (name 120, city 100, optional text 500, outer-space trimming, blank rejected). `StoreChange` replaces every editable field, so omitted optional text is cleared; this avoids ambiguous partial nulls. Location is the existing city field; coordinates and opening hours are not modelled.
- **Products.** Owner set from the token (V9 `merchant_id`). Shared products are never returned or edited here. Validation reuses `ProductDetails` (G/ML/EACH, whole EACH, numeric(12,3) without rounding). `ingredientId` must exist in `ingredient` or be null for unknown; nothing is inferred from names. Dietary and allergen evidence are always `UNKNOWN`. Name, package and ingredient are **locked once any listing uses the product** (409 `PRODUCT_IN_USE`), so a listed identity never changes without moderation; description, category and activation stay editable. Product rows are locked `FOR UPDATE`, so an identity edit and a new listing on the same product serialize.
- **Owned listings** include inactive, hidden and expired ones, ordered by expiry, with moderation, eligibility, onHand, reserved, unreserved and customer-available packages, plus derived discount amount and percentage (half-up, two places).
- **Pickup edits.** Capacity never drops below booked places (409 `CAPACITY_BELOW_BOOKED`). Times change only while the window has no bookings (409 `PICKUP_BOOKED`) and has not started (409 `PICKUP_STARTED`).
- **Summary.** Computed live from authoritative rows at `generatedAt`, using `MerchantCatalog` eligibility. Package totals cover active, unexpired listings. Low stock is 1–3 unreserved packages; expiring soon is within 24 hours. Order counts are not in this summary; they come from `getMerchantStatistics` once Marketplace orders exist.
- Unknown and foreign stores and products return concealed 404. Writes lock and recheck the merchant account in the transaction.

## Cross-owner change

`MerchantApprovalIntegrationTest.onlyApprovedMerchantsPassTheMerchantRouteGate`: its approved-merchant GET probe now returns 200, because the demo merchant owns that store and the owned-listings GET exists. Only that final assertion and comment changed (owner-reported approval above).

## Checks

From `backend/`, Java 21, embedded PostgreSQL:

- `./mvnw -B -ntp -Dtest='MerchantCatalogIntegrationTest,MerchantOperationsIntegrationTest,MerchantApprovalIntegrationTest' test`: **28 run, 0 failures** (7 + 12 + 9).
- `./mvnw -B -ntp clean verify`: **BUILD SUCCESS, 190 run, 0 failures, 7 skipped** (the same external-service skips as before).
