# CORE-005 merchant ingredient picker

Refs #47, #35 and #38. Cognitive source decision requested by Moayed Mohamed. Shared wire contract proposed for affected-owner review. Checkout status reconciliation reflects the existing MKT-002 provider on main.

**Source decision.** The canonical choice is the Java PostgreSQL `ingredient` registry from V1, also read by `cognitive/KnowledgeRepository.java`. Project only `id` and `canonical_name` as `{id, name}`. The product FK is already `product.ingredient_id`. Seed fixtures, CNN labels, experimental matching vocabulary, aliases and offer names provide no selectable IDs.

**Provider/consumer handoff.** Garrah owns the Merchant read and picker UI. Use the existing approved-Merchant route family and page DTO conventions. `GET /api/v1/merchant/ingredients?page=0&size=20` has bounds 0+ and 1–100, stable canonical-name then UUID order, and includes an empty page with total where applicable. The registry is common and the response contains no tenant records or safety promises. The existing product write path remains the authority for ownership, null/clear and FK validation. Allow keeping an existing value or leaving a new product unmapped when the picker is unavailable. Clear requires explicit user action. No migration, seeds, stock/safety edits or new permissions are allocated.

| Review | Exact acceptance |
| --- | --- |
| Garrah | Confirm page/filter expectations and use existing product write DTO. Add provider tests for ordered and empty pages, approved/anonymous/wrong-role/pending access, and UI tests for selection, explicit clear and preserving the stored mapping on failure. |
| Elnamla | Confirm the existing approved-Merchant matcher is sufficient for the registry projection and 401/403 behavior. |
| Moayed | Maintain UUID/name semantics. Any expanded taxonomy gets a separate reviewed data packet. |

Garrah can develop the picker against a synthetic page and existing form contract. Provider activation needs the affected-owner reviews above. If rolled back before activation, the form can continue preserving its product FK as it does now.

## Remaining CORE-005 acceptance

The Phase 3 checkout, V7–V11 ledger, camera wire and recommendation v2 coordination are already on main. Current work does not activate camera or recommendations. Issue #47 remains open for operation-specific later-phase meal plans, repair/what-if, feedback/consent/reset and private workflow packets. Before allocating SQL, record Elnamla’s explicit acceptance for 24h mutation receipts, 90-day inactive pantry retention with notice, 30-day plan/feedback retention, structured-state purge on deletion and opt-out/reset behavior. Confirm Qaid’s version conflict and changed-draft confirmation semantics, and Garrah’s inventory/expiry/unit provider semantics. Record their review and require Foundation CI on each final synchronized head.

Local verification on main `2f056b5`: `uv run --project ai-service --locked pytest -q ai-service/tests scripts/tests` passed 300 tests with five optional training-dependency skips. Six picker contract tests cover the role and route metadata, populated and empty pages, invalid UUID, extra safety fields and pagination bounds. `git diff --check` passed. No backend or Flutter files changed. Review and final-head CI remain pending.
