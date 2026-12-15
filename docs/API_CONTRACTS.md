# API contracts

| Contract | Status |
|---|---|
| [Public health](contracts/public.openapi.yaml) | Implemented |
| [Cognitive health and snapshot validation](contracts/cognitive.openapi.yaml) | Implemented on the COG-004 branch |
| [Public business](contracts/business-draft.openapi.yaml) | Proposed for module review |
| [Internal reasoning](contracts/reasoning-draft.openapi.yaml) | Proposed for module review |

The [recovery contract](PHASE_2_RECOVERY.md) records the implemented browse subset, guest GET authorization, standard errors, deterministic pagination/filtering and internal basket/pickup boundaries. `BasketCandidate` has a shared Java/Flutter/schema fixture. This is not blanket approval or activation of the remaining draft endpoints. Affected-owner review is required before merging the corrective implementation.

Public paths use `/api/v1`. The internal service uses `/internal/v1` and Java's `X-Service-Token` header. Android uses only the public API. API DTOs, Pydantic models and Dart models should follow the approved checked-in OpenAPI. Changes need compatible rollout or a version bump and affected owners' review. See [database conventions](DATABASE.md) for UUIDs, timestamps, money and quantities. Proposed list endpoints use zero-based pages, size 1–100, deterministic sort with UUID tie-breaks and documented filters. Missing resources or resources outside a caller's ownership return 404. Shared error response uses `application/problem+json` with a stable code and no internal error details. Use 400 for malformed or invalid input, 401 for invalid credentials or missing token, 403 for denied role, 409 for conflicting state or price and 503 for unavailable dependencies.

## Authentication and permissions

Implemented in ADM-001 (backend): register, login and profile, with the rules below. ADM-002 adds merchant self-registration (pending until an administrator approves it), the admin merchant list and decision endpoints, listing moderation, the audit log and the admin overview. Details are in the [administration module](modules/administration.md). Password length is limited to 72 UTF-8 bytes because BCrypt ignores longer input.

The account role comes from the Java data store. Registration has no role field: `/auth/register` creates customers and `/auth/register/merchant` creates merchants awaiting approval. Privileged roles use an approved provisioning process. Approve merchants before exposing owned merchant operations. Admin permission alone never substitutes for store-specific merchant capability. Customers can read or cancel orders only under their account. JWT bearer access tokens require server verification of the configured algorithm, signature, issuer, audience, expiry and subject UUID. Return the current role in the profile. Proposed initial access expiry is 15 minutes, with sign-in on expiration. Passwords are hashed through Spring Security; verify password length and hashing parameters during ADM-001. Flutter persists only the access token in OS-protected storage, clears it on logout or invalidation and recovers session state from Java. Store and checkout permissions are recalculated in Java.

## Java module interfaces under review

- **Merchant → Marketplace/Cognitive.** Available listing projections provide listing, store and ingredient IDs, balance, package amount/unit, price and expiry. Checkout uses merchant-owned `reserve`, `release` and `collect` operations in the caller's Java transaction. Include an order UUID for auditability and duplicate protection. Inventory mutations are module methods inside Java.
- **Marketplace → Merchant/Admin.** Merchant fulfillment changes the authoritative Marketplace order through a scoped interface. Reports use read-only projections, with administrator operations audited when implemented.
- **Cognitive → Marketplace.** Recommendations return listing IDs and whole-package counts. The cart module revalidates the selection, checks prices and confirms the basket with the customer.
- **Java → Python.** Java sends a bounded snapshot. Python returns the identifiers and reasoning evidence it used. Empty feasible sets and requests needing clarification have explicit outcomes. Java returns a structured unavailable response when Python fails. The Phase 2 private validation endpoint returns an acknowledgement with collection counts. The normal recommendation operation remains a draft. Java clients share timeouts and service authentication for health and validation.
