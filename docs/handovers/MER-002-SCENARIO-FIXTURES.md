# MER-002 simulated merchant scenario fixtures (Task L)

Responsible human: Garrah Thabit (GitHub `GARRAH-10`). Related: MER-002 #35, COG-010 (Garrah supplies change fixtures), CORE-005 #47. Claude Code assisted; Garrah reviews and discloses.

## Branch

`feature/merchant-MER-002-scenario-fixtures` starts from `feature/merchant-MER-002-owned-catalog`, because it uses the owned listing update service. It doesn't depend on V10 or V11 and can merge right after owned-catalog.

## Delivered

- **`backend/src/test/resources/merchant/scenarios/merchant-scenarios.v1.json`**: three scenarios built one after another on one simulated store, with a fixed reference time of `2030-01-15T00:00:00Z`.
  - `baseline`:
    - Package units G, ML and EACH.
    - Two chicken pack sizes (500 g and 1 kg) at different prices and discounts, so there's an alternative.
    - "Chicken-flavour instant noodles" with **no** ingredient mapping, a misleading name left unknown rather than guessed.
    - Milk with no knowledge entry, also unknown.
    - One listing with limited stock that is partly reserved.
    - Excluded: one listing out of stock, one expired a day before the reference time, one hidden by moderation, and one the merchant deactivated.
  - `price_change`: L1's sale price rises from 9.60 to 11.20 after a plan was drafted. Use it for stale-plan revalidation and repair.
  - `stock_change`: L2 is recounted from 3 to 1. L5 is restocked from 2 to 4 with 2 still reserved, so it becomes purchasable again.
- Each scenario records:
  - `snapshotListings`: exactly what `CatalogSnapshotAssembler` sends to Python (`CognitiveSnapshot.Offer`, the same shape as `ai-service/tests/fixtures/phase2_snapshot.json` listings), limited to the scenario store.
  - `merchantView`: every listing in the store, with original and sale price, on hand, reserved and Merchant's `eligibility`, which shows why an item was left out.
- **`MerchantScenarioFixturesTest`** builds the scenarios in embedded PostgreSQL. It applies the changes through the real `MerchantListingService` and reads them back through the production snapshot assembler, then compares the result with the committed file. The fixture therefore reflects real Merchant behaviour, and the test fails if that behaviour changes. The test runs in one transaction that is rolled back, so other test suites never see the scenario store. To regenerate after an intended change, run `-Dplatera.writeMerchantScenarios=true` and review the diff.

## Rules followed

- Everything is labelled simulated (`"simulated": true`, a notice, `example.invalid` email, a "Simulated Scenario Grocer" store). There are no real stores, prices or people.
- These are development and repair-test fixtures, **not held-out evaluation data**. They contain no AI labels or expected recommendations. Existing evaluation sets (`docs/evaluation/`, `ai-service/tests/fixtures/`) are untouched.
- No second catalog API and no new snapshot shape: the fixture *is* the production snapshot output. Ingredient IDs are the three seeded knowledge entries. Unmapped products keep `ingredientId: null`.

## Tasks I and J (catalog for the AI) — current state

- The AI receives only `AVAILABLE` listings: active store, product and listing, approved and active merchant, visible moderation, not expired, with stock. Each comes with current sale price, available packages, package size and unit, expiry and ingredient ID, read in one repeatable-read transaction at a stated reference time. Merchant stays the authority. Checkout rechecks price, stock and pickup under lock (V11 reservations branch), so a stale recommendation can never buy at an old price.
- Price and stock changes appear in the next snapshot (shown by `price_change` and `stock_change`). Package sizes and units are exact decimals, which supports multi-day totals. Different pack sizes of the same ingredient act as alternatives for what-if reasoning.
- Not done (Phase 4 or Moayed): repair and what-if algorithms, consuming these fixtures in `ai-service`, and any new snapshot fields such as original price or freshness metadata. Those would change the shared contract, which Moayed coordinates.

## Concurrent purchasing

Concurrency is tested on the reservations branch (`MerchantCheckoutIntegrationTest`), not in this file. Ten buyers for 3 packages produced exactly 3 orders, and eight buyers for a 2-place pickup window got exactly 2. It needs Qaid's V10 orders, which this branch deliberately doesn't depend on.

## Checks

From `backend/`, Java 21, embedded PostgreSQL:

- `./mvnw -B -ntp -Dtest=MerchantScenarioFixturesTest test`: 1 run, 0 failures (compare mode).
- `./mvnw -B -ntp clean verify`: **BUILD SUCCESS, 197 run, 0 failures, 7 skipped** (the usual external-service skips).

## Next consumer action

Moayed (COG-010) can copy or load `merchant-scenarios.v1.json` for repair tests. Elnamla decides whether any scenario becomes an independent evaluation example; if so, the labels should be written separately by the evaluator, not added to this file.
