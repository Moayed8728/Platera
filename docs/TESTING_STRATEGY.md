# Testing strategy

## Docker Maven bootstrap

`backend/.mvn/bootstrap-maven.sh` bootstraps the pinned wrapper distribution in the Linux image before copying the POM. It uses visible downloader diagnostics, at most three 120-second attempts and 5/10-second backoff. Dependency resolution, packaging and tests are separate steps; the helper does not retry them. Wrapper URL, checksum verification and service/toolchain versions are unchanged. Permanent failure still fails the build.

`python3 scripts/test_maven_bootstrap.py` runs four network-free regression cases on Linux: immediate success, recovery after one failed download, bounded permanent failure and timeout-status propagation. Compose CI runs the same checks. On Windows, from the repository root:

```powershell
$sourcePath = (Get-Location).Path
docker run --rm --mount "type=bind,source=$sourcePath,target=/src,readonly" -w /src python:3.12-slim python scripts/test_maven_bootstrap.py
```

For bootstrap/download regressions, validate an uncached image build as well; a cached successful layer cannot exercise distribution download. Use a separate image/Compose project, port and database volume for health/outage/live-contract smoke so normal development services and data remain running.

## Application checks

| Layer | Foundation evidence | Feature coverage to add |
|---|---|---|
| Java | JUnit, Mockito, MVC security/readiness, authenticated HTTP hop and timeout | Service and repository tests, JWT and ownership checks, validation, catalog expiry, checkout concurrency and idempotency |
| Python | Pytest, service startup and token checks, health, OpenAPI validation | Annotated extraction, exact/fuzzy matching, substitutions, quantity, budget, availability, reasoning and explanations |
| Flutter | Analyzer, readiness widget and role routing, Android debug build | DTO serialisation, login and session lifecycle, error states, package/cart UI and an end-to-end flow |
| Compose | PostgreSQL migrations/seed, Java liveness and readiness, Python outage and recovery | Verify recommendations become valid carts, checkout reserves exactly once, merchant fulfillment updates customer orders and admin remains appropriately isolated |

The Backend job supplies an isolated PostgreSQL service for integration tests using `PLATERA_TEST_DB_URL`, `PLATERA_TEST_DB_USER` and `PLATERA_TEST_DB_PASSWORD`. When running locally, provide a disposable test database and never point the tests at shared or production data.

## Local Phase 2 Java integration

The skipped PostgreSQL and snapshot suites require all of the following:

- Java 21 and Maven 3.9.16 or the Maven Wrapper.
- PostgreSQL 17 on a disposable test port.
- A running local FastAPI instance on a test port.
- `PLATERA_TEST_DB_URL`, `PLATERA_TEST_DB_USER` and `PLATERA_TEST_DB_PASSWORD`.
- `PLATERA_TEST_COGNITIVE_URL` and `PLATERA_TEST_COGNITIVE_TOKEN`.

Start an isolated database, using a port not used by Compose:

```powershell
docker run --detach --name platera-phase2-verification `
  -e POSTGRES_DB=platera_test `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -p 127.0.0.1:54329:5432 postgres:17.10-alpine
docker exec platera-phase2-verification pg_isready -U postgres -d platera_test
```

Start FastAPI with a local test-only token:

```powershell
Set-Location ai-service
$env:COGNITIVE_SERVICE_TOKEN="local-test-token-for-phase-two-snapshot"
uv run --locked uvicorn app.main:create_app --factory --host 127.0.0.1 --port 18219
```

In another terminal, set the Java 21 toolchain and run the complete Maven suite:

```powershell
$env:JAVA_HOME="<Java 21 installation>"
$env:Path="$env:JAVA_HOME\bin;$env:Path"
Set-Location backend
$env:PLATERA_TEST_DB_URL="jdbc:postgresql://127.0.0.1:54329/platera_test"
$env:PLATERA_TEST_DB_USER="postgres"
$env:PLATERA_TEST_DB_PASSWORD="postgres"
$env:PLATERA_TEST_COGNITIVE_URL="http://127.0.0.1:18219"
$env:PLATERA_TEST_COGNITIVE_TOKEN="local-test-token-for-phase-two-snapshot"
.\mvnw.cmd -B -ntp clean verify
```

The applicable PostgreSQL suites are `KnowledgePostgresTest`, `MerchantCatalogPostgresTest` and the live `PhaseTwoSnapshotIntegrationTest`. Do not configure these suites against the development Compose database or a production database.

All PRs run all Foundation jobs. This ensures changes under `docs/contracts/` trigger checks across applications. Unit tests use mocks within a module or at an approved boundary. Transaction and migration tests must exercise PostgreSQL. Use fixed clocks, synthetic data and explicit expected facts. Follow the [README](../README.md) to reproduce results.

## Marketplace recovery

Run the complete Java suite, including MarketplaceFoundationsTest, MerchantMarketplaceAdapterTest and MarketplaceIntegrationTest. The latter uses the existing isolated embedded PostgreSQL fixture and rollback per test; KnowledgePostgresTest, MerchantCatalogPostgresTest and PhaseTwoSnapshotIntegrationTest additionally require the external disposable services above. Keep all real security filters enabled. Integration tests use a fixed catalog clock and verify moderation, approval, expiry, missing stock, standard problems and non-mutating basket/pickup handoffs.

Flutter tests explicitly inject catalog fixtures and synthetic token/profile services. Normal debug builds use live Java; optional preview uses `--dart-define=PLATERA_MARKETPLACE_FIXTURES=true` and is forbidden outside debug. Never use fixtures as silent fallback from live failures.

After Compose normal/outage/recovery smoke, run `uv --directory ai-service run --locked python ../scripts/validate_browse_contract.py --origin http://127.0.0.1:<isolated-port>` from the root. It validates actual browse/error responses against OpenAPI and checks real dev login/profile, denied writes/admin access and allowed/rejected CORS origins. It must target a disposable dev-profile stack with synthetic accounts; no development database reset is required.


## Approved test doubles for parallel work

| Boundary | Approved existing double/fixture | Owner and limits |
|---|---|---|
| Flutter customer catalog | `SyntheticMarketplaceRepository` in `features/marketplace/data/marketplace_repository.dart`; injected providers and repository/widget tests | Qaid. Explicit test injection or debug-only flag; live Dio remains default. Exercise loading/empty/error/paging/filter/price states; never silently replace live failures |
| Flutter session/identity | `mobile/test/support/fakes.dart` plus existing auth test fakes | Elnamla. Synthetic token/profile storage and transport only; no alternate production login/security/session implementation |
| Java catalog/pickup | Mockito `CatalogReadPort`/`PickupReadPort` in module unit tests; production `MerchantMarketplaceAdapter` reused in integration tests | Qaid consumes, Garrah owns facts. Fixed clock and synthetic IDs; double cannot prove stock transactions |
| Cognitive snapshot | `ai-service/tests/fixtures/phase2_snapshot.json` and annotated `phase2_development_cases.json` | Moayed. Development/schema fixtures only, not held-out benchmark outcomes |
| Recommendation basket | `docs/contracts/fixtures/basket-candidate.json` with Java/Flutter/Python contract checks | Moayed coordinator, Qaid/Garrah consumers. Internal read-only handoff; no writer or checkout guarantee |
| Python failure transport | Existing health/snapshot HTTP mocks in Java client tests; real authenticated service in integration suites | Moayed. Cover timeout, bad receipt, invalid schema and unavailable responses |
| Reservation writer (not implemented) | Candidate `ReservationOperations` mocked only in module tests after agreed lifecycle; no production bean/test controller posing as a writer | Garrah producer, Qaid consumer. Real atomicity/idempotency/concurrency requires MER-002 PostgreSQL tests |
| New V3 plans/camera/feedback | Proposed versioned synthetic success/unknown/clarification/infeasible/stale/error fixtures approved in CORE-004 before use | Moayed + Qaid + Elnamla. Explicit provider injection in tests/gallery only; no unreviewed new live API or duplicate service |

Extend an existing fixture/double at its approved boundary, with coordinator review, instead of copying it into each module. Match checked-in schema and semantic invariants, including error/status values and exact money/units. Keep fixtures original and synthetic. Test doubles enable independent development; provider/consumer contract checks and real integration are still merge gates. Never use mock results as model accuracy or live inventory evidence.

After any merge conflict, rerun the affected behavior suites and every shared route/session/contract/PostgreSQL integration path touched by the resolution. Record changed files, preserved behaviors, reviewers and actual regression outcomes. All four Foundation jobs remain mandatory on the final synchronized PR head.
