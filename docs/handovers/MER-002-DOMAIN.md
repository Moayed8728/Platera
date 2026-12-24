# MER-002 independent inventory and pickup domain handover

Responsible human: Garrah Thabit, Merchant owner. His GitHub login remains unverified; existing repository policy intentionally leaves #35/#38 unassigned. AI assistance: Codex audited the repository, installed local tooling, implemented the domain values/tests and prepared this record. Garrah must review the changes and retain permitted assistance in assessed disclosures. Git authorship belongs to Garrah.

Task: [MER-002 #35](https://github.com/Moayed8728/Platera/issues/35), Phase 3, **partially addressed; not ready to close**. [MER-003 #38](https://github.com/Moayed8728/Platera/issues/38) remains blocked and is not implemented. Branch: `feature/merchant-MER-002`, based on main `4220a5bab6f37745194610270fc3b02bf1b34cd3`. Repository identity verified as `Moayed8728/Platera`; clean initial working tree; fetched and fast-forward checked before branching. No existing functionality was replaced.

## Audit and readiness

| Stage | Existing Merchant work and limits |
|---|---|
| Phase 1 foundation | V1 defines stores, canonical ingredient references, products, discounted listings and physical/reserved inventory; synthetic catalog, Java/Python/Flutter foundation and Compose exist. Historical reports are context, not current acceptance evidence. |
| Phase 2 accepted baseline | MER-001 #3 merged catalog/store/product/listing/pickup projections and eligibility, UTC/decimal/package tests, V2 optional descriptions/activation/pickup schema and synthetic fixtures. Flutter has a typed catalog model and catalog widget. Integration adapters preserve merchant approval and listing moderation for customer reads and Cognitive snapshots. |
| Existing transactional gaps | Candidate `ReservationOperations` has no production implementation. Marketplace has immutable order/cart models and non-persistent handoffs; no authoritative persisted orders/checkout. CRUD, inventory history, reservation receipts, fulfillment and live dashboard data are unfinished. |
| Phase 3 readiness | #35 explicitly allows independent unit/model work. Live operations need affected CORE-005 #47 contracts, Qaid's transaction approval and allocator-approved SQL. No migration after V6 is reserved. UI-002 #22 must merge before MER-003 parallel screen redesign. These issues were open when checked through GitHub's public API; no open PRs or approval comments were returned for #35/#47. |

Read AGENTS/CLAUDE/CONTRIBUTING, README, requirements, architecture, ownership, Merchant specification, API/database conventions, roadmap, Phase 2 readiness/reports, task registers, testing/coding/workflow/handover and shared UI specifications. Inspected Merchant projections/port/tests, Marketplace order/pickup handoff, Administration approval/moderation integration, schema/fixtures, manifests/locks and Foundation workflow. Current main's observed [CI run](https://github.com/Moayed8728/Platera/actions/runs/50730124145) succeeded at `4220a5b`; this is not branch CI evidence.

## Implemented scope

Only Merchant Java domain values, mirrored tests, the Merchant module page and this handover are tracked changes. No shared-file delegation was required. No API, DTO, database schema/migration, dependency lock, security/session, global routing/theme, order state or other module was changed.

`InventoryBalance` validates physical/reserved totals, calculates available packages and returns new balances for reserve/release/collect/recount. `PickupCapacity` validates configured/booked totals, books/releases one place and safely resizes capacity. Both match existing V1/V2 integer constraints. Tests cover invalid state, insufficient stock/capacity, partial/full collection, cancellation conservation, physical recounts below reservations, resize displacement, immutable failures, integer limits and exhaustive small balance/capacity combinations.

They are building blocks for a future writer, not a production reservation service. They do not identify the reservation that owns a quantity or make replay idempotent. Server-derived identity/approval/store ownership, eligibility/price/expiry validation, order receipt/state checks and database transaction enforcement remain future service responsibilities. Do not expose these calculations directly through a controller.

## Transaction and integration decisions still required

Moayed and Qaid must approve the reservation/order schema, exact idempotency payload/replay behavior, stock/slot/order lock order and transaction boundary before implementation. The documented candidate strategy is stable-ID inventory locking plus consistent pickup/order locking inside Marketplace's transaction. No concurrency strategy has been implemented or verified here. Approve pickup accounting after collection, edits to booked windows, cancellation eligibility and fulfillment transitions; preserve Marketplace's authoritative lifecycle and Administration's approval/moderation.

Moayed must allocate new SQL through the migration ledger. Qaid's UI-002 components/navigation and reviewed Merchant payloads must precede live operational screens. Ingredient aliases, dietary/allergen evidence and scientific fixture formats require Cognitive/evaluation coordination. Unknown metadata must remain unknown. No held-out fixtures or labels were changed; no Phase 4 implementation began.

## Local setup and verification

Java 21.0.7 and Docker 29.10.2 were already installed. Maven Wrapper installed/used pinned Maven 3.9.16. Installed Python 3.12.16, locked Python libraries, project-local uv 0.12.10, GitHub CLI 2.108.0 and official checksum-verified Flutter 3.47.9 / Dart 3.13.7. The existing Flutter 3.44.8 installation was preserved. Flutter's preload command exceeded Windows command length in the deep workspace, so the task SDK was copied to the dedicated short path `C:\Users\User\dev\platera-flutter-3.47.9` after an interrupted move; no shared SDK was altered. Installed Android command-line tools 24.0, platform 36, Build Tools 36.0.0 and NDK 28.2.13676358 into the existing SDK; the APK build additionally installed platform 35 and CMake 3.22.1 for plugins. The user explicitly reviewed and authorized Android license acceptance after automatic review initially blocked it; the current tool reports `--licenses` is no longer needed. Final doctor/platform results are recorded below.

Local secrets remain in ignored `.env`; virtual environments, caches and `artifacts/` are not Git deliverables. Ignored `artifacts/DevShell.local.ps1` selects the pinned task Flutter/uv plus Java/Android/GitHub CLI for the current shell. `artifacts/Start-Platera.local.ps1` starts Compose and runs the existing app in Chrome on port 7357, reusing a running web server. These machine-specific helpers do not replace the team's shared setup scripts. No secrets are included in this record.

| Command / environment | Actual result |
|---|---|
| In `backend`: `.\mvnw.cmd -B -ntp clean verify` with Java 21, disposable PostgreSQL 17.10 on 54329 and authenticated local FastAPI on 8001; all five `PLATERA_TEST_*` service settings configured | **130 tests passed, zero failures/errors/skips** on synchronized main `1866823` plus Merchant changes. Includes the 14 new domain tests, new Administration regressions and existing catalog/knowledge/snapshot integration. Initial run before Administration merged: 110 passed. Disposable services stopped after verification; the application database was not used. |
| In `backend`: `.\mvnw.cmd -B -ntp -Dtest=InventoryBalanceTest,PickupCapacityTest test` | **14 passed**, zero failures/errors/skips. |
| Pinned `uv sync --locked`; `uv run --locked pytest -q` in `ai-service` | Locked environment installed; **57 passed**. |
| `docker compose config --quiet`; `docker compose up --build -d` | Passed; PostgreSQL, FastAPI and backend built/started on the repository's normal local project, backend loopback port 8080. |
| Python 3.12 `scripts/smoke_stack.py --exercise-failure` | Passed migrations/seed, Java/Python readiness, dependency outage fail-closed behavior and recovery. |
| `uv --directory ai-service run --locked python ../scripts/validate_browse_contract.py --origin http://127.0.0.1:8080` | Passed live browse OpenAPI, identity, authorization and development CORS checks. |
| Pinned `flutter pub get --enforce-lockfile`; `dart format --output=none --set-exit-if-changed lib test`; `flutter analyze`; `flutter test --reporter expanded` in `mobile` | Locked libraries installed; **33 files unchanged**; analyzer clean; **38 tests passed**. The initial SDK-path failure was resolved before these successful checks. |
| Pinned `flutter doctor -v` | **No issues found**, including Android toolchain/licenses, Chrome and Visual Studio. Existing `Pixel_6` AVD detected. |
| Pinned `flutter build apk --debug --no-pub` | **Passed** in 395 seconds; `mobile/build/app/outputs/flutter-apk/app-debug.apk` produced. Nonfatal SDK XML-version warning during plugin platform installation. No device/emulator installation or Android UI E2E claim. |
| Pinned `flutter run -d web-server --web-hostname 127.0.0.1 --web-port 7357 --no-pub`; HTTP GET to its loopback origin | App compiled and served; **HTTP 200**, PLATERA page returned. Java remains on port 8080. Browser automation host unavailable, so no rendered UI/screenshot or manual E2E claim. Merchant's existing role home still shows the foundation placeholder. |
| `git diff --check`; staged diff inspection; ignored-secret/tool checks | Passed for the scoped changes. |
| After main synchronization: `uv --directory ai-service run --locked --with numpy==2.5.5 --with scikit-learn==1.10.0 --with pillow==12.3.0 pytest ../scripts/tests -q` | **25 passed** for newly merged evaluation tooling, using isolated cached test libraries. No dataset/held-out label changes or new benchmark run. |
| After main synchronization: focused Merchant Maven test command above | **14 passed** again, zero failures/errors/skips. |

The 130 Java passes verify existing integration and the new arithmetic; they do **not** verify an unimplemented reservation writer's concurrency/idempotency. New concurrent purchasing, transactional rollback, owned CRUD/controller, fulfillment and operational widget tests await the actual implementations. iOS builds require macOS/Xcode. Remote branch CI and independent review remain distinct from local results.

## Remaining acceptance and human next action

#35 still needs owned CRUD/authorization, validated prices/packages/expiry, actual transactional stock/capacity persistence and reservation receipts, idempotency, PostgreSQL concurrency/rollback tests, incoming orders and Marketplace fulfillment integration. #38 still needs the shared-UI prerequisite, approved payloads, all operational screens and live/widget/accessibility/role evidence. Neither issue is fully covered.

After reviewing the pushed domain branch, the human project lead creates/manages the PR and obtains independent/affected-owner review plus all four Foundation jobs on its final synchronized head. The agent does not create PRs, request reviews, merge or close issues. This additive domain work can be rolled back by reverting its implementation commit without a database migration.

## Branch delivery

Implementation commit: `61611591055199f1a03a7d50582f32fe11f3fde7` (`Refs #35`). Current main advanced during local setup to `0f1e422` (EVAL-002 #56); it was inspected and integrated without conflicts in `2d6e23dc8bfcbd22fc5a84b2661c20cb4e00b4f6`, preserving all evaluation files. Affected Merchant and newly merged evaluation tests were rerun successfully. Java/Flutter application code, locks and Compose files did not change in that merge, so their preceding full checks remain recorded with this scope limitation.

Before final delivery, main advanced again to `1866823` with Administration account/password and login-throttling changes (#52/#53). These were inspected and preserved through conflict-free merge `5caabb4e4b7a3bf796b7b56eea3dcd50d3872d84`. Re-ran the complete Java suite with real disposable services: **130 passed, no skips**. Rebuilt the local backend, then repeated normal stack smoke and live browse/auth/CORS validation: **all passed**. This merge did not change Flutter or its dependencies; the 38 widget passes and successful APK build remain applicable. Only this documentation changed after these checks.

Pushed branch: [feature/merchant-MER-002](https://github.com/Moayed8728/Platera/tree/feature/merchant-MER-002). Existing Git credentials allowed the push; GitHub CLI remained unsigned-in when last checked, and no authenticated GitHub login is invented. Final delivered head is reported with the branch handoff after the last documentation update. Working-tree changes relative to main are limited to the six Merchant domain/test/documentation files above.

Branch CI is **not run**: the existing workflow triggers for main pushes, PRs or manual dispatch, not a feature-branch push. The agent did not create a PR, submit a review, merge into main or close an issue. Human lead next action: review this partial #35 increment, arrange affected-owner contract/schema/UI decisions, create the PR and verify all four Foundation jobs on its final head. Keep #35 and #38 open.
