# ADM-003 handover: order counts and checkout retest

- **Issue:** [#39](https://github.com/Moayed8728/Platera/issues/39); findings for [#34](https://github.com/Moayed8728/Platera/issues/34) and [#41](https://github.com/Moayed8728/Platera/issues/41). Owner: Omar Elnamla. Prepared on 25 December 2026 with AI assistance (Claude Code).
- **Branch:** `feature/administration-ADM-003-statistics`, from `main` `79403b8`.
- **Coverage:** partial for #39. The code Omar Elnamla can write alone is finished; reviews and teammates' items remain.

## Delivered

- `GET /api/v1/admin/statistics`, as already defined in the contract, with **Orders placed** and **Orders collected** in the admin Overview tab. See the [administration module](../modules/administration.md#implemented-in-adm-003-order-counts).
- Cart, checkout and order routes require the `CUSTOMER` role in the security configuration, not only in the controller.
- A proposed retention rule for orders and checkout receipts, which the V11 handover asked for ([ADR 0004](../decisions/0004-administration-security-and-privacy.md), decision 7). Omar Elnamla confirms it.

There is no migration or dependency change. **Moayed reviews** `business-draft.openapi.yaml` (status and two descriptions; no shape change) and `API_CONTRACTS.md`.

## For Omar Qaid: two checkout bugs are on `main`

Both were reproduced on `79403b8` through HTTP with Garrah's real reservation writer. They were reported before the merge in the [hardening handover](ADM-003-HARDENING.md#review-of-qaids-checkout-branch-25ee0d8).

| Case | On `main` | With the patch |
|---|---|---|
| An administrator disables a customer whose checkout is waiting | `201`, and the order is placed | `401`, no order, no stock held |
| The customer starts a new checkout while another is being placed | PostgreSQL deadlock; the checkout fails with `503` | Both succeed |

This patch to `MarketplaceCheckoutService.lockCustomer` fixes both. It passed the two cases above and the 14 existing checkout tests, but it is **not applied**, because the file is Qaid's:

```diff
@@ -288,9 +288,11 @@ public class MarketplaceCheckoutService {
     }
 
     private void lockCustomer(UUID customerId) {
-        if (jdbc.query("SELECT id FROM app_user WHERE id = ? FOR UPDATE",
-                (rs, row) -> rs.getObject(1, UUID.class), customerId).isEmpty()) {
-            throw notFound("CUSTOMER_NOT_FOUND", "Customer was not found.");
+        // The account may have been disabled while this request waited. NO KEY: foreign keys to app_user must not wait.
+        if (jdbc.query("""
+                SELECT id FROM app_user WHERE id = ? AND status = 'ACTIVE' AND role = 'CUSTOMER' FOR NO KEY UPDATE
+                """, (rs, row) -> rs.getObject(1, UUID.class), customerId).isEmpty()) {
+            throw new MarketplaceProblem(HttpStatus.UNAUTHORIZED, "UNAUTHENTICATED", "Sign in to continue.");
         }
     }
 
```

`cancelOrder` uses the same method, so a cancellation that is waiting while the account is disabled would also get `401`. Already disabled customers cannot cancel today either.

## For Qaid and Garrah: account link

Neither home links to `AccountScreen` yet, so customers and merchants cannot change their name or password in the app. The code is in the [hardening handover](ADM-003-HARDENING.md#for-omar-qaid-and-garrah-thabit-account-link). Garrah's place is now next to **Sign out** in `features/merchant/presentation/merchant_home.dart`. Pending merchants still see `RoleHome` in `core/routing/app_router.dart`, which needs the link too.

## Checks

Windows 11, JDK 21.0.13, PostgreSQL 17.10, Flutter 3.47.9. `main` at `79403b8` was run first, unchanged: 211 backend, 85 Flutter and 250 Python tests passed.

| Check on this branch | Result |
|---|---|
| `./mvnw -B -ntp clean verify` with the CI database and cognitive service | **214 run, 0 failures, 0 skipped** |
| `dart format`, `flutter analyze`, `flutter test` | Clean; all 87 passed |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |
| Isolated Compose stack: `smoke_stack.py --exercise-failure`, `validate_browse_contract.py` | Passed |
| Live: `/admin/statistics` | Administrator `200`, customer and merchant `403`, signed out `401` |

The backend test makes real orders in two stores through the API: placed, cancelled, ready and collected. The live stack had no orders, so both counts were 0 there.

Not run: remote CI, and browser or Android checks of the two new tiles (widget tests only).

## Remaining for #39

- **Independent human:** security review of PRs #68–#70, #72 and this branch. Omar Elnamla wrote them and cannot be the reviewer.
- **Moayed:** accept the [provisioning procedure](../modules/administration.md#administrator-provisioning); review ADR 0004 decision 7 with Qaid; decide whether to add `ordersCancelled` and savings.
- **Qaid:** the checkout patch. **Qaid and Garrah:** the account links.

**Rollback:** revert the branch. No data changes.
