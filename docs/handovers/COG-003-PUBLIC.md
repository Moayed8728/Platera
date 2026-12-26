# COG-003 public recommendation and camera fallback handover

Moayed Mohamed (`@Moayed8728`), branch `feature/cognitive-COG-003-public` from `ec4d9a7`. Refs #33, #25, #37 and #41. Builds on [Cognitive PR #100](https://github.com/Moayed8728/Platera/pull/100) and [Administration PR #101](https://github.com/Moayed8728/Platera/pull/101). The merged Administration matcher already covers both CUSTOMER routes.

## Provider behavior

- `POST /api/v1/recommendations` derives access from the signed-in Java principal. The JSON body is capped at 8192 bytes and its text at 500 Unicode code points. Legacy text-only requests retain their original response shape. Version 2 carries evidence, clarification and incomplete outcomes. The entry point is read-only and sends no customer identifier to the private service.
- Java independently recognizes budget and servings for one meal using fully matched forms such as `RM20 for two`, `I have RM20 and want dinner for two.` and `Dinner for two under RM20`. Other wording and advanced constraints require clarification, and nonempty confirmed pantry/substitution inputs follow the same path. Those requests do not enter the recommendation engine. Budget is the maximum spend. The meal label is optional context.
- For supported requests, Java assembles the Merchant-backed eligible catalog, calls the authenticated private engine and checks candidates against its own constraints. A new catalog read then checks selected listing and pickup eligibility, stock, expiry, each line price, product/package facts and the selected recipe. Even offsetting line price changes invalidate the quote. V2 returns `INCOMPLETE` with `SNAPSHOT_CHANGED`; legacy clients receive clarification. Invalid provider responses and service failures return `503 COGNITIVE_UNAVAILABLE`.
- Authenticated `POST /api/v1/ingredient-recognitions` returns `503 RECOGNITION_UNAVAILABLE` with the manual-entry message for raw JPEG and PNG requests. The controller does not bind or forward the image body. Image validation, inference and confirmation depend on the separately withheld recognition feature.

The scope includes Cognitive Java files, integration tests and provider status in the accepted [business contract](../contracts/business-draft.openapi.yaml) and [recognition contract](../contracts/recognition.openapi.yaml). There are no Flyway allocations, product seed changes, Flutter changes or authentication configuration edits.

## Verification

| Command or demonstration | Result |
|---|---|
| `.\mvnw.cmd -B -ntp clean verify` from `backend` with isolated PostgreSQL 17.10 on port 18441 and FastAPI on 18442 | 280 passed, zero skipped. Includes real signed-in v1/v2 requests, fresh and stale quote checks, customer authorization, withheld camera behavior, and tampered provider replies. |
| `uv --directory ai-service run --locked pytest -q` | 294 passed, including OpenAPI. |
| `flutter test test/features/cognitive` from `mobile` | Four passed, including the existing legacy response consumer. |
| `docker compose config --quiet` and `docker compose up --build -d` with isolated project `platera-cog003-public-check` | Local HTTP checks used port 18444. `scripts/smoke_stack.py --origin http://127.0.0.1:18444` passed Java readiness, PostgreSQL and Python. `scripts/validate_browse_contract.py --origin http://127.0.0.1:18444` passed browse, auth and CORS. |
| Public HTTP smoke with a signed-in synthetic customer and a pickup slot inserted only in the disposable PostgreSQL database | Legacy, v2 and v2 clarification responses passed the checked-in JSON schemas. V2 returned MYR 13.50 and `Cache-Control: no-store`. The held camera returned `503 RECOGNITION_UNAVAILABLE`. Stopping FastAPI returned `503 COGNITIVE_UNAVAILABLE`, and restarting restored the MYR 13.50 quote. |
| `git diff --check` | Passed. |

## Owner follow-up and issue coverage

| Issue | Coverage | Remaining criteria |
|---|---|---|
| #33 COG-003 | Partial | Public one-meal recommendations and camera fallback. Pantry/plan providers, owner-scoped recommendation receipts and validation of additional confirmed inputs remain pending. |
| #25 COG-006 | Partial | Java and private gates preserve manual entry. The independent CNN acceptance, image checks and confirmation remain pending. |
| #37 MKT-004 | Coordination | Qaid can bind the legacy response or opt into v2. Review the supported request guidance and feature-gate behavior. |
| #41 INT-001 | Partial | Java returns a verified quote with existing basket references. Qaid's confirmation must revalidate the expected quote through the existing Marketplace boundary. The general cart-replace request carries listing IDs and package counts, so it does not by itself enforce equality with the recommendation price. |

Review the Java admission and failure behavior with Elnamla, the source data and pickup eligibility with Garrah, and the contract and confirmation flow with Qaid. The lead owns the PR and final-head Foundation and human acceptance. This branch contains permitted AI assistance for implementation, testing and documentation.
