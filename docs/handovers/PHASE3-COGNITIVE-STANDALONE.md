# Phase 3 standalone Cognitive delivery

Moayed Mohamed, 25 December 2026. Aggregate branch `feature/cognitive-phase3-standalone`;
main inspected through `d6a89d6` (PR #62). This packet supersedes earlier implementation
limits while retaining their dated evidence. **Phase 3 is not complete.** No Phase 4 work,
production recommendation endpoint, database access from Python or teammate writer was added.
Codex assisted implementation, experiments, documentation and verification; Moayed retains
human authorship/accountability and required assessed AI-use disclosures.

## Review increments and acceptance

Branches are stacked in this order; the human lead creates the scoped PRs and chooses bases.
All heads are synchronized with inspected main before push; final head hashes are in delivery.

| Branch | Related issue | Delivered | Remaining acceptance / coverage |
|---|---|---|---|
| `feature/cognitive-COG-005` | #24 | Trained ANN/DNN, native checkpoints, verified CPU JSON inference, reproducible training | Partial: independent labels, held-out comparison, production acceptance |
| `feature/cognitive-COG-007` | #26 | Typed knowledge edges, reverse discovery, exact scaling, hard rules, directed substitutions with consent | Partial: authoritative supplemental safety metadata and live contract review |
| `feature/cognitive-COG-008` | #27 | Whole-package single-store exhaustive/greedy/A*/branch-and-bound, independent allocation audit | Partial: live snapshot/handoff acceptance; no reservation writer |
| `feature/cognitive-COG-009` | #28 | Six-feature Mamdani inference, memberships/rules/centroid evidence and weighted baseline | Partial: independent preference assessment and live result wire/UI |
| `feature/cognitive-COG-006` | #25 | Custom CNN training/checkpoint/calibration/unknown-inference pipeline; licensed candidate review | Partial: approved real images/classes/splits, trained food model and final comparison |
| `feature/cognitive-COG-001-refinements` | #23 | Required ingredients, meal counts, serving/time/pantry grammar, unresolved hard evidence, allergy declaration status | Partial: independent language evaluation, Java wire and Qaid's clarification UI |
| `docs/core-CORE-005-adm-coordination` | #47; historical #39/#40 | Migration reservation packet, minimal profile proposal, existing ADM API/count reconciliation, dataset decisions | Partial: human merge, affected owner acceptance and Elnamla implementation/security review |
| `feature/cognitive-phase3-standalone` | #23–#28, #47 | Combined compatibility evidence and scenario-driven postfix/shortfall corrections | Partial: all live/final acceptance dependencies below |

Each component has its own COG handover. Aggregate is a review/test convenience, not a
substitute for independent review or automatic issue closure. No PR, reviewer, merge or issue
operation is performed by this handoff; normal human delivery policy applies.

Synchronized pushed review heads (all contain main `d6a89d6`):

| Branch link | Commit |
|---|---|
| [COG-005](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-005) | `e6ccbcd7a333e39b8ba4ae4d9be47ae874666a4c` |
| [COG-007](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-007) | `4b1385cde2ca82807ca6d685ddfdd3388f4cde0e` |
| [COG-008](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-008) | `1bb5451c21f7639a29792cc8ccb001fb16068c73` |
| [COG-009](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-009) | `661471ef8bbb9d19c925837ce215aa3a8aedf51d` |
| [COG-006](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-006) | `ab933eff3d882c30270cbad8c6b9235ceeba8cde` |
| [COG-001 refinements](https://github.com/Moayed8728/Platera/tree/feature/cognitive-COG-001-refinements) | `590c304852d99ba6b0a9ef0b641df8237c38bd0f` |
| [Administration coordination](https://github.com/Moayed8728/Platera/tree/docs/core-CORE-005-adm-coordination) | `334f8bd6c44d036aa7fc9d208a293233f168c8c6` |

Aggregate correction commit `14a80d7` and subsequent ancestry-only merges retain the exact
verified implementation tree. The final aggregate delivery commit includes this handover;
its hash is reported to the lead after push rather than embedding a self-referential hash here.

## Model and algorithm evidence

The lead-approved v0.2 family splits provide 707 train and 209 validation pairs. Train-only
normalization and validation threshold selection preserve the untouched held-out test boundary.
ANN 523→32→1 validation F1 **.6122**, DNN 523→64→32→16→1 **.5818**; logistic baseline
**.6316** remains better. Do not claim neural superiority or final assessed accuracy. Native
checkpoint restore and exported inference agree within 1.8e-7. No Torch runtime dependency
was introduced. Artifacts and exact hardware/training outcomes: `models/matching-v0.1/RESULTS.md`.
Actual RTX 3050 Ti CUDA optimizer execution was verified; CPU was faster for these tabular models.

CNN is a 40,552-parameter custom eight-class network with real optimizer/checkpoint/validation
calibration code, train-only augmentation, bounded transient image processing and unknown
rejection. Ten CPU/CUDA pipeline checks passed, including deterministic CUDA batch-16 backprop
(131,380,224 peak allocated bytes). The published smoke report uses **44 generated noise
images**, two CPU epochs and no test scoring; no real ingredient recognition result is claimed.
No source images were downloaded. [Dataset review](COG-006-DATASET-REVIEW.md) records Mendeley
CC BY candidates and class/session/privacy/attribution caveats. Source/class approval remains open.

Knowledge reasoning uses exact rational amounts, directed reviewed substitutions and explicit
user/condition consent. Missing dietary/allergen facts remain unknown. Authoritative mapping
overrides neural similarity. Search conserves whole packages, pantry and leftovers, enforces
stock/budget/required ingredients and independently audits returned allocations. A* currently
uses h=0; bounded incomplete runs never claim optimality/infeasibility. Fuzzy output ranks only
audited feasible candidates; mixed signals and ties are retained without superiority claims.

Elnamla's newly merged draft runner exposed postfix restriction parsing and missing budget
shortfall evidence. Aggregate fixes retain `peanut allergy`/`eggs to avoid` as HARD restrictions
requiring clarification. Budget failure can report an exact shortfall only when a bounded exact
diagnostic proves it using the remaining limits and the same stock/safety/consent constraints.
It returns no over-budget basket and does not relax the original request. A one-cent regression
checks RM13.49 against the RM13.50 optimum. These are Phase 3 correctness/evidence fixes.

Latest development runner: **25/25 engine, 38/38 requests, 37/37 basket cases**. Independent
150-case exhaustive oracle comparison: A* and branch-and-bound each **150/150**; greedy agrees
135, costs more on 14 and misses one (maximum gap 590 cents). All are synthetic development
results, not independent held-out user outcomes. Reports preserve source hashes/dirty-tree
status honestly; older experiments remain dated rather than silently overwritten.

## Checks and synchronization

- `uv --directory ai-service run --locked pytest -q`: **241 passed** after latest main and corrections.
- From `ai-service/training`, `uv run --locked --with pytest==9.1.1 python -m pytest checks/cnn_pipeline.py -q`:
  **10 passed**, including CPU restore and actual CUDA optimizer step.
- Training environment `python -m pytest ../../scripts/tests -q`: **27 passed**.
- `scripts/matching_baselines.py --neural .. --out ../experiments/neural-validation-replay-v0.1.json`:
  six validation baselines completed; ANN/DNN reproduce frozen metrics; no held-out scoring.
- `flutter pub get --enforce-lockfile`; `dart format --output=none --set-exit-if-changed lib test tool`:
  success, 46 files / zero changes. `flutter analyze --no-pub`: no issues. `flutter test --no-pub`:
  **66 passed** on combined current-main code.
- Administration coordination contract-only worktree: **101 passed** before final main sync;
  aggregate 241 includes its three additional contract checks and new main tests.
- Backend `mvnw.cmd -B -ntp clean verify` with isolated PostgreSQL 17 / authenticated FastAPI
  integration environment: **152 tests, zero failures/errors/skips; BUILD SUCCESS**.
- Isolated Compose project `platera-cog-final`: `config --quiet`, `up --build -d`,
  `scripts/smoke_stack.py --origin http://127.0.0.1:18087 --exercise-failure` and
  `scripts/validate_browse_contract.py --origin http://127.0.0.1:18087`: **passed**. Confirmed
  health, migrations/seed, authenticated readiness, fail-closed Python outage/recovery and live
  browse/identity/authorization/development-CORS contracts. This exercises existing live APIs,
  not an unimplemented live recommendation endpoint.
- Maven bootstrap helper: native Windows invocation could not locate POSIX `sh` (four setup
  errors); reran unchanged `scripts/test_maven_bootstrap.py` in the built Linux Python image
  with read-only repository mount: **4 passed**. No application change was needed.

Full authored diff and whitespace checks are inspected before commit/push; model artifacts are
verified by checksum/dimension/finite-value/native-vs-export checks. DATA_CONTRACTS had one
main/coordination conflict: individually retained preliminary matching approval and development
eight-class/second-annotator decisions. No entire side was accepted blindly. Other owner code
and Elnamla's reports/scripts were preserved. Four Foundation jobs on the final synchronized
head and independent human review remain required; local checks are not CI acceptance.

## Exact outstanding dependencies

| Owner | Missing dependency / next action |
|---|---|
| Moayed / affected owners | Merge/review #47 wire/privacy decisions, internal safety metadata representation, real class/source mapping and final frozen evaluation protocol |
| Moayed / human lead | Review scoped branches, create PRs, coordinate independent review/final-head CI and decide acceptance; no premature Phase 3 closure |
| Elnamla | Independent evaluation/label protocol, real-image manifests/sessions, account controls/token revocation/profile implementation after agreed allocation/fields; independent security acceptance still required |
| Qaid | Accept/decline nominated second blinded annotator role; label independently and record actual blindness; customer AI confirmation/clarification UI, saved orders/checkout and customer password link |
| Garrah | Review/replace 43 non-catalog experimental ingredients and authoritative safety/mapping metadata; stock reservation/fulfillment and merchant password link |

The [coordination packet](ADM-003-COORDINATION.md) reserves V7 account controls/token version
and conditional V8 display name **effective after the ledger is merged**, with no SQL authored.
Optional trimmed displayName (1–80 Unicode characters) is a concrete proposal awaiting affected
owner agreement. Two dashboard counts reflect existing active stores/available listings; they do
not fabricate completed orders or savings. Elnamla's UI branch already merged in PR #61; PR #62
adds evaluation tooling. Source inspection is not independent human security approval.

Synthetic snapshots/test doubles establish standalone behavior and component compatibility.
They do not establish live recommendation transport, transactional reservations, checkout,
production image inference, final ANN/DNN/CNN comparison or human acceptance. Continue those
owner tasks through their own scopes. Rollback of this delivery is code/docs/artifact reversion;
no database migration is included. Stop after pushed branch handoff under repository policy.
