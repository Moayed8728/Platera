# Database

Java owns PostgreSQL. The initial Flyway migration creates shared identity, a merchant catalog and recipe knowledge. No authentication secrets or business transactions are seeded.

| Table | Owner | Keys and invariants |
|---|---|---|
| app_user | Administration | UUID PK, normalised unique email, customer/merchant/admin role, creation timestamp. V4 adds nullable `password_hash` (no hash means no sign-in) and `status` ACTIVE/DISABLED. V5 adds `merchant_approval` PENDING/APPROVED/REJECTED (merchants only) with the decision reason, time and deciding admin, plus a partial index on pending merchants. V6 adds `listing.moderation_status` VISIBLE/HIDDEN |
| admin_audit_event | Administration | V6. Append-only log of administrator decisions: actor, action, subject type and id, reason (1–500), time. A trigger rejects UPDATE and DELETE |
| store | Merchant | UUID PK, merchant FK, index by merchant, name and city |
| ingredient | Cognitive | UUID PK, lowercase unique canonical name |
| product | Merchant | UUID PK, indexed optional ingredient FK, positive package quantity and unit, whole EACH packages |
| listing | Merchant | UUID PK, store and product FKs, unique store/product/expiry, positive discounted price below original, active store/expiry index |
| inventory | Merchant | Listing PK/FK, nonnegative on-hand and reserved packages, reserved at most on-hand |
| recipe | Cognitive | UUID PK, base servings, preparation time and provenance |
| recipe_ingredient | Cognitive | Composite recipe/ingredient PK and FKs, positive quantity, reverse ingredient index |

Restrictive foreign keys preserve referenced records and support eventual archival. Administration must verify the store owner is an approved merchant. Catalog availability is active plus unexpired plus positive `on_hand - reserved`. Use UTC timestamps for storage and display pickup times in `Asia/Kuala_Lumpur`. Values are decimal or integer. Money uses Java `BigDecimal`, PostgreSQL `numeric(12,2)`, currency MYR and decimal text on JSON. Quantities use grams, millilitres or count. Convert within one unit family with documented factors. Mass-to-volume conversions require an explicit ingredient-specific basis. When scaling recipes, round packages up to whole counts. Fractional recipe counts may scale to whole purchase units.

**Next migrations.** Administration owns credentials, approval and audit data. Marketplace owns cart, order, order-line price snapshots and checkout idempotency. Merchant owns pickup slot capacity and inventory state. Cognitive owns curated aliases, substitutions and recommendation history subject to retention review. Add these as the relevant task and transaction contract are accepted.

**Proposed transaction.** Marketplace creates a single-store order in one transaction. Merchant locks candidate inventory rows in stable ID order or reserves via conditional updates and checks expiry, price, availability and capacity while locked. Persist the order and reservation atomically. Repeated idempotency keys return the existing order for identical requests and conflict otherwise. `PLACED → READY_FOR_PICKUP → COLLECTED`; approved cancellation from `PLACED` releases stock and slot capacity once. Collection decreases on-hand and reserved exactly once. Validate eligibility and ownership server-side. Verify transitions and concurrency with PostgreSQL integration tests in INT-001.

**Migration policy.** Flyway validates migration history and Hibernate schema. Request the next version from the project lead and record it on the issue before writing a migration. Apply versioned migrations in monotonically increasing order. Fix deployed SQL with a new migration. Keep `db/dev/R__synthetic_johor_bahru_catalog.sql` repeatable, idempotent and isolated to the dev profile. Existing seed rows are retained on repeat execution. Use a fresh local volume for an exact fixture reset. Keep dev databases independent from production. The fixture includes two saleable packages with MYR 13.50 combined cost, and a cheaper expired listing to verify expiry filtering. Dates are fixed and simulation evaluation uses an explicit clock.
