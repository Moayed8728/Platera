# Administration and identity

Omar Elnamla owns registration, login, credentials, JWT validation, role gates, merchant approval and moderation, administrator UI and reporting. Start with [ADM-001](../tasks/README.md#administration). Coordinate security configuration, Flyway and Flutter session changes with the lead. Admin account provisioning, analytics and activity retention need explicit review.

## Implemented in ADM-001 (backend)

| Operation | Behaviour |
|---|---|
| `POST /api/v1/auth/register` | Creates a `CUSTOMER` only; any client-sent role is ignored. Email is trimmed and lowercased. Password 10–72 characters and at most 72 UTF-8 bytes. `201` Profile, `400 VALIDATION_FAILED`/`PASSWORD_TOO_LONG`/`MALFORMED_REQUEST`, `409 EMAIL_UNAVAILABLE` |
| `POST /api/v1/auth/login` | `200` Session with a 15-minute bearer token. `401 INVALID_CREDENTIALS` for an unknown email, wrong password or an account without a password (same answer, comparable timing). `403 ACCOUNT_DISABLED` only after a correct password |
| `GET /api/v1/users/me` | Profile of the signed-in account, role read from the database |
| `/api/v1/admin/**` | Requires `ADMIN` |

**Passwords.** Spring Security delegating encoder; new hashes are BCrypt with a `{bcrypt}` prefix so the algorithm can be upgraded later. Plaintext passwords are never stored, logged or echoed in errors.

**Tokens.** HS256 signed with `PLATERA_JWT_SECRET` (at least 32 bytes; startup fails otherwise). Claims: `iss=platera-api`, `aud=platera-mobile`, `sub=<account UUID>`, `iat`, `exp`, `jti`. The token holds no role or email. Java verifies algorithm, signature, issuer, audience, expiry (30 s clock skew) and a UUID subject, then loads the account on every request: disabled or deleted accounts get `401` immediately, and role changes apply to existing tokens. There is no refresh token; the client signs in again on expiry. Revocation before expiry is by disabling the account.

**Account status.** `app_user.status` is `ACTIVE` or `DISABLED` (migration V4). Accounts with no `password_hash`, such as the synthetic seed merchant, cannot sign in.

## Implemented in ADM-002 (merchant approval)

| Operation | Behaviour |
|---|---|
| `POST /api/v1/auth/register/merchant` | Same rules as customer registration; creates a `MERCHANT` with `merchantApproval: PENDING` |
| `GET /api/v1/admin/merchants?approval=PENDING&page=0&size=20` | Admin only. `MerchantPage`, oldest registration first. `approval` is `PENDING`, `APPROVED` or `REJECTED` |
| `PATCH /api/v1/admin/merchants/{userId}/approval` | Admin only. Body `{"status":"APPROVED"\|"REJECTED","reason":"..."}` (reason 1–500 characters, shown to the merchant and kept for audit). `200` Decision, `404 MERCHANT_NOT_FOUND` if the user is not a merchant, `409 ALREADY_DECIDED` if it is not pending |

Merchant profiles carry `merchantApproval`. `/api/v1/merchant/**` requires the `MERCHANT_APPROVED` authority, which only approved merchants get; pending or rejected merchants receive `403`. Because the account is reloaded on each request, an approval applies to existing tokens at once. The decision row is locked while it is written, so two administrators cannot both decide the same application. Migration V5 adds the approval columns; existing merchants were marked `APPROVED`. Merchants created later by SQL fixtures without an approval value read as `PENDING`.

In Flutter, Create account has an "I want to buy" / "I run a store" choice, and merchant homes show a pending or rejected notice.

**Development accounts.** With the `dev` profile, `db/dev/R__administration_demo_accounts.sql` gives these synthetic accounts the password `platera-demo-2026`: `admin@example.invalid`, `customer@example.invalid`, `merchant@example.invalid` and `market@example.invalid` (approved owners of the two synthetic stores) and `pending.merchant@example.invalid`. They are never loaded outside `dev`.

## Implemented in ADM-002 (moderation, audit, overview, admin app)

| Operation | Behaviour |
|---|---|
| `GET /api/v1/admin/listings?moderation=HIDDEN&page=0&size=20` | Admin only. Listings with product, store, merchant email, price (Money string), expiry, merchant `active` flag and `moderation`; soonest expiry first. Omit `moderation` for all |
| `PATCH /api/v1/admin/listings/{listingId}/moderation` | Admin only. Body `{"status":"VISIBLE"\|"HIDDEN","reason":"..."}`. `200` Decision, `404 LISTING_NOT_FOUND`, `409 MODERATION_UNCHANGED`. The row is locked while it changes |
| `GET /api/v1/admin/audit?page=0&size=20` | Admin only. Decisions newest first: actor, action (`MERCHANT_APPROVED`, `MERCHANT_REJECTED`, `LISTING_HIDDEN`, `LISTING_SHOWN`), subject, reason, time |
| `GET /api/v1/admin/overview` | Admin only. Counts of customers, merchants by approval, admins, disabled accounts and visible/hidden listings. No personal data |

**Catalog visibility (shared with Merchant).** `MerchantCatalog` marks an offer `INACTIVE` unless the listing, store and product are active, the listing is `VISIBLE`, and the owning merchant is `ACTIVE` and `APPROVED`. Public store lists show approved, active merchants only. Merchants control `listing.active`; administrators control `listing.moderation_status`; neither can override the other.

**Audit.** Migration V6 adds `admin_audit_event`. Every merchant decision and moderation change writes one row in the same transaction as the change (the audit write requires an open transaction). A database trigger rejects `UPDATE` and `DELETE`, so rows are append-only. Decisions made before V6 were copied in.

**Admin app.** Admins land on a workspace with four tabs: Overview (counts), Stores (waiting/approved/rejected, approve or reject with a reason), Listings (all/visible/hidden, hide or show with a reason) and Activity (the audit log). Every decision asks for a reason; conflicts such as another admin deciding first are shown as messages.

**Statistics.** Order counts are a separate operation; see [order counts](#implemented-in-adm-003-order-counts).

## Using identity from another module

Read the caller in a controller with `@AuthenticationPrincipal AuthenticatedUser user` (`com.platera.administration.auth`). It holds the account `id`, current `role` and `approvedMerchant`. Enforce ownership of your own resources with `user.id()`; never trust a user or role sent in a request body. Routes are denied by default: add your matcher, for example `.requestMatchers("/api/v1/cart/**").hasRole("CUSTOMER")`, to `core/config/SecurityConfiguration` in your PR for review.

In `@WebMvcTest` slices, annotate the test with `@WebSecurityTestConfiguration` (test sources, `com.platera.core.config`) to load the real security chain with a mocked account repository.

Phase 2 recovery permits guest GET browsing for stores, store listings, listing detail and pickup pages, matching the draft's guest policy. Other business routes remain denied unless explicitly authorized; malformed supplied bearer tokens are still rejected. The customer Flutter home now uses Marketplace routes and retains verified-session redirects and logout. Development CORS permits the two documented port-7357 loopback origins, explicit methods and Authorization/Content-Type without cookies; tests verify preflight does not bypass authentication. Omar Elnamla owns security/session files and reviews the [recovery contract](../PHASE_2_RECOVERY.md) with the affected owners. No public cart/checkout/order or stock writer is added.

## Implemented in ADM-001 (Flutter)

Screens live in `mobile/lib/features/administration/`: **Sign in** (first screen for signed-out users, with a "Create account" button) and **Create account** (email, password with strength meter, confirm password). Registering signs the user straight in. Backend problem codes become field messages, such as "An account with this email already exists".

Shared session changes in `mobile/lib/core/`:

- `session.dart`: `SessionState` is `restoring`, `signedOut` or `signedIn(profile)`. On start the app reads the stored token and asks `GET /users/me`; a `401`/`403` deletes the token, a network failure keeps it. Since Phase 6, a network failure or server error is `unreachable`: the app offers "Try again" and "Use another account" instead of the sign-in form, and unreadable secure storage opens sign-in. A timer signs the user out when the token's `exp` passes. Only the token is stored, in `flutter_secure_storage`.
- `api_client.dart`: an interceptor attaches `Authorization: Bearer` to every request except those marked `skipAuthExtra`, and signs the user out when Java answers `401`.
- `app_router.dart`: signed-out users can open only `/sign-in`, `/create-account` and `/connection`; signed-in users are kept inside their role's home. Role homes show the account and a Sign out button.

## Implemented in ADM-003 (security, accounts, password change)

Decisions and limits are in [ADR 0004](../decisions/0004-administration-security-and-privacy.md). These endpoints await Moayed's contract review and independent human review.

| Operation | Behaviour |
|---|---|
| `POST /api/v1/auth/login` (changed) | After 5 wrong passwords for one email within 15 minutes, that email gets `429 TOO_MANY_ATTEMPTS` with `Retry-After` for 15 minutes, even with the right password. Unknown emails behave the same. A correct password clears the count |
| `POST /api/v1/users/me/password` | Signed-in users. Body `{"currentPassword":"...","newPassword":"..."}`. `204`; `400 CURRENT_PASSWORD_INCORRECT`, `PASSWORD_UNCHANGED`, `PASSWORD_TOO_LONG` or `VALIDATION_FAILED`; `429 TOO_MANY_ATTEMPTS` after 5 wrong current passwords. Role, status and approval cannot be changed. Success revokes every token of the account, including the caller's |
| `GET /api/v1/admin/users?role=&status=&q=&page=0&size=20` | Admin only. `UserPage` of `{id, email, role, status, merchantApproval?, createdAt}`, newest first. `q` matches part of the email, case-insensitively (at most 254 characters; `%` and `_` are literal) |
| `GET /api/v1/admin/users/{userId}` | Admin only. Adds `hasPassword`, `merchantDecisionReason` and `merchantDecidedAt`. `404 USER_NOT_FOUND`. Never returns password hashes or tokens |

Throttle state is in memory per instance and is configured under `platera.security.login-throttle`. Hashed keys only; emails are never logged.

**Added on 28 December 2026, for Moayed to add to the OpenAPI contracts:** `413 REQUEST_TOO_LARGE` on every route with a body (64 KiB, photos 5 MiB), `503 SERVICE_UNAVAILABLE` on administration and account routes, and `429` on recommendation feedback after 30 new events in a minute. See [ADR 0004, 1a](../decisions/0004-administration-security-and-privacy.md).

In Flutter, the admin workspace has an **Accounts** tab (email search, role filter, waiting/rejected/disabled markers) and a key icon that opens **Change password**. `ChangePasswordScreen.open(context)` needs no shared route, so the customer and merchant homes can link to it once their owners agree. Sign-in explains `TOO_MANY_ATTEMPTS`.

## Implemented in ADM-003 (admin app on shared components, overview metrics)

**Lists.** Stores, Listings, Accounts and Activity load 50 rows at a time with **Load more**. Before this, the app showed the first 100 rows and gave no sign that there were more. Rows are keyed by id, so a row that moves to a later page is not shown twice.

**Accounts.** Search uses the shared `SearchFilterField`. **Disabled only** uses the existing `status` filter. Tapping an account opens its details from `GET /api/v1/admin/users/{userId}`.

**Layout.** Windows at least 840 logical pixels wide use a navigation rail; narrower ones keep the bottom bar. Filters wrap, and widget tests cover every tab at 320 pixels wide with 200% text.

**Overview.** `GET /api/v1/admin/overview` has two additional counts:

| Field | Calculation |
|---|---|
| `storesActive` | Size of `MerchantCatalog.activeStores()`: active stores whose owner is `ACTIVE` and `APPROVED` |
| `listingsAvailable` | Size of `MerchantCatalog.availableOffers(now)`: listings a customer can buy now (active, visible, not expired, in stock) |

Both are counted live from Merchant's own rules, not estimated. `listingsVisible` only means that administrators have not hidden the listing; it includes expired and sold-out ones.

## Implemented in ADM-003 (account enable/disable, token revocation)

| Operation | Behaviour |
|---|---|
| `PATCH /api/v1/admin/users/{userId}/status` | Admin only. Body `{"status":"ACTIVE"\|"DISABLED","reason":"..."}` (reason 1–500 characters after trimming; any other field is refused). `200` with the updated account detail; `400`; `404 USER_NOT_FOUND`; `409 SELF_CHANGE`, `STATUS_UNCHANGED` or `LAST_ADMIN` |

**One transaction.** The status, the token version and the audit row (`ACCOUNT_DISABLED` or `ACCOUNT_ENABLED`, subject `ACCOUNT`) are saved together or not at all.

**Administrators.** Every status change locks all administrator rows and the target in id order, then checks again that the caller is still an active administrator. If two administrators disable each other at once, one succeeds and the other gets `401`. An active administrator therefore always remains; `LAST_ADMIN` is a second safeguard that current requests cannot reach.

**Token version.** V7 adds `app_user.token_version`. Tokens carry it as `token_version`, and every request compares it with the database. A password change or a disable increases it, so earlier tokens get `401` at once. Enabling an account does not revive them. Tokens issued before V7 have no version and are refused, so everyone signs in again after this is deployed. A status changed by hand in SQL does not increase the version; also set `token_version = token_version + 1` in that case.

**Merchants.** Disabling a merchant also removes their stores and listings from the catalog, through the existing `MerchantCatalog` rule.

**App.** The account sheet has **Disable account** or **Enable account**, which asks for a reason. It is not offered on the administrator's own account. After a password change the app signs out and asks for the new password.

## Implemented in ADM-003 (profile name)

| Operation | Behaviour |
|---|---|
| `PATCH /api/v1/users/me` | Signed-in users, own profile only. Body `{"displayName":"..."}`; `null` clears it. `200` with the profile. `400` for an empty body, a blank name, more than 80 characters after trimming, a NUL, a value that is not text, or any other field |

V8 adds the nullable `app_user.display_name`. Characters are counted as Unicode code points. `Profile` has `displayName` only when one is set, so older clients keep working. If two devices save a name, the last one wins; the row is locked, so a status or password change at the same time is not lost. Email, role, status and approval cannot be edited. Administrators do not see the name in the account directory.

In Flutter, `AccountScreen.open(context)` shows the email, the name field and **Change password**. The admin app bar links to it; the customer and merchant homes link to it too.

## Implemented in ADM-003 (input and log hardening)

- Reasons for merchant, listing and account decisions refuse a NUL or half of a surrogate pair with `400 VALIDATION_FAILED`. A NUL used to cause a server error, and a broken character was stored as `?` in an audit row that cannot be corrected.
- A NUL in the account search gives `400`. A page far past the end of the merchant list gives an empty page, as the other lists do.
- The PostgreSQL driver no longer adds row values to error messages. When two people signed up with the same email at once, Hibernate wrote that email to the log. `LogPrivacyIntegrationTest` checks that failed and successful requests log no email, password, token or name.

## Administrator provisioning

There is no endpoint that creates an administrator. Outside `dev`, a person does this:

1. The new administrator signs up in the app as a customer, with a work email and their own password. Use a new account with no orders. They tell the project owner the email, never the password.
2. The project owner confirms the person and the email through a second channel, then runs this in `psql` with the email filled in:

   ```sql
   BEGIN;
   UPDATE app_user SET role = 'ADMIN', token_version = token_version + 1
   WHERE email = 'person@example.invalid' AND role = 'CUSTOMER' AND status = 'ACTIVE' AND password_hash IS NOT NULL;
   ```

3. If the answer is `UPDATE 1`, run `COMMIT;`. For anything else run `ROLLBACK;` and check the email, which is stored in lower case.
4. The person signs in again; their earlier session stops working.
5. Record who was promoted, by whom, when and why in the release notes. Do not record credentials. This SQL is not in the app's audit log, so the note is the only record.

**Removal.** Another administrator disables the account in the **Accounts** tab. That is audited and ends its sessions at once.

**No administrator can sign in.** Promote a new account with the same steps. Never enable the `dev` profile outside development: it loads an administrator with a published password.

`AccountStatusIntegrationTest.documentedProvisioningPromotesOneSignedUpCustomer` runs this statement.

## Implemented in ADM-003 (order counts)

| Operation | Behaviour |
|---|---|
| `GET /api/v1/admin/statistics` | Admin only. `{"ordersPlaced": n, "ordersCollected": n}` for the whole platform, counted live from Marketplace's order records. No amounts, customers or stores |

`ordersPlaced` is every order ever placed, **including orders cancelled later**. `ordersCollected` counts orders the merchant marked collected. Garrah's merchant statistics count one store the same way, so the platform figure is the sum of the stores.

In the app, the Overview tab shows **Orders placed** and **Orders collected**. If the counts cannot be loaded, the tab shows an error with **Try again**; it never shows 0 for an unknown figure.

**Not shown:** cancelled orders and customer savings need a contract addition by Moayed (`ordersCancelled`, and savings on collected orders only). Food waste and CO₂ are not shown because no data supports them.

**Customer routes.** `/api/v1/cart`, `/api/v1/checkout/**` and `/api/v1/orders/**` now require the `CUSTOMER` role in `SecurityConfiguration`. Other roles were already refused by the controller; the route rule also covers endpoints added later. Their `403` code is now `FORBIDDEN`, as on every other route, instead of `CUSTOMER_REQUIRED`.

## Prepared for Phase 4 (cognitive access, consent, evaluation)

- **Routes.** `SecurityConfiguration` limits every customer cognitive route in the contracts to customers, before the providers exist. `ContractAccessIntegrationTest` reads the contracts, so a new operation is checked without editing the test. It also checks that public operations need no account.
- **Consent.** `administration/privacy/PersonalizationConsent` holds the rules for consent, withdrawal and reset. `PreferenceStore` (Moayed) applies them, with the tables of migration V14.
- **Acceptance.** `CognitiveAcceptanceIntegrationTest` checks ownership, consent, deletion, replays, ended sessions and missing safety evidence on the live routes. It needs PostgreSQL and the Python service. Results: [acceptance record](../handovers/PHASE4-ACCEPTANCE.md).
- **Private Python service.** `scripts/tests/test_recommendation_privacy.py` starts the service and checks the token, identity fields and logs. CI runs it in the Cognitive job.
- **Rules for providers** are in [ADR 0005](../decisions/0005-phase4-cognitive-access-and-privacy.md), the evaluation tools in [HARNESS.md](../evaluation/HARNESS.md), and the results and open points in the [handover](../handovers/PHASE4-RESPONSIBLE-AI.md).

## Implemented in Phase 6 (conversation memory)

Storage, consent, deletion and access rules for remembered conversations ([contract](../contracts/CONVERSATION_PRIVACY_CONTRACT.md), [handover](../handovers/PHASE6-CONVERSATION-STORAGE.md)). Off unless `CONVERSATION_MEMORY_ENABLED=true`. The controller and the reading of messages are Moayed's.

## Pending

- `ordersCancelled` and customer savings, if Moayed adds them to the contract.
- An independent human security review of ADM-003; none is recorded yet.
- The project owner's acceptance of the [provisioning procedure](#administrator-provisioning).

## V3 delivery boundary

Elnamla also owns independent dataset labelling, logistic/simple image baseline experiment support, CNN held-out evaluation and responsible-AI/privacy verification under Moayed’s common protocol. Share experiment scripts/results through scoped tasks; do not build a second cognitive engine. New pantry/feedback/image APIs require user-isolation, consent/reset and image-retention review. Shared UI consumes Qaid’s design system; Elnamla retains session/security ownership.
