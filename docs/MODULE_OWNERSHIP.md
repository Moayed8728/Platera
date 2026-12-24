# Module and shared-file ownership

Effective 20 December 2026: four active developers. Garrah Thabit resumes full Merchant ownership. Previous acting-owner arrangements are historical. Names assign human accountability; agents follow their developer's task scope.

Delivery responsibility from 21 December applies equally to all four collaborators and every coding agent: implement/test/commit/push a scoped branch and report related issues, remaining criteria and full/partial coverage to the project lead. The lead or explicitly designated human handles PRs, review coordination, merging and issue/milestone closure. This changes delivery duties, not the module/shared-file ownership below; agents stop at branch handoff. See [workflow](DEVELOPMENT_WORKFLOW.md).

| Module | Designated owner | Implementation scope | Required coordination |
|---|---|---|---|
| Cognitive (COG) | Moayed Mohamed | `ai-service/`; Java `cognitive/`; knowledge, custom ANN/DNN/CNN, inference, search, fuzzy ranking, orchestration, AI contracts and evaluation methodology; `docs/modules/cognitive.md` | Garrah validates catalog semantics; Omar Qaid consumes results; Elnamla reviews privacy and independent evaluation |
| Marketplace (MKT) | Omar Qaid | Java `marketplace/`; Flutter `features/marketplace/` **and `features/cognitive/`**; customer browsing, request/camera/pantry/planning/repair/feedback screens, cart, checkout and orders; `docs/modules/marketplace.md` | Moayed owns algorithms and Java cognitive APIs; Garrah owns stock; Elnamla owns identity |
| Merchant (MER) | Garrah Thabit | Java `merchant/`; Flutter `features/merchant/`; stores/products/listings, discounts, package/expiry metadata, reservation/release/collection, pickup capacity and fulfillment; `docs/modules/merchant.md` | Marketplace owns orders; ADM owns approval/moderation; COG reviews ingredient mapping |
| Administration (ADM) | Omar Elnamla | Java `administration/`; Flutter `features/administration/`; authentication, approval, moderation, audit, analytics, independent labels, baseline experiments and CNN evaluation support; `docs/modules/administration.md` | Moayed coordinates evaluation protocol; no duplicate cognitive inference service |

Java paths are under `backend/src/main/java/com/platera/`; tests mirror packages under `backend/src/test/java/com/platera/`. Flutter tests mirror features under `mobile/test/features/`. Owners own corresponding tests and module docs. Existing cognitive Flutter DTOs/views are reused under Omar Qaid's UI ownership, with Moayed reviewing contract semantics. No second assistant frontend.

## One owner per shared area

| Exact paths / area | Single coordinating owner | Required affected reviewers |
|---|---|---|
| `mobile/lib/core/routing/`, `mobile/lib/main.dart`, `mobile/test/widget_test.dart` | Omar Qaid | Elnamla for role/session redirects; Moayed for integration; destination feature owner |
| `mobile/lib/core/theme/`, `mobile/lib/core/widgets/`, shared UI assets, `docs/UI_UX_DESIGN_SYSTEM.md`, `docs/BARAKAH_DESIGN_REFERENCE.md` | Omar Qaid | Merchant/Admin for operational reuse; Moayed for cognitive entry points |
| `mobile/lib/core/session/`, `mobile/lib/core/network/`, `mobile/test/support/fakes.dart`; Java `core/config/SecurityConfiguration.java`, shared security test configuration and CORS tests | Omar Elnamla | Qaid for navigation/client effects; Moayed for trust boundaries |
| Remaining `core/`, Java `integration/` and integration tests, Compose, Dockerfiles, scripts, CI and `.github/` | Moayed Mohamed | Every affected owner; Elnamla for security |
| Dependency manifests/locks and toolchains: `backend/pom.xml`, `backend/.mvn/`, `ai-service/pyproject.toml`, `ai-service/uv.lock`, `mobile/pubspec.*`, Android/iOS build files | Moayed Mohamed | Relevant module/language owner; Qaid for Flutter dependencies |
| `backend/src/main/resources/db/migration/`, `db/dev/`, `docs/DATABASE.md` | Moayed Mohamed, migration allocator | Table/domain owner and FK/transaction consumers |
| `docs/contracts/`, `docs/API_CONTRACTS.md`, shared Java/Python/Dart DTO semantics, `docs/evaluation/` fixture formats | Moayed Mohamed, contract coordinator | Producers and consumers; Elnamla for auth/privacy; independent reviewer when Moayed authors |
| Root guidance, requirements, architecture, roadmap, status, task index, academic alignment | Moayed Mohamed | All affected owners; module pages remain module-owned |

Ownership means one coordinator serializes changes, not that others can never contribute. Before another developer edits a shared file, the issue must name exact files, temporary implementer, reviewers, dependent PRs and merge order. No blanket transfer. Reuse or wait for an existing shared PR rather than implementing it again. Features consume shared components without forking the infrastructure.

The most specific row applies: security/session overrides generic core; dependency/migration rules override module directories. Unlisted shared files belong to Moayed until explicitly assigned. Cross-module edits need destination owner and lead agreement recorded before work.

## GitHub identity and review

Verified on 20 December: `Moayed8728` = Moayed, `Oshrjabi` = Omar Qaid (issue profile), `OmarElnamla` = Omar Elnamla. The collaborators/assignees API has no verified Garrah account. On 20 December the project owner explicitly deferred adding him because he may work on Moayed’s laptop. This is an accepted local-development arrangement, not a Phase 2 blocker. Record **Garrah Thabit** as Merchant owner; leave #35/#38 unassigned and retain verified review coordinators. Use a separate task branch/worktree and record the responsible human’s authorship/contributions even on a shared device. If a GitHub account is added later, verify it then; do not guess or assign Moayed as substitute. Preserve historical assignees and contributions.

CODEOWNERS uses verified accounts only and names alternate reviewers so the coordinator's own PR can receive independent code-owner review. These are review permissions, not multiple implementation coordinators. Merchant paths temporarily request Moayed and affected reviewers without transferring Garrah's ownership. GitHub can accept one eligible code-owner approval rather than all names on a line: explicitly obtain every required affected-owner review in the PR. Authors cannot supply independent approval. CODEOWNERS alone does not enforce protection; see [readiness](PHASE_2.md).

Commerce follows the [accepted transaction and ownership contract](contracts/COMMERCE.md). Qaid owns the enclosing order transaction and replay state. Garrah owns the stock and pickup mutations and product ownership. Elnamla owns account capability, security and rollout review. Moayed allocates shared migrations.
