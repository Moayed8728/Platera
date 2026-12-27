# ADR 0004 — Administration security, provisioning and V3 privacy

Status: proposed by Omar Elnamla under ADM-003 ([#39](https://github.com/Moayed8728/Platera/issues/39)). Decisions 1–5 are implemented and merged; their independent human security review is not recorded. Decision 6 is a process that still needs the project owner's acceptance, and decision 7 a review by Moayed and Omar Qaid. Moayed reviews the endpoint additions listed in [API contracts](../API_CONTRACTS.md).

## 1. Sign-in throttling (implemented)

**Decision.** After 5 wrong passwords for one normalised email within 15 minutes, that email is refused for 15 minutes with `429 TOO_MANY_ATTEMPTS` and a `Retry-After` header (seconds). The attempt is counted before the password is compared, in one step, so requests that arrive together cannot pass the limit (changed on 28 December 2026: before, 14 of 64 parallel guesses were compared). An attempt that the database could not answer is taken back. Unknown emails are throttled in the same way, so a lockout does not reveal whether an account exists. A correct password clears the count. A disabled account with the correct password still gets `403 ACCOUNT_DISABLED` and does not count as a failure. Limits are set under `platera.security.login-throttle` (`max-failures`, `window`, `lockout`, `max-tracked-keys`).

**Storage.** In memory, per application instance. Keys are SHA-256 hashes of `sign-in:<email>` or `password-change:<account id>`. Emails are not kept in plain form and are not logged. At most 10 000 keys are tracked. When the table is full, expired entries are removed first. If it is still full, the unlocked key with the fewest attempts makes room, so filling the table cannot switch the limit off. Locked keys stay locked. Only when every tracked key is locked are new keys not tracked (fail open), and one warning without personal data is logged.

**Accepted limits.**
- Restarting the service, or running more than one instance, resets or splits the counts. The MVP runs one backend instance.
- Anyone can lock out a known email for 15 minutes by sending wrong passwords. The lockout is short, and the alternative (per-IP limits) is unreliable behind mobile carrier NAT and proxies.
- There is no per-IP or global limit, and registration has none at all: 60 accounts in under a second were accepted. A deployment beyond the course demo should add one at the gateway or reverse proxy.

**Rejected.** A database-backed counter (needs a migration and adds write load to sign-in); permanent lockout (a denial-of-service on real users); CAPTCHA (an external service, out of MVP scope).

## 1a. Limits on every request (implemented on 28 December 2026)

- **Size.** A body over 64 KiB is refused with `413 REQUEST_TOO_LARGE` before it is parsed, signed in or not. Photo recognition keeps the 5 MiB of its contract. A body sent in chunks is cut off at the same size.
- **Passwords are hashed without a database connection.** A password change used to hold a row lock and a connection while hashing. One customer sending many changes at once took all ten connections, and 22 of 40 requests of other users failed. The change is now one statement that succeeds only while the account is active and still has the password that was checked.
- **Outages.** When the database cannot be reached, administration routes and the token check answer `503 SERVICE_UNAVAILABLE`. Other database errors stay `500`, because they are defects.

Measurements: [reliability.json](../evaluation/phase6/reliability.json).

## 2. Self-service password change (implemented)

`POST /api/v1/users/me/password` takes `currentPassword` and `newPassword`. It applies the same 10-character minimum and 72-byte maximum as registration, and rejects a new password equal to the current one. A wrong current password returns `400 CURRENT_PASSWORD_INCORRECT` (not 401, so the Flutter client does not sign the user out). Wrong current passwords are throttled per account, which limits guessing with a stolen access token. The body has no role, status or approval field; any extra JSON properties are ignored.

A successful change revokes every access token of the account; see decision 5.

## 3. Admin account directory (implemented, read-only)

`GET /api/v1/admin/users` (filters: `role`, `status`, `q` for part of the email; page size up to 100) and `GET /api/v1/admin/users/{userId}`. Responses carry id, email, role, status, merchant approval, creation time, the last merchant decision and `hasPassword`. They never carry password hashes or tokens. Email is shown because administrators already see it for merchant approval and need it to identify an account. `%` and `_` in `q` are matched literally.

## 4. Audited account enable/disable (implemented with V7)

**Implemented** on 25 December 2026 under the accepted CORE-005 decisions D01 and D03. All administrator rows are locked, not only the target, because a target-only lock would let two administrators disable each other. Behaviour is in the [administration module](../modules/administration.md#implemented-in-adm-003-account-enabledisable-token-revocation). The original proposal follows.

The handbook asks for activating and deactivating accounts. The `app_user.status` column already allows `DISABLED`, and disabling takes effect on existing tokens because the account is reloaded on every request. It is **not implemented**, because every administrator change must write an audit row in the same transaction. The V6 `admin_audit_event` CHECK constraints only allow `MERCHANT_*` and `LISTING_*` actions, with `subject_type` `MERCHANT` or `LISTING`.

Proposed migration, to be allocated by Moayed:

- Extend `action` with `ACCOUNT_DISABLED` and `ACCOUNT_ENABLED`, and `subject_type` with `ACCOUNT`. Keep the subject/action pairing check.
- `PATCH /api/v1/admin/users/{userId}/status` with body `{"status":"ACTIVE"|"DISABLED","reason":"..."}` (reason 1–500 characters). It locks the row, returns `409 STATUS_UNCHANGED` when nothing changes, and refuses `409 SELF_CHANGE` for the caller's own account and `409 LAST_ADMIN` when it would leave no active administrator.
- The Flutter Accounts tab gains Disable/Enable actions that ask for a reason, as the Stores and Listings tabs do.

## 5. Revoke tokens on password change and disable (implemented with V7)

**Implemented** on 25 December 2026 under CORE-005 decision D02, with an increasing `token_version` instead of the timestamp proposed below. A version has no clock-skew window and never revives an old token. The original proposal follows.

Add `app_user.credentials_changed_at timestamptz`. Set it when the password changes or an administrator disables the account. `AccountJwtAuthenticationConverter` rejects tokens whose `iat` is earlier than this value, allowing the existing 30-second clock skew. Optional; without it the gap in decision 2 remains.

## 6. Privileged account provisioning (decision; no code)

There is no public way to create an administrator: registration always creates a customer or a pending merchant, and any role in the request is ignored. The only administrator outside tests is the `dev`-profile demo account `admin@example.invalid`, which is never loaded outside `dev`. For any shared or deployed environment:

- The new administrator signs up in the app as a customer with a password only they know. The project owner then promotes that account with one reviewed SQL statement; see the [procedure](../modules/administration.md#administrator-provisioning). This replaces the first version of this decision, in which the owner inserted a BCrypt hash: now nobody handles another person's password or hash.
- Each provisioning or removal of an administrator is recorded in the handover or release notes: who, when, why. No credentials are recorded.
- No HTTP endpoint for creating administrators is added in Phase 3. An in-app "promote to admin" needs its own ADR, an audit action and two-person review.

## 7. V3 privacy: consent, retention and images (decision for review)

These apply to the V3 features owned by Moayed (algorithms, Java cognitive persistence) and Omar Qaid (customer screens). Elnamla reviews them for privacy. They are review criteria; they do not implement anything.

- **Pantry (V3-10).** Pantry entries are personal data. Java returns only the caller's own entries; other users' entry IDs answer `404`, as the contract already states. Administrators get no pantry endpoint; aggregate reports only, with no per-user rows. Deleting an account deletes its pantry.
- **Adaptive preferences (V3-11).** Off until the user opts in, and the default is off. One control turns adaptation off and deletes the learned state (reset). The stored state is per user, holds no free-text input, and is never shown to administrators. Evaluation uses synthetic or consented, labelled feedback, marked as such.
- **Images (V3-03, CNN).** Recognition does not store the image by default. If the server needs the image, it handles it in memory and deletes it once the response is produced. Only the confirmed ingredient, quantity and a recognition id are kept. Raw user images are never used for training or evaluation, never committed and never logged. Evaluation datasets use licensed or synthetic images with recorded provenance (EVAL-002).
- **Retention.** Audit rows are kept for the life of the project and are append-only. Throttle state lives in memory only. Recommendation and feedback history: keep the minimum the feature needs and state a retention period in the CORE-005 persistence decision before any table is created.
- **Orders and checkout receipts (proposed for V10 and V11; Omar Elnamla to confirm).** Orders, their lines, their checkout intent, stock reservations and pickup bookings are kept for the life of the project: they are the record of a purchase, and the intent stops the same checkout from being ordered twice. A `checkout_receipt` may be deleted once its 30-day `expires_at` has passed (CORE-005 D21). A checkout intent that expired without an order may be deleted after the same 30 days. Nothing deletes these rows yet; a cleanup job belongs to Marketplace. Deleting an account that has orders needs its own decision, because the orders refer to it. Until then an account is disabled, not deleted.
- **Logs.** Never log passwords, tokens, raw natural-language requests that may contain personal details, or images. Log identifiers and outcome codes instead. PostgreSQL error details quote row values, so the backend turns them off (`logServerErrorDetail: false`). PostgreSQL still writes them to its own server log, which needs the same access control as the database.

Before a V3 table or endpoint that stores per-user cognitive data is merged, its PR states how it meets these points, and Elnamla reviews it.
