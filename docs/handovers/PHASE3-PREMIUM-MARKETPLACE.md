# Premium marketplace redesign

This update continues the existing marketplace branch. The reference is the approved Barakah audit. PLATERA uses its own artwork, colours, typography and layout. AI assisted with implementation and verification.

- Discover integrates artwork and copy into one compact campaign, with a single scrolling category strip, shorter offer and store cards, and the existing catalogue-wide search and filter sheet.
- The customer profile groups account and order actions under a personal header. Product details use a shorter image and show each alternative batch's own Ringgit price, expiry and available packages.
- Checkout shows a Kuala Lumpur date strip and selectable time rows with readable capacity for the selected date. The client hides slots ending at or after any item expires. The reservation writer enforces the same rule under the pickup and inventory locks.
- Merchant Dashboard prioritizes current offers and operational exceptions, adds shortcuts to working tools and groups secondary counts. The product catalogue has compact rows, category illustrations, search and category filters.
- Admin Overview prioritizes waiting approvals and progressive disclosure of operational counts. Existing account and moderation routes and authorizations are reused.

## Product and batch identity

Java applies search and price/category filters, then groups customer results by store ID and product ID before paging. The chosen eligible listing supplies the card's price and available packages. Ordering mode determines the representative, with earlier expiry and listing ID breaking ties. Different product records and different stores remain distinct. Listing details expose other available batches with their individual terms. Customers can choose another batch and add it through the existing cart route. Each chosen listing remains a separate inventory and order-line ID. The app does not show pooled quantities or automatically allocate across differently priced batches. Pickup compatibility is checked against all chosen batches in checkout; browse availability is current-stock eligibility. Merchant batch records and existing orders were preserved. No migration or model change was added.

## Verified locally

- Flutter analysis and 107 widget tests passed, including two-date pickup retry and exclusion of a slot ending at expiry.
- Java Maven verify reported 219 tests with zero failures and seven external-service skips. All seven passed separately against disposable PostgreSQL and FastAPI. The adapter regression covers grouping before paging and preserving alternate batch terms. Python reported 310 passed and eight skipped.
- Docker smoke and live browse contract checks passed. Live PostgreSQL-backed verification found 28 distinct café products across four stores, seven products in the selected store, and separate Chocolate Milk batch IDs with different prices and expiries. The live 40-merchant, cart, checkout replay, fulfillment and cancellation walkthrough also passed.
- The seeded catalogue retains the verified targets of 40 approved merchant accounts, 40 stores, 280 distinct products and 560 active batch listings. The buyer sees groups rather than the underlying batch count.
- Previous Android captures are archived at `C:/Platera-review/premium/before.zip`. Current captures are in `C:/Platera-review/premium/after` and archived as `C:/Platera-review/premium/after.zip`. The Pixel 7 visual check exposed a long title overflow, which was corrected and then rechecked in the running app.

Run from the repository root with the development environment from the README.

```powershell
docker compose up --build -d
./scripts/Seed-MarketplaceDemo.ps1
uv run --project ai-service --locked python scripts/validate_browse_contract.py
Set-Location mobile
flutter run -d emulator-5554 --dart-define=PLATERA_API_BASE_URL=http://10.0.2.2:8080
```

## Remaining acceptance

The branch delivers the changes above. Geospatial data, genuine distance ordering, additional advanced filters, complete secondary role-screen redesign, individual product/store photography, full device-scenario capture and motion polish remain open. Existing category, search, maximum-price, price and savings/expiry sort behaviour is available. References #36, #41, #43 and #47 are partial coverage. Omar Qaid reviews customer and shared UI, Garrah Thabit reviews batch and merchant behaviour, and Omar Elnamla reviews the administrative presentation. The lead handles the existing PR, Foundation CI, independent review and personal visual acceptance.
