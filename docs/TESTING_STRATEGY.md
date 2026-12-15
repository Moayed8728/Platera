# Testing strategy

| Layer | Foundation evidence | Feature coverage to add |
|---|---|---|
| Java | JUnit, Mockito, MVC security/readiness, authenticated HTTP hop and timeout | Service and repository tests, JWT and ownership checks, validation, catalog expiry, checkout concurrency and idempotency |
| Python | Pytest, service startup and token checks, health, OpenAPI validation | Annotated extraction, exact/fuzzy matching, substitutions, quantity, budget, availability, reasoning and explanations |
| Flutter | Analyzer, readiness widget and role routing, Android debug build | DTO serialisation, login and session lifecycle, error states, package/cart UI and an end-to-end flow |
| Compose | PostgreSQL migrations/seed, Java liveness and readiness, Python outage and recovery | Verify recommendations become valid carts, checkout reserves exactly once, merchant fulfillment updates customer orders and admin remains appropriately isolated |

The Backend job supplies an isolated PostgreSQL service for integration tests using `PLATERA_TEST_DB_URL`, `PLATERA_TEST_DB_USER` and `PLATERA_TEST_DB_PASSWORD`. When running locally, provide a disposable test database and never point the tests at shared or production data.

All PRs run all Foundation jobs. This ensures changes under `docs/contracts/` trigger checks across applications. Unit tests use mocks within a module or at an approved boundary. Transaction and migration tests must exercise PostgreSQL. Use fixed clocks, synthetic data and explicit expected facts. Follow the [README](../README.md) to reproduce results.
