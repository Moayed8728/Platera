# Database

Java owns PostgreSQL. The initial Flyway migration creates shared identity, a merchant catalog and recipe knowledge. No authentication secrets or business transactions are seeded.

| Table | Owner | Keys and invariants |
|---|---|---|
| app_user | Administration | UUID PK, normalised unique email, customer/merchant/admin role, creation timestamp. V4 adds nullable `password_hash` (no hash means no sign-in) and `status` ACTIVE/DISABLED. V5 adds `merchant_approval` PENDING/APPROVED/REJECTED (merchants only) with the decision reason, time and deciding admin, plus a partial index on pending merchants. V6 adds `listing.moderation_status` VISIBLE/HIDDEN. V7 adds `token_version`; V8 adds nullable `display_name` |
| admin_audit_event | Administration | V6, extended by V7 with account decisions. Append-only log of administrator decisions: actor, action, subject type and id, reason (1–500), time. A trigger rejects UPDATE and DELETE |
| store | Merchant | UUID PK, merchant FK, index by merchant, name and city |
| ingredient | Cognitive | UUID PK, lowercase unique canonical name |
| product | Merchant | UUID PK, indexed optional ingredient FK, positive package quantity and unit, whole EACH packages |
| listing | Merchant | UUID PK, store and product FKs, unique store/product/expiry, positive discounted price below original, active store/expiry index |
| inventory | Merchant | Listing PK/FK, nonnegative on-hand and reserved packages, reserved at most on-hand |
| recipe | Cognitive | UUID PK, base servings, preparation time and provenance |
| recipe_ingredient | Cognitive | Composite recipe/ingredient PK and FKs, positive quantity, reverse ingredient index |

Restrictive foreign keys preserve referenced records and support eventual archival. Administration must verify the store owner is an approved merchant. Catalog availability is active plus unexpired plus positive `on_hand - reserved`. Use UTC timestamps for storage and display pickup times in `Asia/Kuala_Lumpur`. Values are decimal or integer. Money uses Java `BigDecimal`, PostgreSQL `numeric(12,2)`, currency MYR and decimal text on JSON. Quantities use grams, millilitres or count. Convert within one unit family with documented factors. Mass-to-volume conversions require an explicit ingredient-specific basis. When scaling recipes, round packages up to whole counts. Fractional recipe counts may scale to whole purchase units.

**Domain schema ownership.** Administration credentials/approval/audit are implemented in V4–V6, Merchant catalog/pickup reads in V1–V2, and Cognitive aliases/substitutions in V3. Future Marketplace schema covers cart, orders, order-line price snapshots and checkout idempotency; Merchant adds reservation/capacity mutation state; Cognitive adds history and V3 entities after retention review. New migrations require accepted task/transaction contracts and allocation below.

**Proposed transaction.** Marketplace creates a single-store order in one transaction. Merchant locks candidate inventory rows in stable ID order or reserves via conditional updates and checks expiry, price, availability and capacity while locked. Persist the order and reservation atomically. Repeated idempotency keys return the existing order for identical requests and conflict otherwise. `PLACED → READY_FOR_PICKUP → COLLECTED`; approved cancellation from `PLACED` releases stock and slot capacity once. Collection decreases on-hand and reserved exactly once. Validate eligibility and ownership server-side. Verify transitions and concurrency with PostgreSQL integration tests in INT-001.

**Migration policy.** Flyway validates migration history and Hibernate schema. Request the next version from the project lead and record it on the issue before writing a migration. Apply versioned migrations in monotonically increasing order. Fix deployed SQL with a new migration. Keep `db/dev/R__synthetic_johor_bahru_catalog.sql` repeatable, idempotent and isolated to the dev profile. Existing seed rows are retained on repeat execution. Use a fresh local volume for an exact fixture reset. Keep dev databases independent from production. The fixture includes two saleable packages with MYR 13.50 combined cost, and a cheaper expired listing to verify expiry filtering. Dates are fixed and simulation evaluation uses an explicit clock.


## Migration coordination and ledger

Moayed is the migration allocator and merge coordinator. Domain owners author reviewed SQL.
Existing versions are immutable. This ledger records accepted reservations, with deployment
status tracked separately for each migration.

| Version | Existing file / domain | Status |
|---|---|---|
| V1 | `identity_catalog_and_recipe_knowledge` / shared | Merged foundation |
| V2 | `merchant_catalog_and_pickup_foundation` / Merchant | Merged |
| V3 | `curated_ingredient_knowledge` / Cognitive | Merged |
| V4 | `administration_credentials` / Administration | Merged |
| V5 | `merchant_approval` / Administration | Merged |
| V6 | `administration_moderation_and_audit` / Administration | Merged |
| V7 | `V7__administration_account_controls_and_token_version.sql` / Omar Elnamla, ADM-003 follow-up under CORE-005 #47 | Approved by allocator and affected owners; account audit actions + token-version support; merged through PR #68 |
| V8 | `V8__administration_profile_display_name.sql` / Omar Elnamla, ADM-003 follow-up under CORE-005 #47 | Approved reservation for nullable `displayName`; agreed display name only; merged through PR #69 |
| V9 | `V9__merchant_owned_products.sql` / Garrah Thabit, MER-002 #35 | Merged through PR #71. Nullable product owner referencing `app_user`; shared rows stay nullable. |
| V10 | `V10__marketplace_cart_checkout_and_orders.sql` / Omar Qaid, MKT-002 #34 | Reserved on lead instruction. Add carts/revisions, intents, order and line snapshots, checkout replay receipts and unique consumed intent. |
| V11 | `V11__merchant_order_reservations_and_pickup_bookings.sql` / Garrah Thabit, MER-002 #35 and INT-001 #41 | Implemented on `feature/merchant-MER-002-reservations` (stacked on V10). Adds `stock_reservation` and `pickup_booking` order receipts, plus append-only `inventory_adjustment` stock history (owner-reported approval, 25 December 2026). |
| V12 | `V12__cognitive_pantry.sql` / Moayed Mohamed, COG-011 #30 | Reservation merged in #104. Implemented on the Phase 4 branch with owner-scoped lots, storage declarations and expiring creation and consumption receipts. |
| V13 | `V13__cognitive_meal_plans.sql` / Moayed Mohamed, COG-011 #30 and COG-010 #29 | Reservation merged in #104. Implemented with private plans, draft allocations, per-listing prices, snapshot grants, confirmation replay and separately reviewed listing storage facts. `cognitive_listing_storage_evidence` is written only by the Merchant storage date operation; Cognitive reads it and removes expired rows. |
| V14 | `V14__cognitive_preferences.sql` / Moayed Mohamed, COG-012 #31 | Reservation merged in #104. Implemented with timestamped consent, learning revisions, reset and withdrawal, and expiring feedback records. |
| V15 | `V15__cognitive_substitution_consent.sql` / Moayed Mohamed, #29 and #30 | Implemented by Omar Qaid on `fix/phase4-limits-and-substitutions` under the temporary Phase 4 closure authorization that Omar Qaid reports. Stores the exact confirmed rule (unit, ratio, condition) per draft, recipe and ingredient, deleted with the draft. The allocator confirms the number in review. V1–V14 did not change. |
| V16 | `V16__administration_conversation_memory.sql` / Omar Elnamla, #43 | **Implemented on `feature/admin-phase6-conversation-storage`, waiting for review.** Four tables and four domains; V1–V15 did not change. Reservation merged in #147. Reserved by Moayed's explicit allocation instruction on 29 December 2026 for memory setting, conversation, proposal and used-key persistence. All fetched published heads were scanned and no V16 or later migration was found. Moayed independently reviews persistence/security; Qaid reviews customer compatibility; Elnamla reviews the Cognitive controller. |
| Next | Unallocated | V17 or later, rescan before allocation. |

See the [accepted implementation handoff](handovers/CORE-005-COORDINATION-PR.md). The latest
inspection of main `fa458de` found only V1–V6 on main and no competing migration file in
published heads. Elnamla owns V7/V8 and their security tests. V9–V11 define the writer boundary
and ordering in the [commerce contract](contracts/COMMERCE.md). Qaid and Garrah can develop
against the reserved versions and existing ports. The lead merges the ledger and obtains
independent schema and provider review before activating writers. If V8 is deferred, the lead
records that decision in the ledger before later versions land, so no earlier file is inserted
into an already migrated environment.

### CORE-005 retention and Phase 4 persistence boundaries

The accepted D12 and D22–D23 policies are constraints on later provider designs.
Phase 3 stores no recommendation or raw request history. Camera bytes and image metadata are
transient, recognition receipts are memory-only for ten minutes, and raw images are excluded
from training, telemetry and backup. Adaptive preference consent defaults off. Reset or opting
out deletes learned state and cancels adaptation. Java owns the proposed pantry, plans, feedback,
receipts, consent and learned-state records. Python receives validated snapshots without identity.

The prototype retention values are 30 days for structured plan/history/feedback events,
90 days since confirmation for inactive pantry entries with user notice, and 24 hours for pantry
mutation receipts. A server-issued expiry/version rejects stale mutation replay after cleanup.
Deleting an account purges personal cognitive records and invalidates caller access. Resolve
active commerce orders before deletion. Prototype terminal orders retain their operational rows
for 30 days and then minimize to non-user aggregates according to the Administration/Commerce
retention implementation. Checkout retains consumed-intent uniqueness through the order's life.
Append-only administrative audit records are separately retained for project life. The contract
does not activate retention jobs or allocate pantry, plan, feedback or commerce migrations.

Allocation protocol: open a schema task with table/FK/transaction owners; allocator checks main/open branches/PRs and merges a tiny ledger reservation naming version, issue, owner, intended file and dependency. Only then write `V<number>__description.sql`. Do not allocate versions independently or use per-developer counters. If two tasks race, neither SQL PR merges until the allocator reconciles the ledger. Gaps are acceptable; a canceled reservation stays recorded and is not recycled. Merge/apply in monotonically increasing order with Flyway out-of-order disabled. A lower pending version blocks higher schema merges; dependent tasks can use approved doubles meanwhile.

Never edit/renumber an applied migration or clear/repair Flyway history to hide a mismatch. A never-applied local draft may be renumbered only by allocator agreement with every consumer. Once applied in a shared environment, fix with a new migration. Future migration PRs must provide duplicate-version, fresh V1→head, previous-main upgrade, repeatability and application schema-validation evidence. Existing CI exercises fresh migrations/repeatability; a dedicated previous-main upgrade gate and committed duplicate-version check have not been added by this documentation task. Use expand/backfill/consumer rollout/contract for incompatible schema changes; do not promise destructive rollback. Record SQL decisions in the task and handover.

## V3 schema proposals

These are conceptual entities/relationships, not approved table names or migrations. Existing `ingredient`, `recipe`, `recipe_ingredient`, aliases/substitution knowledge, `app_user`, catalog/inventory and `pickup_slot` are reused. Inspect existing DTOs and pending order schema before choosing names/FKs.

| Proposed entity | Java domain owner | Relationships / validation / privacy |
|---|---|---|
| Pantry entry and consumption event | Cognitive (Moayed), ADM privacy review | User FK + canonical ingredient FK, positive quantity/unit, optional expiry, confirmation source, optimistic version; consumption decremented once by confirmed idempotent event. No inferred quantity from image |
| Meal plan and daily entries | Cognitive | User FK, plan version, days 2–3, recipe/serving entries and snapshot/reference time. Separate recipe needs, package purchases, pantry allocation and leftovers to prevent double counting |
| Recommendation history and evidence | Cognitive | User/plan links, constraint snapshot, immutable basket/evidence summary, model/rule versions, created/expiry times; not an order. Redact or omit raw request text by default |
| Recommendation feedback | Cognitive, ADM consent review | Own-user recommendation FK, unique event token, accepted/rejected/correction type and minimal structured values. No simulated event presented as customer behavior |
| Preference/learning state | Cognitive | User FK, consent/reset version, model/policy version and bounded parameters; user reset deletes learned state; no effect on identity or hard constraints |
| Model version metadata | Cognitive | Artifact checksum, dataset/split/feature version, training configuration/seed and evaluation link; weights in versioned artifacts, not large SQL blobs |
| Recognition request metadata | Cognitive, ADM privacy | Optional minimal request/model/outcome metadata; transient image bytes, no default image storage or image added to Git/logs |
| Catalog freshness / revalidation | Merchant data; Cognitive plan references | Prefer Java-created bounded snapshot digest/reference time initially; define version semantics before event/outbox tables. Any event writer remains in Java and in its domain transaction |

Suggested dependency order (no version numbers allocated): reviewed contracts/ownership → order/reservation schema agreed by Qaid/Garrah → pantry/model metadata → plans/history/evidence referencing these → feedback/consent state → optional durable catalog-change mechanism if justified. Independent schema changes still merge in allocator order. Use UUID keys, UTC instants, exact decimals and explicit unit constraints throughout; user-scoped indexes and ownership checks are mandatory.

Retention periods, deletion/anonymization behavior, allergy/preference sensitivity and evidence access require Elnamla/Moayed approval in CORE-005 #47 before persistence. Account deletion must not destroy commercial/audit invariants; separate minimal audit metadata from erasable personal learning state. Python never queries these tables. No new table/column/FK is introduced here.

CORE-004 pantry part 1 now has a [draft API/fixture](contracts/pantry-draft.openapi.yaml), accepted as a Phase 2 proposal baseline through owner-reported team review. Detailed retention/deletion/concrete persistence decisions remain CORE-005 #47 prerequisites. Proposed pantry lots retain separate IDs/versions for different expiries; consumption and scoped idempotency receipts must commit atomically with a deduction. Exhausted lots leave active planning, while minimal replay metadata follows a separately approved retention window. These are conceptual relationships/transaction requirements, not approved table names, a reservation of V7 or applied SQL. COG-011 owns implementation only after the full schema/privacy decision and migration allocation.
