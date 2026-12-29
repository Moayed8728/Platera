# Phase 6 schedule completeness and memory decisions

Refs #43. Codex assisted implementation, public synthetic comparisons and documentation.
The baseline is commit `1408da2`; current main was synchronized through `d5a2d62`.

## Search algorithm and remaining bounds

Fresh plans enumerate combinations with replacement because every meal uses the
same servings and all admitted sources cover the final meal. Eight recipes and
three days produce 120 combinations. Repair enumerates ordered products to
preserve day identity and prioritizes the original schedule. Fixed-day what-if
requests preserve their explicit day choices. Each schedule uses the existing
bounded whole-package single-store basket search, including safety, pantry,
stock, quantity and budget validation.

The old outer cutoff stopped after 64 schedules regardless of remaining resources.
Removing that cutoff allows the remaining schedules to use the existing shared
20,000-state budget and wall deadline. Enumeration remains lazy. No additional
search budget, pruning assumption, source substitution or relaxed constraint is
introduced. This also applies to repair and what-if through their common planner.

The state and time limits still bound completeness. A feasible result can have
`complete=false`, meaning its cost is unproven. When no plan has been found and a
search limit was reached, the result is `INCOMPLETE` with `SEARCH_LIMIT`, without
a proven minimum budget. Only exhausted complete searches can produce
`INFEASIBLE`; unknown safety/storage evidence instead requires clarification.
Diagnostic searches run after the affordable search and share its remaining budget.

The regression with eight duplicate recipes checks completion beyond schedule 64.
Its one-state variant checks that exhaustion cannot become a claim of infeasibility.
`scripts/phase6_schedule_comparison.py` compares the old implementation and current
planner with an independent exhaustive arithmetic oracle on the original 360
synthetic kitchens, recording latency, optimality, misses and constraint violations.
The exhaustive oracle is for manageable fixtures and has no production deadline.
Timing values represent this machine and workload and include ordinary runtime noise.

The paired result found **302/302** affordable plans, up from **279/302**. All
23 prior misses were removed. Oracle-optimal results rose from **219 to 250**.
Both versions had zero broken rules. Median planner latency rose from **268.8 ms
to 390.7 ms**, p95 from **616.5 ms to 652.8 ms**. Maximum measured latency was
1023.3 ms versus 1014.2 ms. Both used the same 20,000-state and five-second limits.
These are development measurements on disclosed synthetic cases, with baseline
run before current for each case. A further 100-world invariant run reported zero
violations. Production defaults retain the existing two-second deadline.
This establishes completeness on these cases only. Remaining cost suboptimality
and larger or slower environments still require honest bounded-search outcomes.

Local verification passed 417 Cognitive tests and 203 script tests, with 11 skips
and nine subtests. The first full-suite command ran from the repository root and
failed import collection. Rerunning from the documented `ai-service` directory
passed. Targeted planning tests had also passed before the complete suite.
[Paired receipt](../evaluation/phase6/parser-safety-v2/schedule-comparison.json)
and [invariant receipt](../evaluation/phase6/parser-safety-v2/planner-unified-limits.json).

## Shared sentence requirements

E01 contains `chikcen`, without a canonical alias in the admitted vocabulary.
Its expected recommendation depends on a typo interpretation. Clarification is
safe and consistent with V3-01's ambiguity rule. It remains a language coverage
miss under the original scenario's expected result, with no claimed recommendation.
E08 says broccoli can be replaced, without accepting a specific curated replacement
and its condition. Its recommendation expectation conflicts with the explicit
recipe/ingredient/condition confirmation boundary in the Phase 4 contract.
Clarification preserves that boundary. The original scenario evidence is preserved.

## Revised conversational memory review packet

The lead reports earlier teammate approval and selected exact normalized allergy
codes on 29 December 2026. The revised ADR/customer contract now records separate
explicit consent, 30-minute idle expiry, two-hour absolute retention, maximum three
contexts, immediate reset/deletion, preserved hard restrictions and independent
Java safety validation. Raw medical statements must never be stored.

The lead explicitly requires Qaid and Elnamla approval of this revised contract
before shared persistence and integration implementation. Their previous reported
approvals are not represented as approval of the new revision. Human lead
coordination remains required. The concrete review requests are:

- Qaid reviews the three-context picker, normalized-code display, confirmation,
  reset/expiry UX, sentence-to-proposal operation and recommendation versioning.
- Elnamla reviews sensitive-code consent, authorization, generation/revision races,
  deletion, backup retention, disabled accounts, rate limits and expired-context
  disclosure. Qaid proposes 404 for missing/foreign/expired while ADR says 410 for
  expired. Resolve this conflict explicitly.
  His subsequently merged privacy proposal in PR #143 (`1d393c4`) retains no
  allergy/diet names and proposes different replay semantics. Those choices
  conflict with the lead-selected normalized-code design and the current
  idempotency proposal. Its approval table also remains pending. Elnamla's formal
  PR #144 approval of `e7c81b9` is recorded as code-review evidence, with no
  accompanying specific resolution of these contract conflicts.
- Moayed confirms the final DTOs and Java controller allocation with the owners.
  Elnamla owns the store, consent and deletion. Rescan migration heads and merge a
  reservation before SQL. Main currently has V1 through V15; V16 is a candidate
  allocation only, with no reservation or SQL created by this change.

Suggested owner response: “I approve the revised ADR 0006 and customer contract
with exact normalized allergy codes, separate consent, 30-minute idle/two-hour
absolute expiry and maximum three contexts. My decisions on the listed open
questions are [explicit decisions].” Each owner must provide their own response.
No messages or approvals have been posted on another person's behalf.

Frozen neural candidates and activation controls are outside this change.

## Conversational implementation and budget proof follow-up

The [final integration report](../handovers/PHASE6-INTEGRATION-FINAL.md) records
the V15-to-V16 live upgrade, Flutter client compatibility, storage/security checks,
UNCHANGED semantics, pending-message validation and current activation boundaries.

The lead subsequently confirms all owners' design agreement, selects Moayed for
the Java controller/Python processor, and allocates Elnamla the transactional
store/security implementation. V16 reservation is PR #147. The
[implementation study and integration handover](../handovers/PHASE6-CONVERSATION-COGNITIVE.md)
documents typed context merging, pending safety questions, revision/generation
checks, default-off activation, fresh marketplace validation and ownership tests.
It also explains preserving a primary infeasibility proof when a separate
minimum-budget diagnostic is capped, with 18 new exhaustive-reference cases.
