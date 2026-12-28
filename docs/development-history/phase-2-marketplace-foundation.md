# Phase 2: Marketplace foundation and the V3 plan

**Dates:** 16–20 December 2026 · **State:** complete, signed off by the project owner · Previous: [Phase 1](phase-1-foundation.md) · [Index](MASTER-INDEX.md) · Next: [Phase 3](phase-3-commerce-and-ai-components.md)

## 1. Objectives

Build the first real slice of each module: accounts, a product catalog, browsing, and a checked data exchange between Java and Python. Then agree the larger "V3" plan, which made PLATERA an AI project supported by a marketplace.

## 2. Implemented features

| Module | Delivered |
|---|---|
| Administration | Sign-up, sign-in, profile, roles; merchant approval; listing moderation; audit log; admin app |
| Merchant | Catalog and pickup-time reading, with rules for price, stock and expiry |
| Marketplace | Store and product browsing, search, price filter, sorting, paging; cart and order objects in memory only |
| Cognitive | Recipe and ingredient knowledge, alternative names, reviewed swaps; a "snapshot" of the catalog sent to Python and checked there |

There was no saved cart, checkout or recommendation yet.

## 3. Technologies and concepts introduced

[JWT](CONCEPTS.md#jwt-and-token-version), password hashing, role checks, [audit log](CONCEPTS.md#audit-log), exact decimal money, [snapshot](CONCEPTS.md#snapshot), [port and adapter](CONCEPTS.md#port-and-adapter), Riverpod, Dio and GoRouter in Flutter.

## 4. Algorithms and architectural decisions

- **Exact money.** Prices are decimal text with two places, never floating-point numbers.
- **An order is a state machine:** `PLACED → READY_FOR_PICKUP → COLLECTED`, or `PLACED → CANCELLED`. Nothing else is allowed.
- **Hidden looks like missing.** An invisible product and an unknown ID give the same 404, so nobody can probe for hidden data.
- **Marketplace defines what it needs to read (a port); Merchant data is connected through an adapter.** The modules stay separate.
- **V3 plan:** request reading, two neural matchers, a photo model, rules, search, fuzzy ranking, repair, what-if, multi-day planning and learning ([architecture](../AI_ARCHITECTURE_V3.md), [requirements](../REQUIREMENTS.md)).

## 5. Relevant source files

- Accounts: [AuthService.java](../../backend/src/main/java/com/platera/administration/auth/AuthService.java), [SecurityConfiguration.java](../../backend/src/main/java/com/platera/core/config/SecurityConfiguration.java), [AuditLog.java](../../backend/src/main/java/com/platera/administration/audit/AuditLog.java)
- Catalog: [MerchantCatalog.java](../../backend/src/main/java/com/platera/merchant/MerchantCatalog.java), [MerchantMarketplaceAdapter.java](../../backend/src/main/java/com/platera/integration/MerchantMarketplaceAdapter.java)
- Browsing: [MarketplaceBrowseController.java](../../backend/src/main/java/com/platera/marketplace/catalog/MarketplaceBrowseController.java), [CartDraft.java](../../backend/src/main/java/com/platera/marketplace/domain/CartDraft.java), [Order.java](../../backend/src/main/java/com/platera/marketplace/domain/Order.java)
- Snapshot: [CatalogSnapshotAssembler.java](../../backend/src/main/java/com/platera/integration/CatalogSnapshotAssembler.java), [snapshot.py](../../ai-service/app/snapshot.py)
- Migrations V2 to V6 in [db/migration](../../backend/src/main/resources/db/migration)

## 6. Dataset and model development

No training. A curated knowledge base (recipes, aliases, one-way swaps) and annotated development sentences were written by hand.

## 7. Training and evaluation results

None. Only functional tests ran.

## 8. Problems and solutions

| Problem | Solution |
|---|---|
| PR [#16](https://github.com/Moayed8728/Platera/pull/16) (browsing) was merged and then **failed an audit**: test setup broken, wrong session interface in Flutter, routes not registered, cart and order models missing, sample data used without saying so | Moayed's recovery PR [#17](https://github.com/Moayed8728/Platera/pull/17) fixed it without reverting or rewriting PR [#16](https://github.com/Moayed8728/Platera/pull/16) ([recovery record](../PHASE_2_RECOVERY.md)) |
| The backlog described browsing only, but the issue also asked for cart and order foundations | The recovery followed the issue; no requirement was dropped |
| Editor warnings and automatic AI credits in commits | PR [#18](https://github.com/Moayed8728/Platera/pull/18); settings now stop automatic credits |
| One commit on `main` carried an AI co-author credit | On 18 December the owner approved **rewriting `main`** to remove it. Files, human authors and dates stayed the same ([record](../handovers/TEAM-EDITOR-CLEANUP.md)) |
| Garrah had been away and Moayed covered Merchant | Garrah was restored as Merchant owner in the V3 reconciliation |

## 9. Failed approaches

- **Merging without an independent check.** PR [#16](https://github.com/Moayed8728/Platera/pull/16) passed into `main` with broken tests and missing parts. The answer was a written acceptance list per finding.
- **Newer Maven plugin defaults** during the Spring Boot upgrade compiled, but silently ran no tests. The older versions were kept, and the build now fails when no test is found.

## 10. Commits, pull requests and issues

PRs [#8](https://github.com/Moayed8728/Platera/pull/8)–[#18](https://github.com/Moayed8728/Platera/pull/18), [#45](https://github.com/Moayed8728/Platera/pull/45), [#46](https://github.com/Moayed8728/Platera/pull/46). Issues [#2](https://github.com/Moayed8728/Platera/issues/2)–[#7](https://github.com/Moayed8728/Platera/issues/7) and [#19](https://github.com/Moayed8728/Platera/issues/19)–[#21](https://github.com/Moayed8728/Platera/issues/21). [Full list](COMMITS-AND-PULL-REQUESTS.md#phase-2).

Because of the rewrite on 18 December, the merge commits GitHub shows for PRs [#1](https://github.com/Moayed8728/Platera/pull/1) and [#8](https://github.com/Moayed8728/Platera/pull/8)–[#17](https://github.com/Moayed8728/Platera/pull/17) are not on today's `main`. The work is, under new commit IDs.

## 11. Team contributions

| Person | Work | Commits |
|---|---|---|
| Moayed Mohamed | Merchant catalog (as acting owner), knowledge, snapshot, recovery, V3 plan | 17 |
| Omar Elnamla | Accounts, approval, moderation, admin app | 5 |
| Omar Qaid | Store and product browsing, paging | 2 |
| Garrah Thabit | No commit in this phase; returned as owner on 20 December | 0 |

## 12. Testing and acceptance evidence

- After the recovery: Java 96, Python 27 and Flutter 38 tests passed, with a real PostgreSQL and Python service ([verification](../PHASE_2_RECOVERY_VERIFICATION.md)).
- The owner signed off Phase 2 on 20 December ([status](../PROJECT_STATUS.md), [handover](../handovers/PHASE2-V3.md)).
- GitHub shows one review for this phase, on PR [#17](https://github.com/Moayed8728/Platera/pull/17), and it was made after the merge.

## 13. Outstanding limitations at the end of the phase

- No saved cart, checkout, reservation or recommendation.
- `main` had no protection rule on GitHub when it was checked, so reviews were not enforced.
- Moayed reported the lecturer's approval of the new technology and AI help. The original message is not in the repository.
