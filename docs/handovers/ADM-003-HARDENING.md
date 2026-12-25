# ADM-003 handover: verification, hardening and checkout security review

- **Issue:** [#39](https://github.com/Moayed8728/Platera/issues/39), with [#47](https://github.com/Moayed8728/Platera/issues/47) contract status. Owner: Omar Elnamla. Prepared on 25 December 2026 with AI assistance (Claude Code).
- **Branch:** `feature/administration-ADM-003-hardening`, from `main` `af10dee`.
- **Coverage:** partial for #39.

## State found on `main`

PRs #68, #69 and #70 are merged and their CI passed. GitHub shows **no review** on any of them, or on #71. Issue #39 is closed, but its acceptance list requires an independent human review and none is recorded.

| Requirement | Evidence |
|---|---|
| Status change and audit row are atomic | `statusStaysWhenTheAuditRowCannotBeWritten` |
| Concurrent administrators leave one active | `administratorsCannotDisableEachOtherAtOnce` |
| Disable and password change end old sessions; enabling never revives them | `disableAndEnableAreAuditedAndNeverReviveOldTokens`, `passwordChangeRevokesEveryExistingToken`; new: `aWaitingPasswordChangeCannotUndoADisable` |
| Profile changes affect only the caller and refuse privileged fields | `ProfileIntegrationTest` |
| No private content in logs or errors | Checked by hand before; new: `LogPrivacyIntegrationTest` |
| Approval, moderation, authorization | `MerchantApprovalIntegrationTest`, `AdminReviewIntegrationTest`, `AuthenticationIntegrationTest` |

## Defects found and fixed

1. Two simultaneous sign-ups with one email wrote that email to the application log.
2. A NUL in a merchant or listing decision reason, or in the account search, caused a server error instead of `400`.
3. A very large page number on the merchant list caused a server error.
4. Half of a surrogate pair in a reason was stored as `?` in the permanent audit log.

Each was reproduced on `main` before the fix. Details are in the [administration module](../modules/administration.md#implemented-in-adm-003-input-and-log-hardening).

Also changed: a tested [provisioning procedure](../modules/administration.md#administrator-provisioning), and stale "not merged" and "pending" notes for V7–V9. The default-deny test no longer uses `/api/v1/orders`, which Qaid's branch opens.

**Shared files for Moayed to review:** `application.yml` (one driver setting; it applies to every module), `DATABASE.md` and `API_CONTRACTS.md` (status only), and `business-draft.openapi.yaml` (two reason patterns, the same as the accepted `AccountStatusChange`). There is no migration, dependency, route or Flutter change.

## Checks

Windows 11, JDK 21.0.13, PostgreSQL 17.10, Flutter 3.47.9.

| Check | Result |
|---|---|
| `./mvnw -B -ntp clean verify` with the CI database and cognitive service | **177 run, 0 failures, 0 skipped** |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |
| `dart format`, `flutter analyze`, `flutter test` | Clean; all 73 passed (no Flutter file changed) |
| Isolated Compose stack, `smoke_stack.py --exercise-failure` | Passed |
| Live, on that stack: 8 simultaneous sign-ups with one email | One `201`, seven `409`; the backend log had no email, password or token |
| Live: the provisioning SQL in `psql` | `UPDATE 1`; the account then signed in as `ADMIN` |

Not run: remote CI, browser and Android checks (nothing in the app changed).

## Review of Qaid's checkout branch (`25ee0d8`)

AI-assisted notes for Omar Elnamla, who owns the security configuration. **This is not an approval.** The branch was merged with `main` `af10dee` in a scratch copy and run against PostgreSQL 17 with a stand-in reservation writer. Nothing was pushed to Qaid's branch.

**Fix before merging**

1. **A disabled customer can still place an order.** A checkout that was waiting while an administrator disabled the account then succeeded with `201`. `lockCustomer` locks the row but does not look at it. Require `status = 'ACTIVE' AND role = 'CUSTOMER'` in that query and answer `401` otherwise. Decide separately whether cancelling should stay possible.
2. **Creating an intent and checking out at the same time deadlocks.** Checkout locks the account and then the cart. `createIntent` locks the cart, and its insert then needs the account row for the foreign key. PostgreSQL stops one of them, and the customer sees `503 CATALOG_UNAVAILABLE`. Use `FOR NO KEY UPDATE` in `lockCustomer`, or lock the account first in both, which is the order in the commerce contract.
3. **`AuthenticationIntegrationTest` fails after merging.** Add `"10"` to its migration list. The `/api/v1/orders` failure is fixed by this branch.

**Suggested:** use `hasRole("CUSTOMER")` for the three route patterns in `SecurityConfiguration`. The controller already refuses other roles, but a future endpoint under `/orders` could forget to.

**Worked as intended:** `401` when signed out; `403` for an administrator and a merchant; `404` for another customer's intent, order and cancellation; `Idempotency-Key` allowed by CORS only on checkout; unknown origins refused; `PATCH /api/v1/users/me` still works after the merge.

## For Omar Qaid and Garrah Thabit: account link

One button is enough; no route is needed. The screen covers the name and the password, and signs the user out after a password change.

```dart
import '../../administration/presentation/account_screen.dart'; // adjust the path

IconButton(
  onPressed: () => AccountScreen.open(context),
  icon: const Icon(Icons.account_circle_outlined),
  tooltip: 'Your account',
),
```

- **Qaid:** next to the **Sign out** button in `features/marketplace/presentation/marketplace_screens.dart`.
- **Garrah:** in the app bar of the merchant home. Today that is `RoleHome` in `core/routing/app_router.dart`, which Qaid coordinates, so agree who makes the edit. Pending merchants need the link too.
- **Test:** tap the button and expect `find.byType(AccountScreen)`.

## Remaining for #39

- **Independent human:** security review of PRs #68–#70 and this branch. Omar Elnamla wrote them and cannot be the reviewer.
- **Moayed:** accept the provisioning procedure and answer the [order figure questions](../modules/administration.md#order-figures-ready-to-build-after-v10).
- **Moayed and Qaid:** review the V3 privacy decision (ADR 0004, decision 7).
- **Qaid and Garrah:** the two account links.
- **Order figures:** after V10 is merged, and V11 for collected orders.

**Rollback:** revert the branch. No data changes.
