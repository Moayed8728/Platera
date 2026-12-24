# CORE-005 commerce implementation contract

Approved shared behavior for #34, #35 and #41. Public DTOs are in [Business OpenAPI](business-draft.openapi.yaml).
The Java port is [`ReservationOperations`](../../backend/src/main/java/com/platera/merchant/ReservationOperations.java).
The provider and persistence work remain assigned to Qaid and Garrah. Flutter calls Java only.

## Cart and intent

Qaid owns the customer's persistent cart, checkout intent, order lifecycle and replay receipts.
One cart belongs to the authenticated customer and contains a single store's unique listing IDs
with positive whole package counts. Java generates an opaque UUID revision and replaces it on
every committed cart content change. `POST /api/v1/checkout/intents` binds the current nonempty
cart revision, store, current per-line package prices and customer to an intent valid for 24 hours.
Freeze the expected prices as part of the intent so offsetting price changes with an unchanged
grand total still produce `PRICE_CHANGED`. Issuing an intent has no stock
effect. `POST /api/v1/checkout` takes `intentId`, `pickupSlotId`, two-place MYR `expectedTotal` and
UUID `Idempotency-Key`. Java checks the revision, exact line prices/total, owner, eligibility, expiry,
quantities and pickup capacity while holding the transaction locks. A changed cart must obtain a
new intent. Foreign or missing intents are concealed with 404. Expired unused intents return 410.

## Ownership and atomic reservation

Stores retain the existing merchant foreign key. `product.merchant_id` is nullable for existing
shared catalog entries. A newly written merchant-owned product derives its owner from the authenticated
principal. A store listing does not transfer product ownership. Owned routes require ACTIVE and
APPROVED merchant capability. An admin role alone grants no store write privilege. Hidden offers
stay hidden. Identity, package and ingredient changes go back through moderation. Price and stock
updates keep visibility when otherwise eligible. Reject semantic edits that would change active
order commitments. Keep immutable price, product/ingredient, unit and package size snapshots in
each order line, even when a catalog product is later changed. CORS exposes checkout headers only
for reviewed operations and origins. Browser compatibility tests must cover the preflight.

Marketplace opens one PostgreSQL transaction. Acquire intent/order, account, store, product,
listing, inventory and pickup locks in that order, with stable UUID ordering within each type.
Acquire the necessary order/intent and actor locks before looking up or inserting a scoped receipt.
Merchant reservation participates in the same transaction. No independent reservation commit or
HTTP hop. A rejected port result or exception rolls back order, stock, slot and receipt together.
Use the port's `ALREADY_APPLIED` only for a matching existing operation. Lock the same order for
cancel, ready and collect. A `PLACED` order can be cancelled once by its customer. `READY_FOR_PICKUP`
can advance to `COLLECTED`. Cancel releases stock and a slot; collect consumes stock and retains
the slot's cumulative booking. A seller going inactive does not prevent the customer's authorized
cancellation. Booked slot times stay fixed and capacity cannot drop below booked places.

## Replay and errors

Key scope is `(customer_id, operation, idempotency_key)`. Fingerprint intent ID, pickup slot ID and
expected total in integer minor units. The immutable intent supplies the cart revision and the
server's canonical sorted lines. Canonical values compare independent of JSON field order. For an
existing key, compare fingerprints before reading current cart state. Identical successful requests
return HTTP 200 and the same order in its current state. First success is 201. A changed payload
under the same key returns `409 IDEMPOTENCY_CONFLICT`. A different key for a consumed intent
returns `409 INTENT_CONSUMED`. A successful receipt is retained 30 days. After cleanup the durable
unique order-to-intent link still returns `INTENT_CONSUMED`. A failed transaction creates no success
receipt. Use `409 CART_CHANGED`, `PRICE_CHANGED`, `LISTING_UNAVAILABLE` or `PICKUP_UNAVAILABLE`
for the corresponding canonical conflicts. A dependency outage returns 503 and stores no result
unless the transaction already committed, in which case a retry resolves through the receipt.

## Persistence and acceptance

Qaid's persistence packet owns customer-unique carts, versioned cart lines, customer-owned intents,
orders with unique intent IDs, immutable order lines and scoped unique success receipts. Garrah owns
stock and pickup reservations with uniqueness by order/listing and one pickup booking per order.
Keep the durable consumed-intent marker for the order lifetime. Elnamla reviews retention and
account deletion before any routine purge activates. The lead reserves V9 for Garrah's product
ownership, V10 for Qaid's carts/intents/orders/receipts and V11 for Garrah's reservation receipts
that reference V10 orders. See the [migration ledger](../DATABASE.md) for filenames and merge
ordering. Contract-driven development and test doubles can proceed now.

#41 requires PostgreSQL cases for concurrent stock and pickup contention, duplicate key and consumed
intent retries, stale cart/price, expired pickup, foreign resources, cancellation after suspension,
repeat collection and fault-injected atomic rollback. Validate request/response and problem details
from the OpenAPI before enabling provider routes. Independent human review and four Foundation jobs
gate merge and activation.
