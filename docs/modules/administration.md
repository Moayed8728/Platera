# Administration and identity

Omar Elnamla owns registration, login, credentials, JWT validation, role gates, merchant approval and moderation, administrator UI and reporting. Start with [ADM-001](../tasks/README.md#administration). Coordinate security configuration, Flyway and Flutter session changes with the lead. Admin account provisioning, analytics and activity retention need explicit review.

## Implemented in ADM-001 (backend)

| Operation | Behaviour |
|---|---|
| `POST /api/v1/auth/register` | Creates a `CUSTOMER` only; any client-sent role is ignored. Email is trimmed and lowercased. Password 10–72 characters and at most 72 UTF-8 bytes. `201` Profile, `400 VALIDATION_FAILED`/`PASSWORD_TOO_LONG`/`MALFORMED_REQUEST`, `409 EMAIL_UNAVAILABLE` |
| `POST /api/v1/auth/login` | `200` Session with a 15-minute bearer token. `401 INVALID_CREDENTIALS` for an unknown email, wrong password or an account without a password (same answer, comparable timing). `403 ACCOUNT_DISABLED` only after a correct password |
| `GET /api/v1/users/me` | Profile of the signed-in account, role read from the database |
| `/api/v1/admin/**` | Requires `ADMIN`. Endpoints arrive in ADM-002 |

**Passwords.** Spring Security delegating encoder; new hashes are BCrypt with a `{bcrypt}` prefix so the algorithm can be upgraded later. Plaintext passwords are never stored, logged or echoed in errors.

**Tokens.** HS256 signed with `PLATERA_JWT_SECRET` (at least 32 bytes; startup fails otherwise). Claims: `iss=platera-api`, `aud=platera-mobile`, `sub=<account UUID>`, `iat`, `exp`, `jti`. The token holds no role or email. Java verifies algorithm, signature, issuer, audience, expiry (30 s clock skew) and a UUID subject, then loads the account on every request: disabled or deleted accounts get `401` immediately, and role changes apply to existing tokens. There is no refresh token; the client signs in again on expiry. Revocation before expiry is by disabling the account.

**Account status.** `app_user.status` is `ACTIVE` or `DISABLED` (migration V2). Accounts with no `password_hash`, such as the synthetic seed merchant, cannot sign in.

## Using identity from another module

Read the caller in a controller with `@AuthenticationPrincipal AuthenticatedUser user` (`com.platera.administration.auth`). It holds the account `id` and current `role`. Enforce ownership of your own resources with `user.id()`; never trust a user or role sent in a request body. Routes are denied by default: add your matcher, for example `.requestMatchers("/api/v1/cart/**").hasRole("CUSTOMER")`, to `core/config/SecurityConfiguration` in your PR for review.

In `@WebMvcTest` slices, annotate the test with `@WebSecurityTestConfiguration` (test sources, `com.platera.core.config`) to load the real security chain with a mocked account repository.

## Pending

- Flutter sign-up, sign-in, secure token storage, session restore, logout and expiry handling (ADM-001, second PR; needs the Flutter SDK locally).
- Merchant registration and approval, product moderation, audit log and admin UI (ADM-002). The handbook's Phase 2 merchant registration conflicts with the current contract (customer-only public registration); resolve with the lead before building it.
- Admin account provisioning process: none exists yet. Development admins are inserted directly in a local database.
- Sign-in rate limiting or lockout is not implemented.
