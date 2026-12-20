# Repository navigation

Current Phase 2/V3 navigation (20 December 2026). Use `rg --files` or `git ls-files` for the exact inventory; generated caches, logs, artifacts, secrets and private references are excluded.

| Path | Contents / authority |
|---|---|
| `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/platera.mdc`, `CONTRIBUTING.md` | Common agent and human instructions; all reference repository requirements/ownership/contracts |
| `.github/` | Verified CODEOWNERS review map, issue/PR templates and four-job Foundation workflow |
| `backend/src/main/java/com/platera/` | Administration, Merchant, Marketplace, Cognitive, core and integration packages |
| `backend/src/test/java/com/platera/` | Mirrored unit/MVC/PostgreSQL/live-service suites |
| `backend/src/main/resources/db/` | Immutable Flyway V1–V6 and dev-only repeatable synthetic fixtures |
| `ai-service/app/`, `ai-service/tests/` | FastAPI health/snapshot validation and contract/development tests; advanced V3 algorithms planned |
| `mobile/lib/core/` | Shared routing/theme/widgets/network/session; single coordinating owners in MODULE_OWNERSHIP.md |
| `mobile/lib/features/` | Marketplace/customer Cognitive UI, Merchant and Administration features |
| `mobile/test/` | Feature/shared tests and approved session fakes |
| `docs/REQUIREMENTS.md`, `ARCHITECTURE.md`, `AI_ARCHITECTURE_V3.md` | Current scope, trust boundaries and planned algorithm specification |
| `docs/MODULE_OWNERSHIP.md`, `DEVELOPMENT_WORKFLOW.md`, `AI_HANDOVER.md` | Ownership, synchronization/merge policy and durable handovers |
| `docs/API_CONTRACTS.md`, `contracts/`, `DATABASE.md` | Per-operation status, draft/implemented schemas, migration ledger and V3 proposals |
| `docs/UI_UX_DESIGN_SYSTEM.md`, `BARAKAH_DESIGN_REFERENCE.md` | One proposed UI/navigation specification and evidence/unknowns audit |
| `docs/ROADMAP.md`, `PHASE_2.md`, `PROJECT_STATUS.md` | Internal schedule, dependency graph and readiness/current state |
| `docs/tasks/README.md`, `tasks/V3.md`, `modules/` | Preserved task IDs, complete current task definitions/GitHub links and module boundaries |
| `docs/EVALUATION_PLAN.md`, `evaluation/`, `TESTING_STRATEGY.md` | Reproducible experiments, fixture formats and approved doubles/checks |
| `docs/handovers/`, `decisions/`, `references/` | Durable decisions/evidence and academic approval boundaries; historical records explicitly labelled |
| `compose.yaml`, `scripts/` | Isolated local stack, launch/smoke/live-contract/scoring utilities |

Java remains authoritative for persistence and commerce. Python has no database access; Flutter calls Java only. Do not infer completion from a directory or planned document.
