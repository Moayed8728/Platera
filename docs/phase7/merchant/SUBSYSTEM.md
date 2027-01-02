# Merchant catalog, inventory and reservations

Flutter’s Merchant workspace uses the Java APIs through the shared authenticated client. Java derives identity from the session and checks approval and ownership. PostgreSQL is authoritative for stores, products, offers, inventory, reservations, orders and pickup windows. The private Python service receives bounded Java snapshots and has no direct database or commerce access.

## API surface

| Relative to `/api/v1/merchant` | Operations and authority |
|---|---|
| `/stores` | GET owned stores, POST create. Approval is required for writes. |
| `/stores/{storeId}`, `/summary`, `/statistics` under the store | Read/edit owned store and read dashboard counts. |
| `/ingredients`, `/products`, `/products/{productId}` | Read canonical vocabulary and read/create/update owned products. A blank mapping stays unknown. A listed product’s identity fields are protected. |
| `/stores/{storeId}/listings`, `/listings/{listingId}` under the store | Read store listings, POST a new listing off sale, PATCH sale status, terms and absolute stock count. Listing activation and moderation determine visibility. |
| `/listings/{listingId}/inventory-history` under the store | Read initial and recount history with reserved quantities. Checkout movements have separate reservation receipts. |
| `/listings/{listingId}/storage-evidence` under the store | PUT a confirmed label-derived storage cutoff, DELETE to withdraw. The source is tied to the listing batch. |
| `/pickup-slots`, `/pickup-slots/{slotId}` under the store | Read, create and resize future pickup windows. Existing bookings constrain resizing. |
| `/orders`, `/orders/{orderId}` under the store | Read owned order pages and advance `PLACED → READY_FOR_PICKUP → COLLECTED`. Marketplace owns checkout and customer cancellation. |

Controller routes and DTOs are in `com.platera.merchant.operations`. Rejected requests are returned through the shared problem contract. Examples include concealed foreign resources, invalid listing terms, stock below the reserved count, and invalid order transitions. Prices are exact MYR decimals and the discounted price is below the original. Product quantities use G, ML or whole EACH. A positive count on an expired, inactive or hidden listing does not make it purchasable. See the [commerce contract](../../contracts/COMMERCE.md) and [Merchant module](../../modules/merchant.md).

## Transactions and validation

The checkout transaction spans the Marketplace order and line snapshots, the V11 `stock_reservation` rows and one `pickup_booking`. Merchant locks the relevant rows in its ordered sequence and checks every line and the chosen slot before reserving. The invariant is `0 ≤ reserved ≤ on_hand`. Pickup bookings stay within capacity. Concurrent requests and identical checkout retries are exercised in PostgreSQL regression tests.

Cancellation releases the reserved packages and booked place once. Collection decrements physical and reserved stock once and settles the booking as collected. The occupied pickup place remains counted. IDs preserve the order line’s original listing and batch through collection and retry. The caller’s transaction rolls back inventory, capacity and order writes together on a failure.

## Cognitive and safety boundaries

`MerchantCatalog` supplies current listing, variant, canonical ingredient, unit, price, stock and expiry facts. `CatalogSnapshotAssembler` constructs eligible offers for Cognitive. Java rechecks checkout facts and the chosen pickup window. Variants and batches keep separate identities. Offer sale expiry gates pickup eligibility. Meal planning also checks the separately recorded label date against the meal schedule and checks availability across the planned purchases. Recounting upward or changing the listing expiry withdraws the stored label evidence.

A canonical ingredient match is an identity link. It does not establish a product-level dietary or allergen declaration. The current Merchant product path reports `UNKNOWN`; when a customer constraint requires unavailable evidence, Cognitive withholds a purchase. The demo uses synthetic fixtures and simulated package labels. Real retailer imports, verified product claims and production deployment are outside the academic prototype’s scope.

This delivery introduces documentation and demo evidence. It allocates no database migration and changes no API or model behavior.
