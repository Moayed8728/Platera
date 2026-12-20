# Phase 2 recovery and acceptance record

Current status update, 20 December 2026: PR #17 is merged and #6 is closed; #5/#7 remain open. This record preserves recovery-era decisions/evidence. Current ownership (including Garrah’s return) and gates are in [ownership](MODULE_OWNERSHIP.md) and [Phase 2](PHASE_2.md).

## Decision and scope

Project lead Moayed Mohamed accepted the post-merge audit of PR #16 at `245fee5`: Marketplace FAIL, Phase 2 NOT READY. He authorized corrective implementation across modules on a new branch and a review PR, without reverting PR #16, rewriting history, weakening security or starting Phase 3.

The remote base for recovery is `d2f7ca4`. At recovery start its tree was identical to audited local `245fee5`, although 18 commit identities on each side differed. The original local main and existing worktrees were preserved. This branch starts from remote main; no history repair or force push is part of recovery.

**Resolved scope:** [MKT-001 #5](https://github.com/Moayed8728/Platera/issues/5) requires Marketplace cart and order foundation models, domain invariants, pickup handoff and Cognitive basket receiving contracts in Phase 2, in addition to working browsing and customer navigation. The former browse-only local backlog was incomplete. No requirement is removed to obtain a passing result.

Full transactional checkout, persisted carts, order history, reservation/release/collection writers and concurrency orchestration remain MKT-002, MER-002 and INT-001. NLP, fuzzy matching, ranking and live recommendation operations remain COG-001–003. Phase 2 foundation objects and receiving services are internal Java/read-only operations, not public checkout endpoints. No migration is introduced.

## Ownership and review

The project lead authorized this consolidated corrective branch across modules. Module accountability remains unchanged; affected-owner review is required before merge. Issues #5, #6 and #7 stay open through final acceptance; this PR must reference them without auto-closing keywords.

| Area and files | Responsible owner | Required affected review |
|---|---|---|
| Marketplace Java/domain/controllers/tests and Flutter feature/repository/tests | Omar Qaid (`Oshrjabi`), #5 | Moayed; Omar Elnamla for identity/security behavior |
| Shared `mobile/lib/core/routing/app_router.dart` and route regression tests | Omar Qaid, #5 | Omar Elnamla and Moayed |
| `core/config/SecurityConfiguration.java`, security/CORS tests and existing session/client boundaries | Omar Elnamla (`OmarElnamla`), #6 | Omar Qaid and Moayed |
| `integration/MerchantMarketplaceAdapter.java`, Merchant catalog reads and integration tests | Moayed (`Moayed8728`), #7 | Omar Qaid; Omar Elnamla for approval/moderation |
| Basket fixture/compatibility, shared contracts, time configuration, workflow and final evidence | Moayed, #7 | Both affected owners; no self-approval |

Use one implementation owner per shared file above for subsequent changes. Do not edit the router or security configuration concurrently from different module branches. New corrective work after this consolidated PR should branch from its reviewed result.

## Exact read contracts

`MerchantMarketplaceAdapter` is the production bean implementing Marketplace `CatalogReadPort` and `PickupReadPort`. It calls `MerchantCatalog` only, uses the injected UTC `Clock` and repeatable-read, read-only transactions, and adds no catalog persistence. The old opt-in browse-controller property is retired: the adapter and read controller are registered normally. Database failures become a safe 503 problem.

| Value | Contract |
|---|---|
| IDs | Authoritative UUIDs: listing, store and product stay distinct; ingredient association remains Merchant/Cognitive-owned and may be unknown |
| Package quantity | Positive decimal text, at most three fractional digits from schema; G, ML or EACH; EACH quantities are whole counts |
| Price | MYR; Java BigDecimal/PostgreSQL numeric(12,2); JSON decimal text with exactly two places; no floating-point money |
| Availability | Whole packages: on-hand minus reserved, strictly positive for a saleable browse listing; reading never reserves |
| Expiry | UTC Instant/date-time; must be strictly after the service clock; equality is expired |
| Stores | Active store with ACTIVE, APPROVED MERCHANT owner; a visible store with no eligible listings returns an empty listing page |
| Listing visibility | Store/product/listing active, owner ACTIVE and APPROVED, moderation VISIBLE, inventory present, positive available stock, unexpired |
| Invisible resources | Detail returns the same 404 as an unknown ID; invisible store listing/pickup queries return STORE_NOT_FOUND |

`MerchantCatalog.storeOffers` and `offer` are internal projections that may describe ineligibility. The adapter must filter eligibility, rather than exposing every raw projection. Pickup reads now enforce active/approved ownership too. No admin role substitutes for merchant store ownership.

## Pagination, filtering and sorting

All browse pages are `{items, page, size, total}`. Page is zero-based and nonnegative; size is 1–100, default 20. `total` counts filtered results before slicing. An out-of-range page is empty and retains total; offset arithmetic must not overflow.

- Stores: name ascending, UUID text ascending for ties.
- Listings: default case-insensitive name ascending, UUID ascending; `PRICE_ASC`: discounted price then UUID; `EXPIRY_ASC`: expiry then UUID.
- Search `q`: at most 100 characters; trim and case-insensitive literal substring of product name. It is data, never SQL or instructions.
- `maxPrice`: inclusive, nonnegative two-place Money text. Flutter accepts ordinary decimal entry and normalizes `10`/`10.5` to `10.00`/`10.50`; malformed input shows a field error and does not submit it. Fixtures reject malformed wire values exactly as the live boundary does.
- Pickup pages: future windows with positive remaining capacity, sorted by start then UUID. Full windows are unavailable for selection.

The adapter currently filters/sorts existing Merchant projections in memory. This is adequate for the bounded synthetic prototype dataset; a larger catalog would need equivalent database-side paging without changing these semantics.

## Cart, order and pickup foundations

`CartDraft(customerId, storeId, items)` is immutable and non-persistent. It has 1–100 unique listing lines from exactly one store; each line holds a positive whole package count and an exact positive unit-price snapshot. Totals are derived in decimal arithmetic within Money bounds. Customer identity comes from verified Java identity at any future public boundary, never a recommendation body.

`Order(id, cart, pickupSlotId, status, createdAt)` preserves the cart's immutable owner/store/price snapshot. Allowed transitions are `PLACED -> READY_FOR_PICKUP -> COLLECTED` or `PLACED -> CANCELLED`. Terminal, duplicate and other transitions are rejected. These are pure domain transitions, not proof that a reservation or persisted order exists.

`PickupHandoff.prepare(orderId, cart, slotId)` checks that the chosen Merchant slot belongs to the cart's store, starts in the future, ends after its start and has capacity. It produces the existing `ReservationOperations.Reservation` containing order/store/slot IDs, requestedAt and listing/package/expected-unit-price lines. It never invokes a writer. Later checkout must revalidate prices, stock and capacity atomically in the Java transaction; this advisory handoff is not a booking guarantee.

The public read endpoint `GET /api/v1/stores/{storeId}/pickup-slots` follows the existing draft `PickupPage` shape. No pickup write endpoint is opened by this recovery.

## Cognitive basket receiving contract

Shared schema: `BasketCandidate` in `business-draft.openapi.yaml`. Shared synthetic fixture: [basket-candidate.json](contracts/fixtures/basket-candidate.json).

```json
{
  "storeId": "20000000-0000-4000-8000-000000000002",
  "items": [{"listingId": "50000000-0000-4000-8000-000000000004", "packages": 1}],
  "total": "10.50"
}
```

This is the `storeId`, `items` and `total` projection of the existing Cognitive recommendation shape. `BasketReceiver.receive(customerId, candidate)` rejects empty/oversized/duplicate selections and nonpositive counts; resolves every listing through the authoritative read port; checks one-store membership, current eligibility, expiry and sufficient packages; derives current totals; and rejects changed totals with PRICE_CHANGED. Success returns a CartDraft only. It never writes stock, stores a cart, or calls Python. Flutter's `BasketCandidate` validates and serializes the same shape; Java remains authoritative.

The shared fixture is checked by Java against PostgreSQL, by Flutter against its Cognitive recommendation model, and by Python against the OpenAPI schema. Python's test validates transport only; Python has no commerce/database responsibility. Customer confirmation remains required before any future checkout. No live recommendation endpoint or advanced reasoning is added.

## Navigation, authorization and fixtures

- Register Marketplace routes once under `/customer`, including `stores/:storeId/listings` and `listings/:listingId`. Preserve Administration routes, restored-session redirects and merchant/admin homes. Customer home retains profile/logout. Signed-out users still sign in; API guest-read permission does not implicitly change the app's session UX.
- Guest and valid authenticated callers may GET the four implemented browse resources: stores, store listings, listing detail and pickup pages. Invalid supplied bearer tokens still return 401. Writes, cart/order routes and unknown business routes remain denied by default. Existing admin/approved-merchant protections are retained.
- Development CORS allows only `http://localhost:7357` and `http://127.0.0.1:7357`, explicit GET/POST/PATCH/OPTIONS and Authorization/Content-Type. Cookies/credentialed CORS and wildcard origins remain disabled. CORS is not authorization. Deployment CORS/HTTPS remains a deployment decision.
- Flutter uses the shared Dio Java client by default in debug, profile and release. `--dart-define=PLATERA_MARKETPLACE_FIXTURES=true` explicitly selects synthetic catalog previews in debug only; enabling it outside debug fails. Tests inject fixtures explicitly. No automatic offline fallback silently replaces live stock.

## Error contract

All explicit browse rejections use `application/problem+json` with `type`, `title`, `status`, `detail`, `code`. 400 VALIDATION_FAILED covers invalid UUIDs, page bounds and filters; 404 STORE_NOT_FOUND/LISTING_NOT_FOUND conceals inaccessible resources; 503 CATALOG_UNAVAILABLE conceals database/transaction details. Internal basket/pickup conflicts have stable PRICE_CHANGED, STORE_MISMATCH, LISTING_UNAVAILABLE and PICKUP_UNAVAILABLE codes for future controllers. Existing 401/403 authentication problems remain intact. Raw input, SQL, tokens and exception messages are not echoed.

The health contract remains approved and unchanged. The implemented browse subset follows the checked-in business draft, plus the explicit basket schema. This does not approve or activate every draft business endpoint. Omar Qaid and Omar Elnamla must review the affected contracts/security/navigation before merge.

## Audit finding disposition and acceptance gate

| Audit finding | Recovery evidence required |
|---|---|
| H1 Java test context / M2 missing security coverage | Real security MVC configuration; no disabled filters; all controller/security tests pass |
| H2 obsolete Flutter session API | Supported session/token/profile fakes; full analyzer and test suite pass |
| H3 routing / L1 stale docs | App-level customer navigation, deep links, profile/logout and role regression tests; corrected docs |
| H4 missing foundations | Cart/order invariants and read-only pickup/basket contracts and tests above |
| M1 missing adapter | Full-context PostgreSQL/live HTTP browse tests, no opt-in startup failure |
| M3 problem responses | MVC and live OpenAPI validation of success/error shapes |
| M4 filtering/sorting | Exact-money normalization, filter-before-page and deterministic tie tests |
| M5 implicit fixtures | Live repository default; explicit debug fixture switch; transport tests |
| M6 development CORS | Allowed preflight, rejected origins/headers, real login/profile and denied cross-role access |
| L2 store first-page limitation | Store pagination UI/repository tests |
| H5 remote governance | Verified CODEOWNERS activated; owner must enable GitHub enforcement separately; settings not changed here |

Run Java 21 `mvnw -B -ntp clean verify` with isolated PostgreSQL 17 and live authenticated FastAPI (`PLATERA_TEST_DB_*`, `PLATERA_TEST_COGNITIVE_*`), ensuring no skipped suites. Run locked Python/OpenAPI tests, Flutter 3.47.9/Dart 3.13.7 lockfile resolution/format/analyze/full tests. Use a separate Compose project and ports for normal/outage/recovery smoke plus `uv --directory ai-service run --locked python ../scripts/validate_browse_contract.py`. The Foundation Compose job also runs live contract/auth/CORS validation.

The original audit verdict remains the historical verdict for PR #16. See the [corrective verification report](PHASE_2_RECOVERY_VERIFICATION.md); do not reuse earlier branch-only counts as evidence for this commit. All four Foundation checks and independent affected-owner review must pass before merge. Final acceptance and issue closure remain with the project lead after review. Phase 3 work is not authorized by a green recovery build.

## Governance and academic follow-up

GitHub main was observed unprotected, with no required checks/effective rules. This branch cannot enforce repository settings through code. The owner must separately authorize/configure required PRs, independent approval, all four Foundation checks, current-base verification, resolved conversations and blocked force pushes/deletion without routine bypass. Do not treat CODEOWNERS alone as an enforced approval gate. No settings changes or merge are performed by this recovery.

AI-use disclosure: OpenAI Codex implemented and verified this recovery under Moayed Mohamed's authorization. Moayed and affected owners are responsible for human review and disclosure in assessed materials. Instructor permission, proposal/stack alignment and course-specific AI policy remain unverified; engineering test results do not resolve those academic approvals.
