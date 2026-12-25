# ADM-003 handover: profile display name (V8)

- **Issue:** [#39](https://github.com/Moayed8728/Platera/issues/39) follow-up, under CORE-005 [#47](https://github.com/Moayed8728/Platera/issues/47) decisions D04–D05. Owner: Omar Elnamla. Prepared on 25 December 2026 with AI assistance (Claude Code).
- **Branch:** `feature/administration-ADM-003-display-name`, stacked on `feature/administration-ADM-003-account-controls` ([V7 handover](ADM-003-ACCOUNT-CONTROLS.md)). Merge V7 first.
- **Coverage:** partial for #39. Behaviour is in the [administration module](../modules/administration.md#implemented-in-adm-003-profile-name).

## Changes

- V8 adds the nullable `app_user.display_name`.
- `PATCH /api/v1/users/me` and an optional `displayName` in `Profile`, as in the accepted contract.
- App: **Your account** screen with the name and the existing password screen. It replaces the key icon in the admin app bar.
- Shared files: `SecurityConfiguration` (one `authenticated()` matcher for the new route), `session.dart` (optional field and refresh after an edit), `fakes.dart`, `business-draft.openapi.yaml` (operation no longer pending) and its assertion in `ai-service/tests`.

## Checks (Windows 11, JDK 21.0.13, embedded PostgreSQL 17, Flutter 3.47.9)

| Check | Result |
|---|---|
| `./mvnw clean verify` | 168 run, 0 failures, 7 skipped (need an external database) |
| `flutter analyze`, `flutter test` | No issues; all 73 passed |
| `uv run --locked pytest -q` in `ai-service` | 250 passed |

Covered by tests: V7→V8 upgrade, set and clear, isolation from other accounts, Unicode length, twelve refused bodies including `role`, `email` and `merchantApproval`, and signed-out and disabled callers.

Not run at that point: Docker Compose stack, browser or Android check, remote CI. The [live browser check](ADM-003-ACCOUNT-CONTROLS.md#live-browser-check-25-december-2026) followed after the merge.

## For the lead and reviewers

- Merge order: V7, V8, then Garrah's V9 and Qaid's V10.
- **Qaid and Garrah:** add a **Your account** link with `AccountScreen.open(context)` to the customer and merchant homes. It covers the name and the password.
- An independent human reviews the route and session change.

Remaining for #39: those two links and order reporting after checkout exists.
