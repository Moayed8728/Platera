# Phase 6 Cognitive development handoff

Final-round study update, 29 December 2026. Continue with the
[final engineering handover](PHASE6-FINAL-ENGINEERING-ACCEPTANCE.md),
[V16 source review](PHASE6-V16-TECHNICAL-REVIEW.md) and
[activation runbook](PHASE6-ACTIVATION-RUNBOOK.md). These explain current
Flutter-to-Java-to-Python live-client verification, optimistic revisions,
PostgreSQL ownership/retention, checkout idempotency, truthful repair causes and
controlled model integration. All 476 distinct Java checks were exercised across
the ordinary and external-database runs. Frozen candidates and scientific
thresholds remain unchanged. Human/device acceptance remains separate.

Owner: Moayed Mohamed. Branch: `feature/cognitive-phase6-development`. Refs #43;
algorithm follow-up relates to #23/#24/#25/#29/#30, without reopening or closing
their historical issues. Synchronized from main `85ee3ce` (PRs #132–#135).
AI assistance: Codex implementation, experiment execution, testing and documentation;
human authorship/review remains with the responsible contributors.

**This is a feature-branch delivery, not Phase 6 acceptance or model activation.**
The lead owns PR creation, reviewers, CI acceptance, merging and issue decisions
under AGENTS.md. No agent approval, merge, issue closure or next-phase work occurred.

## Recovered progress and delivered work

| Work | Status in this delivery |
|---|---|
| Existing data, downloaded models, trained artifacts | Preserved; no interrupted training/download was left running |
| Expanded synthetic matching corpus and hard negatives | Delivered, with disclosed synthetic labels, family split and limitations |
| Frozen E5 features, ANN/DNN and classical comparisons | Trained; all seeds/curves/checkpoints retained |
| Conservative matching confidence calibration | Delivered as separate risk2 candidates; original weights unchanged |
| Custom CNN, MobileNetV3/EfficientNet transfer and OOD comparisons | Trained and measured; all candidates off |
| Classical color/texture comparator | Converged after two retained unsuccessful optimizer attempts |
| Portable blind prediction adapters and local artifact bundle | Delivered; original CNN gate retained as a baseline, not activated |
| Malay/English grammar, original evidence spans and hard negation | Implemented; broad understanding still incomplete and asks back |
| Saved-day what-if, factual repair and ranking explanations | Implemented using existing planner/workflow |
| Persistent pantry, preferences, consent, reset and transaction safety | Reused; affected regressions required, no duplicate persistence or migration |
| Arbitrary conversational memory, semantic preference propagation, learned satisfaction ranker | Not introduced without a reviewed context contract and real consented feedback |
| Larger encoders, transformer NLU/LLMs, backbone fine-tuning | Not downloaded/trained without a measured need and suitable data |
| Fresh independent evaluation and academic acceptance | External requirements; not completed by development metrics |

Results and limitations: [scientific development report](../evaluation/phase6/COGNITIVE-REPORT.md).
Concepts, source-file map, decisions and failed approaches:
[engineering study guide](../development-history/phase-6-cognitive-engineering.md).

## Files and compatibility

Runtime changes are in Python `request_language.py`, `understanding.py`,
`recommendation.py`, `planning.py`, `plan_api.py`, `workflow.py` and Java Cognitive
`RequestLanguage`, `RecommendationIntent`, `PublicRecommendations`, `MealPlanController`.
No database schema/migration or Flutter UI was added. No cart/order writer changed.

Heavy ML lives only in `ai-service/experiments/phase6/`; the service and original
training lockfiles are untouched. `predict.py` is an offline adapter, not a live
endpoint. Heads are numeric JSON; original custom-CNN checkpoints use
`torch.load(weights_only=True)`. Source cards and pinned safetensors are retained.

The existing frozen Phase 5 human-study gate correctly refuses the changed runtime.
Its protocol/signatures are unchanged. Sixteen historical scorer source files are
preserved with their original hashes in `phase5-source-preservation.zip`. Unit tests
test signing mechanics using an explicitly simulated TEMP protocol; they do not
authorize a real evaluation or change any frozen evidence.

The shared OpenAPI business/pantry/planning contracts now list Elnamla's existing
`413` body limit, protected-route `503`, and feedback `429`. The literal Merchant
picker contract test now expects the existing `503` too; no Merchant behavior or
permission changed. General JSON bodies are bounded to 64 KiB; photos to 5 MiB.
Feedback permits 30 new submissions per customer/minute; successful identical
replays remain idempotent. Qaid/Elnamla should include these documentation changes
in their normal affected-owner review.

## Recorded commands and evidence

Completed development runs are under ignored `artifacts/phase6`. Do not repeat
them simply to review this delivery. Actual results, protocols and artifact hashes
are committed under `docs/evaluation/phase6/results-v1` and `supplement-v1`.

```powershell
# Completed original commands: development-only; use a NEW output for a future reproduction.
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/train_matching.py --data docs/evaluation/phase6/matching-development-v1/dataset.json --embeddings artifacts/phase6/matching-embeddings-v1c --out artifacts/phase6/matching-run-v1
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/train_vision.py --known-membership C:/Platera-review/mendeley-v1-split-proposal/memberships.json --known-images C:/Platera-review/mendeley-v1 --unknown-membership C:/Platera-review/mendeley-v1-unknown-review/membership.json --unknown-images C:/Platera-review/mendeley-v1-unknown-review --out artifacts/phase6/vision-run-v1
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/classical_vision.py --known-membership C:/Platera-review/mendeley-v1-split-proposal/memberships.json --known-images C:/Platera-review/mendeley-v1 --unknown-membership C:/Platera-review/mendeley-v1-unknown-review/membership.json --unknown-images C:/Platera-review/mendeley-v1-unknown-review --out artifacts/phase6/classical-vision-v3
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/calibrate_matching.py --out artifacts/phase6/matching-calibration-v1
```

Initial `matching-embeddings-v1/v1b` failed on an expired implicit HF token; v1c
completed after disabling implicit authentication. Initial language receipts and
classical optimizer failures are preserved. No protected scientific run was made.

Model/runtime source commit: `bc5ea981ef82f1ad5199c34573d5541425bfbc1c`.
The [frozen declaration](../evaluation/phase6/candidate-submission-v1.json) records
14 candidate/baseline entries, fixed settings, artifact hashes and bundle checksum.
The original English baseline function body was compared against the archived
Phase 5 source and is unchanged except its private function name. This is a
developer declaration, not an independent approval.

Actual checks, final delivery commit and CI link are supplied in the branch handoff. The
following recorded evidence is already available:

- Local Python/service/scripts regression: **532 passed, 11 optional-dependency
  skips, 9 subtests passed**. Local Java clean verify: **362 tests, 0 failures/errors,
  33 environment-dependent skips** (329 executed). Foundation must exercise its
  configured external database/service checks on the pushed synchronized head.
- Legacy protected-data integrity checks **42/42**, original-model evidence checks
  **24/24**, and new published-metric/hash reconciliation passed. These are integrity
  checks, not new scientific scores or independent approvals.

- `adapter-benchmark-v1.json`: actual CPU/CUDA timings; default withheld-loading
  refusals, malformed-image refusals and zero request-derived cache writes.
- `original-matching-development-v1.json`: the unchanged original ANN/DNN on the
  new synthetic development corpus, **111/308 and 118/308**, original thresholds.
  This fills the original-model comparison without rerunning protected tests.
- `submission-adapter-smoke-v1.json`: **16/16** adapters exercised using a synthetic
  request and one approved original **TRAIN** photo. Not an accuracy experiment.
- `live-integration-v2.json`: **9/9**, live Java/PostgreSQL/FastAPI after main sync.
  Four English/Malay pairs, time/ingredient constraints and allergy clarification;
  recognition still `503`. No cart/order mutation or human-witness claim.
- `invariants-cognitive-v1.json`: **1,500 synthetic kitchens, zero broken rules**.
- `requests-cognitive-development-v2.json`: **225/257** stated fields correct,
  **38/94** full requests, 22 extra fields, **0/94** unsafe readings. Public development
  patterns are AI-assisted and await Malay review; no independent claim.

The public request-check tool reports its default DTO parser tag (`english-rules-v2`)
even for the wrapper; these receipts executed the revised
`app.understanding.understand_request`, not a frozen Phase 5 model.

Rechecking evidence without training:

```powershell
uv run --project ai-service --locked python scripts/verify_phase6_evidence.py
uv run --project ai-service --locked python -m pytest ai-service/tests scripts/tests -q -rs
uv run --project ai-service --locked python scripts/protected_data_check.py
uv run --project ai-service --locked python scripts/verify_model_evidence.py
python scripts/phase6_evaluation.py gate
# From backend: ./mvnw.cmd -B -ntp clean verify
```

Eleven legacy optional-image/ML tests skip in the lightweight service environment
because Pillow, Torch and sklearn are deliberately absent. Actual optional model
training/export replay and the sixteen adapter checks run in the isolated locked
ML environment. Backend environment-dependent external DB/service tests require
Foundation's isolated service setup; local skips must not be called passes.

The live test project is `platera-phase6-dev`, loopback port 18096, with ignored
random credentials in `artifacts/phase6/live.env`. The seed lacked an Example Pantry
pickup slot; `scripts/phase6-live-fixture.sql` supplies it only in that disposable
database. Other existing Docker projects were not stopped, reset or changed.

## Elnamla: independent candidate handoff

Local bundle: **`C:/Platera/artifacts/phase6/candidate-bundle-v4`**, about 544 MB.
It contains pinned public weights, original/calibrated heads, numeric baselines,
source cards, exact adapter source and `BUNDLE-MANIFEST.json`. It contains no
protected labels/photos or user records. Large immutable public weights may be
hard-linked locally; copy the bundle normally when transferring it to another
machine. Verify the manifest after copying. Retain the repository checkout too:
the original gate-v3 baseline and original/new NLP code live in their source paths.

The candidate submission manifest supplied with this branch is **not an approval**.
It names the source commit, all artifacts and fixed settings. Primary submissions:
`dnn-20261228-risk2-v1` and `efficientnet-b0`; ANN, MobileNet and improved custom CNN
are declared comparisons. Do not select between them using protected outcomes.

Before any protected execution, Elnamla and Moayed must resolve M2/M3/V2/V3/V4/N2/N3
in the existing draft, freeze the candidate/scorer hashes, approve the exact study
digest and record the one-time authorization. No signature was filled by this
delivery. The applicable pretrained academic permission remains unconfirmed.

Use the existing custodian tools for blind labels/declarations and overlap checks.
Compare **all** development matching text, public NLP patterns/fixtures and their
generated cases, and original/new image train/validation memberships. Developers
must never receive the fresh protected inputs or labels. The original known-test
and 200 OOD Phase 5 photos remain excluded from Phase 6 development.
The developer's image memberships are exported as hashes only in
`docs/evaluation/phase6/vision-development-hashes.json`; no old test partition is
included. `cli-adapter-smoke-v1.json` separately verifies the final bundle's NLP
JSONL command and explicit malformed-image rejection.

Only after the approved protocol has opened blind inputs, run this form once per
declared method (private working path chosen by Elnamla):

```powershell
$bundle='C:/Platera/artifacts/phase6/candidate-bundle-v4'
$work='C:/Platera-review/phase6-independent/matching-work'
uv run --project ai-service/experiments/phase6 --locked --extra vision python ai-service/experiments/phase6/predict.py --isolated --study matching --method dnn-20261228-risk2-v1 --bundle $bundle --inputs "$work/inputs.jsonl" --out "$work/dnn-20261228-risk2-v1.jsonl" --cache C:/Platera-review/phase6-public-catalog-cache --device cpu
```

Matching methods: `exact`, `alias`, `rapidfuzz`, `logistic`, `embedding`,
`ann-20261229-risk2-v1`, `dnn-20261228-risk2-v1`. Original accuracy-calibrated heads
also remain available but should only be included if declared before opening.
Rejected matching proposals emit `null`; no post-test reinterpretation into `?`
is allowed. Vague names may therefore remain a genuine limitation.

For vision, change `--study vision`, method and private work path. Methods:
`colour-texture`, `phase5-cnn-gate-v3`, `custom-improved`, `mobilenetv3`, `efficientnet-b0`.
All new vision methods use their fixed 2% development-cap softmax setting; the old
gate uses its unchanged frozen settings. Output includes both gated `answer` and
ungated `forced`. Malformed/oversized images get an explicit `unknown`, null
forced answer and `INPUT_REJECTED`; they are counted, never omitted. Unexpected
runtime or missing-file failures abort visibly instead of being relabeled.

For NLP: `--study nlp`, methods `phase5-english-parser` and `english-malay-parser`.
The fixed public nine-ingredient knowledge is bundled. Output follows the existing
protocol's fields; no proposed answer or protected metadata enters the predictor.
Each command refuses existing output. `score` and publication of aggregate results
remain Elnamla's independent responsibility under the existing protocol.

## Qaid and integration review

The customer API shapes are unchanged. Supported examples include `Bajet RM30
untuk dua orang`, the suffix `dalam 30 minit`, and a single ingredient clause such
as `tanpa brokoli`. Unsupported prose or unverified allergy/food-safety facts still
clarify. The existing manual camera path remains required; photo recognition stays
off. The broader offline language benchmark is not a promise that every sentence
is admitted by Java's narrow purchase grammar.

A day-specific recipe alternative now preserves the other saved days. Missing
listing evidence uses `UNVERIFIED_FACT`; genuine stock/price/expiry reasons remain
specific. Draft confirmation and subsequent cart/checkout revalidation still apply.
Qaid's merged screens are retained. No new Merchant implementation is requested.

## Remaining acceptance and next decisions

Issue #43 is **partially addressed**, not ready to close. Mandatory remaining
external actions: actual affected-owner/independent branch review; academic decision
on assessed pretrained alternatives; Malay phrase review; Elnamla's fresh collection,
blind labels/declarations, agreed protocol and independent one-time results; then
the lead's explicit model disposition. General team approvals are not substituted
for these exact confirmations. Existing Phase 5 provenance limitations remain.

Broader language/context and real-world OOD generalization remain measured limits.
Fresh independent results must decide whether any candidate can activate; do not
promise that development thresholds passed an unseen-data gate. No Phase 7 work,
public deployment, merge, scientific rerun, tag or activation is part of this handoff.
