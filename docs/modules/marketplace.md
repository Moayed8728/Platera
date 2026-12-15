# Customer marketplace and ordering

Omar Qaid owns customer discovery, product details, cart, checkout, pickup and customer order history. Start with [MKT-001](../tasks/README.md#marketplace). Use Merchant's read-only catalog projection and transactional inventory service. Checkout and cancellation require authorization, idempotency, price revalidation and one-store consistency. Recommendation-to-cart uses the same cart rules.

## Phase 2 browse foundation

MKT-001 adds a read-only `CatalogReadPort` seam and browsing controller for stores, store listings and listing details. The port is supplied by Merchant; Marketplace does not persist or mutate catalog, price or stock data. The controller is opt-in and must only be enabled when the Merchant adapter and public security rules are configured. Its response fields and query parameters follow the candidate business contract, which is still pending owner review.

The Flutter Marketplace feature has customer routes for store discovery, paged listing search/filter/sort and listing details. Debug builds use deterministic synthetic Johor Bahru fixtures; release builds call Java through the shared Dio client. Core security currently denies business routes, and the candidate API remains unapproved, so live browse requires the contract review, Merchant adapter and coordinated security configuration. This branch registers the customer Marketplace home in the shared router; that routing change needs project-lead review before merge. Cart, checkout, reservations, pickup booking and orders remain later tasks.
