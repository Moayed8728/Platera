# ADM-003 handover: account enable/disable and token revocation (V7)

- **Issue:** [#39](https://github.com/Moayed8728/Platera/issues/39) follow-up, under CORE-005 [#47](https://github.com/Moayed8728/Platera/issues/47) decisions D01–D03. Owner: Omar Elnamla. Prepared on 25 December 2026 with AI assistance (Claude Code).
- **Branch:** `feature/administration-ADM-003-account-controls`, from `main` `60dca46`.
- **Coverage:** partial for #39. Behaviour is in the [administration module](../modules/administration.md#implemented-in-adm-003-account-enabledisable-token-revocation).

## Changes

- V7 adds `app_user.token_version` and allows `ACCOUNT_DISABLED`/`ACCOUNT_ENABLED` audit rows. V1–V6 are unchanged.
- `PATCH /api/v1/admin/users/{userId}/status`, as in the accepted contract.
- Tokens carry the account's version and are refused when it is old or missing.
- App: disable/enable in the account sheet; sign-out after a password change.
- Shared files: `business-draft.openapi.yaml` (status operation no longer pending, audit actions, password description) and the matching assertion in `ai-service/tests/test_administration_contract_packet.py`. `SecurityConfiguration` is unchanged.

## Checks (Windows 11, JDK 21.0.13, embedded PostgreSQL 17, Flutter 3.47.9)

| Check | Result |
|---|---|
| `./mvnw clean verify` | 161 run, 0 failures, 7 skipped (need an external database) |
| `flutter analyze`, `flutter test` | No issues; all 69 passed |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |

Covered by tests: V6→V7 upgrade with existing audit rows, repeat migration, constraints and append-only trigger; rollback when the audit row fails; two administrators disabling each other at once; old, missing and wrongly typed versions; no revival after enable; 401/403/404/409 and refused extra fields.

Not run at that point: Docker Compose stack, browser or Android check, remote CI. The live check below followed after the merge.

## Live browser check (25 December 2026)

Branch `feature/administration-ADM-003-live-check`, from `main` `b8ef2ef` (V7 and V8 merged). An isolated Compose stack with synthetic accounts and the web build in headless Edge, at 1280×800 and 390×844. Covers V7 and V8.

**Defect found and fixed.** Disabling or enabling an account succeeded in Java, but the account sheet then showed "Something went wrong. Please try again." `setState` was given a callback that returned a `Future`, which Flutter rejects in debug builds. The widget test did not look for the error; it now does, and it failed before the fix.

After the fix all 18 checks passed, with no browser console errors:

- Disable and enable through the app, no error shown, both reasons in Activity, no disable button on the administrator's own account.
- The customer's old token is refused after disabling and stays refused after enabling. Sign-in is 403 `ACCOUNT_DISABLED` while disabled and works again after enabling.
- A name saved in **Your account** is returned by Java.
- A password change returns to sign-in with a message. The old tokens and old password are refused and the new password works.

`flutter analyze` reported no issues and all 73 Flutter tests passed. Backend and Python code are unchanged, so those suites were not rerun. Android was not checked.

Screenshots: [active account](../evidence/adm003-live-account-active.png), [disabled account](../evidence/adm003-live-account-disabled.png), [Activity](../evidence/adm003-live-account-activity.png), [Your account](../evidence/adm003-live-your-account.png), [signed out](../evidence/adm003-live-signed-out.png).

## For the lead and reviewers

- **Merge before V10** (`feature/marketplace-MKT-002`). Flyway runs in order here, so a database that already has V10 will refuse V7.
- **Everyone is signed out once** when this is deployed.
- **An independent human reviews the security change;** its author is the security owner.
- **Moayed:** review the two shared contract files above.
- **Qaid and Garrah:** a password change now ends the session. `ChangePasswordScreen` handles this, so a link to it is enough.
- **Rollback:** the previous version still runs with the V7 schema until an account decision has been logged; after that its Activity list cannot read the new actions.

Remaining for #39: profile display name (V8, next branch), password links on the customer and merchant homes, order reporting after checkout exists.
