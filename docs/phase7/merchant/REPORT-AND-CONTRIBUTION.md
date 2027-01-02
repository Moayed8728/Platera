# Assessed report material and individual contribution

## Merchant section for the report

The Merchant subsystem turns surplus lots into time-bounded offers linked to canonical ingredients when a match is known. Each listing has its own package, price, expiry and inventory state. Java validates each purchase against current inventory and a feasible pickup slot, then records stock and pickup reservations in PostgreSQL in the Marketplace checkout transaction. Cancellation releases resources and collection consumes stock once while retaining the pickup booking. The shared catalog supplies authoritative facts to Cognitive for recommendation and planning. Safety evidence remains conservative: eligibility for sale is separate from storage evidence, and missing verified allergen evidence remains unknown.

Use the [audit](AUDIT.md) for reproducible results and limitations. The Phase 5 experiments used small synthetic catalogs and should be described as engineering evidence for these scenarios. They provide no empirical retailer uptake, food-safety, sustainability or customer satisfaction estimate.

## Garrah Thabit’s individual evidence

| Contribution | Traceable evidence |
|---|---|
| Input rules for product/package/price/expiry and stock/pickup invariants | `6161159`, `ce9f4af`; [MER-002 domain handover](../../handovers/MER-002-DOMAIN.md). |
| Owned listing and pickup writes, catalog and store summary | `c2ba663`, `654700b`; [owned catalog handover](../../handovers/MER-002-OWNED-CATALOG.md). |
| Reservation, release, collection and Merchant fulfillment | `791eb58`; [V11 handover and concurrency evidence](../../handovers/MER-002-RESERVATIONS.md). |
| Phase 4 catalog and accepted integration evidence | Merged #106 and #113; [acceptance](../../handovers/PHASE4-MERCHANT-ACCEPTANCE.md). |
| Phase 5 catalog and commerce evaluation | Merged #118; [fixtures and reproduction](../../handovers/PHASE5-MERCHANT-EVALUATION.md), [measured results](../../handovers/PHASE5-MERCHANT-RESULTS.json). |
| Phase 7 Merchant release preparation | This scoped branch, with [live demo runbook](DEMO.md), [audit](AUDIT.md) and [architecture](SUBSYSTEM.md). |

In the presentation, Garrah can demonstrate the listing, reservation and collection on the same synthetic order. Explain why a settlement retry neither repeats the stock decrement nor reopens the pickup place. Point to the counter evidence rather than presenting test output alone as human sign-off.

## AI-use disclosure

Codex assisted Garrah with source review, isolated test execution, screenshot preparation and drafting these materials. The commands, baseline and observed results are recorded in the audit. Garrah is responsible for reviewing the report content and explaining his contribution. The final presentation, academic submission and release remain with the human team.
