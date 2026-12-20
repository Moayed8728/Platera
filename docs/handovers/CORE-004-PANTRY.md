# CORE-004 part 1 — persistent pantry contract review

Responsible human: Moayed Mohamed. Task: [CORE-004 #20](https://github.com/Moayed8728/Platera/issues/20). Branch: `docs/core-CORE-004`, stacked on `docs/phase2-v3-reconciliation` / PR #45, head `1b72d16` at branch start. This is one independently reviewable interface proposal, not completion of all CORE-004 or Phase 3 implementation.

## Delivered for review

New `docs/contracts/pantry-draft.openapi.yaml` defines own-user list/create/correct/delete and confirmed consumption. Existing operation definitions, schemas, runtime Java/Python/Flutter, dependency configuration and migrations remain unchanged. Existing ID/unit/quantity/paging/problem/idempotency primitives are referenced, with a stricter positive pantry quantity. Synthetic examples reuse existing canonical ingredient IDs; no personal data or images are committed.

Required inputs enforce explicit confirmation, camera correlation and versioning. Requests reject client-supplied user IDs and extra properties. Household quantities can be fractional; package-count commerce rules are unchanged. Java remains the sole persistence/authorization authority; Python gets validated snapshots. No automatic consumption from recommendations/purchases and no alteration of stock/orders.

The [API decision register](../API_CONTRACTS.md) specifies own-user 404 concealment, version conflicts, atomic scoped idempotency/retry ordering, expiry unknowns, lot separation, partial/exhausted receipts and privacy/retention review. Database changes are conceptual only; no migration/version is allocated.

## Required approvals and remaining decisions

Omar Qaid reviews Flutter-facing fields/confirmation, version-conflict and retry behavior. Omar Elnamla reviews identity/isolation, camera association, error concealment, logging, account deletion and the replay-record retention window. Moayed coordinates contract/schema consistency and future Java implementation. Their approval must be recorded on the issue/PR; test success is not approval. No independent approval is supplied by this authoring agent.

Open before implementation: exact replay retention period, deletion/minimal receipt policy, production persistence names/constraints and allocator version. The existing ingredient FK identity is reused. New V3 fixtures are candidates for provider injection after owner approval, not a silent live fallback.

Subsequent CORE-004 parts remain: camera recognition upload/results, extended recommendation/constraint/evidence payloads, plans/revalidation/repair/alternatives, feedback/preferences and internal workflow snapshots. Keep these in separate contract PRs. CORE-004 remains open. UI-001 owner approval and #5/#7 final acceptance are separate gates; UI-002 remains Phase 3 implementation.

## Verification and limits

`uv --directory ai-service run --locked pytest -q`: **57 passed** at drafting, including all existing health/snapshot/basket/OpenAPI checks, this new OpenAPI file and 29 pantry contract cases. Examples cover manual/camera, entry/correction, consumption, remaining/exhausted and empty page. Invalid cases cover zero/negative/malformed quantities, excess precision, invalid UUID/date/unit, unconfirmed/misassociated source, injected ownership, missing/invalid versions and conflicting receipt state.

Tests use local registered YAML references with no network retrieval. They prove wire/fixture validation and compatibility of unchanged operations, **not** actual Java authorization, transaction/idempotency implementation or database correctness. Those require COG-011 PostgreSQL isolation/concurrency/conservation checks. Existing CI must pass on this PR's exact head. No runtime change justifies rerunning the unchanged local Java/mobile suites; all four CI jobs still run for review. `git diff --check` and local Markdown-link/schema review are required before commit.

Merge order: PR #45 first, synchronize this branch to updated main, retarget this contract PR to main, rerun all checks and obtain independent affected-owner review before any owner-authorized merge. No settings change or merge is performed. User chose to defer branch protection and Garrah's account creation; manual review/CI gates still apply. Lecturer scope/AI-use approval is confirmed by the project lead; preserve assessed disclosures and human authorship.


## Final Phase 2 disposition — 20 December 2026

The project owner reported that the team reviewed the work, accepted it and authorized completion/merges. Formal GitHub review arrays were empty; no named approval is fabricated. PR #45 merged at 69c5c7c; this branch was retargeted to main and synchronized without conflicts. Final synchronized-head CI must pass before owner-authorized PR #46 merge. The Phase 2 operation/entity/strategy and tested pantry baseline are accepted; all unfinished detailed schemas, exact retention/account-deletion and concrete persistence decisions are preserved in CORE-005 #47 before live implementation. Phase 2 acceptance is not a statement that these later decisions or service behavior are complete.
