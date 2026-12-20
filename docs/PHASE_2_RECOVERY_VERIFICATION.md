# Phase 2 corrective verification

Current status update, 20 December 2026: recovery PR #17 is merged. Counts and branch statements below are historical verification evidence. Use [current reconciliation](handovers/PHASE2-V3.md) for new runs and [readiness](PHASE_2.md) for current acceptance.

Date: 2026-12-16 (Asia/Singapore). Recovery branch: `fix/phase2-recovery`, based on remote `d2f7ca4`, whose tree matches audited `245fee5`. Scope and decisions: [recovery record](PHASE_2_RECOVERY.md). Tracking: [#5](https://github.com/Moayed8728/Platera/issues/5), [#6](https://github.com/Moayed8728/Platera/issues/6), [#7](https://github.com/Moayed8728/Platera/issues/7), correcting [PR #16](https://github.com/Moayed8728/Platera/pull/16).

## Outcome and limits

The corrective implementation passes local comprehensive verification and supplies all project-lead-defined MKT-001 Phase 2 engineering foundations. The unchanged main branch is not repaired until this PR is independently reviewed and merged. Issues remain open. Four successful Foundation checks on the exact final PR head and eligible independent review are mandatory acceptance gates; the PR checks page is the authoritative remote result, not a prediction from this local record.

No Phase 3 reasoning, transactional checkout, cart persistence, order history or inventory writer is implemented. No schema migration, credential-policy relaxation, disabled test/filter, reset, revert, force push or development database cleanup is used. Academic policy/proposal approval and GitHub protection enforcement remain owner actions, separate from the engineering result.

## Acceptance matrix

| Criterion | Implemented evidence | Local result |
|---|---|---|
| Marketplace models | CartDraft immutable owner/store/line price snapshot; Order lifecycle and terminal states | PASS |
| Domain invariants | Unique 1–100 lines, one store, whole positive packages, exact bounded MYR totals | PASS |
| Catalog port/fixtures | MerchantMarketplaceAdapter plus explicitly injected Flutter fixtures; live default | PASS |
| Store browsing | Live store pages, active/approved owner visibility, store pagination UI | PASS |
| Product browsing/detail | Real projection mapping; eligible list/detail; hidden/missing resources concealed | PASS |
| Search/filter/sort/page | Literal trimmed case-insensitive search, inclusive exact price, deterministic UUID ties, overflow-safe offsets | PASS |
| Pickup handoff | Future non-full store slots; draft-conforming PickupPage; candidate Reservation only | PASS |
| Cognitive handoff | Shared storeId/items/total fixture, Java receiver, Flutter DTO and schema compatibility | PASS |
| Customer navigation | Registered customer list/detail routes; restored profile, role guards and logout | PASS |
| Authentication/authorization | Real MVC filters; guest browse GETs; invalid JWT rejected; customer admin/write requests denied | PASS |
| Merchant/Admin boundaries | Owner/approval/moderation, active product/store/listing, stock and expiry filters | PASS |
| PostgreSQL | V1–V6 and dev fixtures; no added inventory persistence; isolated DB and embedded suites | PASS |
| Python/OpenAPI | Four specs, typed snapshot tests, shared candidate schema; live browse success/problem schema checks | PASS |
| Error/failure UI | Safe standard problems; loading/empty/error/retry and invalid-price field feedback | PASS |
| Verification infrastructure | Compose foundation outage smoke plus live browse/auth/CORS validation added to CI | PASS locally; require remote checks |
| Independent review/governance | Active verified CODEOWNERS; main protection observed absent | Human review/settings action remains |

## Toolchain and isolation

- Java 21.0.10 from `C:\Program Files\Android\Android Studio\jbr`; Maven repository wrapper 3.9.16.
- PostgreSQL 17.10 Alpine in audit-only `platera-phase2-recovery-db`, loopback port 54349. Administration/Marketplace full-context tests additionally use the existing embedded PostgreSQL 17 fixture with per-test rollback for recovery mutations.
- Python 3.12.7, uv 0.12.10; FastAPI on loopback port 18249 with a matching synthetic token of at least 32 characters.
- Flutter 3.47.9 / Dart 3.13.7; locked dependencies, no upgrades.
- Compose project `platera-phase2-recovery`, backend port 18049 and its own named database volume. Existing development projects are untouched.

## Commands and actual results

| Location | Command | Result |
|---|---|---|
| Root | `uv --directory ai-service sync --locked` | PASS |
| Root | `uv --directory ai-service run --locked pytest -q` | 27 passed |
| backend | `mvnw.cmd -B -ntp clean verify` with isolated service variables below | 96 passed, 0 failures/errors/skips; BUILD SUCCESS |
| mobile | `flutter pub get --enforce-lockfile` | PASS |
| mobile | `dart format --output=none --set-exit-if-changed lib test` | 33 files, 0 changed; exit 0 |
| mobile | `flutter analyze` | No issues; exit 0 |
| mobile | `flutter test` | 38 passed; exit 0 |
| Root | `docker compose config --quiet` using isolated project/port | PASS |
| Root | `docker compose up --build -d` | PASS |
| Root | `py -3.12 scripts/smoke_stack.py --origin http://127.0.0.1:18049 --exercise-failure` | Health, migrations/seed, outage and recovery PASS |
| Root | `uv --directory ai-service run --locked python ../scripts/validate_browse_contract.py --origin http://127.0.0.1:18049` | Live OpenAPI, login/profile, denied access and CORS PASS |

Java environment: `JAVA_HOME` set to the Java 21 installation above and its bin prepended to PATH; `PLATERA_TEST_DB_URL=jdbc:postgresql://127.0.0.1:54349/platera_test`, user/password `postgres` on the disposable container; `PLATERA_TEST_COGNITIVE_URL=http://127.0.0.1:18249`, with matching audit-only `PLATERA_TEST_COGNITIVE_TOKEN`/service token. No development credentials or database URL are used.

Key Java suite results: AuthenticationIntegrationTest 14; MerchantApprovalIntegrationTest 9; AdminReviewIntegrationTest 7; AccessTokenServiceTest 8; MarketplaceIntegrationTest 16; MerchantMarketplaceAdapterTest 3; MarketplaceBrowseControllerTest 7; MarketplaceFoundationsTest 8; KnowledgePostgresTest 1; MerchantCatalogPostgresTest 4; live PhaseTwoSnapshotIntegrationTest 2. The remaining core/cognitive suites contribute 17. All 96 execute without skips.

## Failure analysis and verification boundaries

The original CI failures are corrected: Marketplace MVC slices load the shared real security configuration and mocked repository; Flutter tests use supported session/profile/token interfaces. The route list now actually registers Marketplace, rather than retaining an unused import.

Intermediate development runs found and corrected an invalid Flutter const decoration, duplicate test-provider overrides, an incorrect shared-fixture store count assumption, and an undersized local test token. The live checker was corrected to distinguish framework text CORS rejection from business JSON responses while retaining schema checks for successful business responses and problem bodies. Final results above supersede those development failures; no assertion or security requirement was removed to hide them.

Integration coverage uses independent rollback cases for inactive store/product/listing, disabled owner, non-merchant owner, pending/rejected/null approval, hidden moderation, expiry equality, missing inventory and exhausted stock. Basket/pickup tests prove unchanged inventory and recheck stale prices. Pure order lifecycle tests establish the foundation model; they do not claim concurrency, persisted checkout, reservation idempotency or stock mutation guarantees, which remain later-phase acceptance.

Live OpenAPI validation checks store/listing/detail/pickup pages, exact decimal/date/UUID shapes, empty filters and validation/not-found problems against the checked-in specification. It also checks real synthetic customer login/profile, denied admin/write access, invalid bearer rejection, allowed loopback login preflight and rejected external origins. Spring's CORS protocol rejection itself is text; business/authentication problems use the shared problem schema.

No physical-device usability, iOS build, production deployment or cognitive benchmark is claimed by this verification. Existing Android/iOS scaffolding and advanced reasoning work are unchanged. Reviewer contract approval and academic authorization remain explicit external gates.

## Review and final acceptance

Require the final corrective PR's Backend, Cognitive and OpenAPI, Mobile, and Compose integration jobs to succeed. Omar Qaid reviews Marketplace/domain/navigation and Merchant/Cognitive handoffs; Omar Elnamla reviews security/session/CORS; Moayed reviews shared architecture and final integration. The PR author cannot supply their own independent approval. Do not merge or close #5/#6/#7 automatically.

Remote main was observed unprotected with empty effective rules; this recovery activates verified CODEOWNERS but does not change repository settings. The owner must separately enable enforced PR review/check gates and block force push/deletion. A green corrective PR is ready for final human acceptance, not evidence that governance enforcement or the still-unmerged main is already fixed.

AI-use disclosure: OpenAI Codex implemented and ran this recovery under Moayed Mohamed's authorization; affected owners must review and disclose permitted use under the course rules.
