# Phase 6 language/context delivery

Owner: Moayed Mohamed. Branch `feature/cognitive-phase6-language-context`, based
on merged main `7efb24d` / PR #136. Refs #43 (partial); no issue closure or model
activation. Codex assisted implementation, controls, execution and documentation.
Human lead owns PR creation, reviewers, merging and acceptance under AGENTS.md.

## Implemented and measured

- Separately versioned **`en-ms-grammar-v3-dev1`** in `app/understanding_v3.py`.
  Frozen old parser/normalizer and all original candidate source hashes remain
  unchanged. No ANN/DNN, E5, CNN or transfer weights were trained, recalibrated,
  replaced or activated. No protected examples/results were used.
- Closed EN/MS sentence rewrites, original-span provenance, explicit **single-text**
  scalar corrections, positive/negative allergy scope and conservative ambiguity
  handling. Unmarked conflicts, invalid corrections and safety retractions ask back.
- Independent Java multi-clause admission and response equality for soft preference
  IDs, alongside existing budget, servings, time, required/excluded IDs and checkout
  validation. Public JSON shapes do not change. Existing legacy admission remains.
- Current request preferences influence existing fuzzy ranking only for that
  response. Existing consented feedback policy is unchanged. Explanations identify
  neutral/request/saved-feedback/combined fit without claiming satisfaction accuracy.
- LangGraph integration, snapshot/pantry confirmation and multi-day routing reuse
  existing components. No memory, new table/migration, cart/order writer or Flutter
  screen was added.

Public development-pattern results: **92/94** whole requests (old saved receipt
38/94), **257/257** stated fields (225/257), **0** extra fields (22), **0/94** unsafe
readings by that checker. These patterns were inspected during development: this
is **not independent evaluation**. Two `not vegan` cases deliberately ask back.
Native Malay review and independent fresh NLP acceptance remain outstanding.

Actual local checks:

- Python service/scripts: **571 passed, 11 optional-dependency skips, 9 subtests**.
- Java clean verify: **398 tests, 0 failures/errors, 34 environment-dependent skips**
  (364 executed). Foundation's configured external PostgreSQL/private-service job
  must run the new mixed-language persistence integration case.
- New live loopback Java/PostgreSQL/FastAPI controls: **9/9**, including unchanged
  learning consent/state after textual preferences. No human-witness claim.
- Frozen source integrity is tested against `candidate-submission-v1.json`;
  protected-data/model-integrity checks must remain passing at handoff.

Reports: [results and limits](../evaluation/phase6/language-context-v1/REPORT.md),
[actual metrics](../evaluation/phase6/language-context-v1/metrics.json),
[live controls](../evaluation/phase6/language-context-v1/live-integration.json),
[technical study notes](../development-history/phase-6-language-and-context.md).
The new candidate descriptor, public input hashes and original frozen-bundle
preservation receipt are in that same report directory; none modifies an old
declaration or grants independent acceptance.
Final commit and Foundation URL are supplied in the branch handoff.

## Qaid: concrete integration review

Review the one changed description in `docs/contracts/business-draft.openapi.yaml`
and the Java/Python evidence semantics. No Flutter change is implemented here.
Examples for the existing version-2 recommendation request:

```text
RM30 for two with broccoli
Bajet RM20 untuk dua orang; guna dada ayam; tanpa kubis bunga; dalam 30 minit; sebenarnya RM30
RM10 for two; actually RM30
RM30 for three; actually for two
```

Clarifications still route uncertain allergy facts, raw pantry quantities and
multiple days to their existing workflows. Java admits a safe subset of the
offline parser's forms; it does not trust Python to invent a preference or complete
an ambiguous ingredient group. Explanations remain bounded to 500 characters.
The camera remains on manual entry. Request preferences never create learning
consent, feedback or hidden conversation state.

## Elnamla: privacy and independent evaluation review

Review soft-preference equality and the unchanged consent/withdrawal/reset/replay
boundaries. The new PostgreSQL integration case checks that a multilingual corrected
request creates no `feedback_event`. Existing independent model declarations and
protocols were not edited. Old adapters still call the frozen old parser. Do not
replace an already frozen candidate with this version implicitly.

If this new deterministic candidate is included in an independent study, declare
its final source commit/hash and vocabulary **before** approving/opening that study.
New prediction command, for the custodian only after approved opening:

```powershell
uv run --project ai-service --locked python scripts/phase6_language_refinement.py predict --inputs C:/Platera-review/phase6-independent/nlp-work/inputs.jsonl --knowledge docs/evaluation/phase6/request-patterns-development.json --out C:/Platera-review/phase6-independent/nlp-work/en-ms-grammar-v3-dev1.jsonl
```

It accepts blind `id`/`text` rows only and refuses existing output. It reads no
database, retains no memory, and needs no neural model download. Model developers
must not run it on protected material. The approved study's existing freeze/open/
score tools, human records and one-time boundaries remain controlling.

## Memory decision and feedback-data dependency

**No reviewed conversational-memory contract exists.** The user's requirement was
to implement memory only through reviewed architecture, persistence and privacy
contracts. Therefore this branch delivers the concrete
[ADR 0006](../decisions/0006-conversational-context-proposal.md),
[contract review packet](../contracts/COGNITIVE_CONTEXT_PROPOSAL.md) and
[synthetic review scenarios](../contracts/fixtures/phase6-context-review.json)
without implementing endpoints, storage or a client cache. All review/approval
fields are honestly pending; examples are not signatures or executed acceptance.

Qaid needs to decide confirmation/expiry/reset UX and DTOs. Elnamla needs to decide
separate consent, sensitive codes, retention, ownership and deletion/race semantics.
Moayed records the final architecture and reserves a migration only after those
decisions. The lead coordinates those human reviews. No Flyway version is assumed.

No research-approved customer feedback dataset was supplied or inspected. Current
in-product personalization still uses genuine explicit feedback through the
existing consented path. A new trained ranker/generalization claim is blocked on
suitable purpose-approved data and an agreed evaluation plan. Synthetic controls
verify behavior; they do not represent customer learning or satisfaction results.

## Reproduction and delivery checks

Completed new benchmark (do not overwrite/repeat merely to review):

```powershell
uv run --project ai-service --locked python scripts/phase6_language_refinement.py benchmark --patterns docs/evaluation/phase6/request-patterns-development.json --baseline docs/evaluation/phase6/requests-cognitive-development-v2.json --out docs/evaluation/phase6/language-context-v1/metrics.json
```

Affected checks:

```powershell
uv run --project ai-service --locked python -m pytest ai-service/tests scripts/tests -q -rs
uv run --project ai-service --locked python scripts/protected_data_check.py
uv run --project ai-service --locked python scripts/verify_model_evidence.py
# From backend: ./mvnw.cmd -B -ntp clean verify
```

Live controls used the **new isolated** project `platera-phase6-language`, port
18097, ignored random environment `artifacts/phase6/language-context/live.env` and
the existing synthetic pickup fixture. Other Docker projects and all existing
training artifacts were preserved. Foundation must pass on the final synchronized
head; human branch review and the memory decisions above remain external actions.
No merge, approval, issue closure or Phase 7 work is performed by this delivery.
