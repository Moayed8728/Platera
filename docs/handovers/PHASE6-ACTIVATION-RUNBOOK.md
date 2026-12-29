# Controlled Phase 6 activation procedure

Prepared with Codex assistance. Refs #43. This procedure changes no runtime model
selection. Every new candidate is currently BLOCKED, and no acceptance is invented.

## Before a release change

Require the evaluator's aggregate report, preserved run receipt, final protocol
and data checksums, candidate/scorer hashes, per-rule decision and independent
review records. The independent labels, examples and predictions stay private.
Amendment 1 and the original thresholds apply. A score meeting every rule permits
consideration; the lead's explicit per-candidate release authorization is separate.
Retain Phase 5 failures. A rejected or blocked candidate stays disabled.

Use these exact submitted identities and unchanged settings from
`docs/evaluation/phase6/candidate-submission-v1.json`. The original v4 manifest and
transfer receipt supply exact artifact hashes. V6 uses its separate descriptor.

| Candidate | Existing frozen configuration | Intended validated boundary |
|---|---|---|
| `embedding` | E5 source revision/weights and similarity/margin settings from its submission | Bounded canonical ingredient proposal; exact/alias fallback |
| `ann-20261229-risk2-v1` | Frozen head, E5 weights and calibration file | Same canonical proposal boundary |
| `dnn-20261228-risk2-v1` | Frozen head, E5 weights and calibration file | Same canonical proposal boundary |
| `custom-improved` | Frozen custom CNN, class order, image transform, temperature and OOD threshold | Image-to-ingredient suggestion followed by customer confirmation |
| `mobilenetv3` | Frozen MobileNetV3 source and head, temperature 0.75 and threshold 0.6737838387489319 | Same confirmed image boundary |
| `efficientnet-b0` | Frozen EfficientNet-B0 source and head, temperature 0.5 and threshold 0.9890578985214233 | Same confirmed image boundary |
| `en-ms-grammar-v6-final1` | Source `11a2982`, exact closure hashes in `parser-v6-final/candidate.json` | Existing structured parser contract with Java admission/safety validation |

The submission and original head/calibration descriptors are authoritative for
every parameter. Never pick a threshold using protected outcomes. Validate files
with `phase6_reconstruct_pretrained.py` and the V6 descriptor before packaging.
Use the frozen dependency locks and declared CPU configuration; record target
hardware/latency rather than importing development GPU claims into acceptance.

## Preprocessing and safety

- E5 uses the frozen encoder's `query: ` prefix, max length 96, attention-mask mean
  pooling, L2 normalization and 384-dimensional representation. Public catalog
  caching is distinct from transient request encoding. Customer text is not a disk
  cache, analytics or training source. Preserve normalization and head class order.
- Vision uses the frozen `adapter/predict.py`, model/head descriptors and image
  transforms. Preserve EXIF orientation, RGB conversion, resizing, normalization,
  class order, temperature, threshold and unknown rejection exactly. Read no image
  before authentication, body limits and the accepted camera gate permit it.
- Model output proposes canonical ingredients. It never certifies allergens,
  freshness, amounts, stock, prices or pickup eligibility. Unknown/low-margin or
  malformed results ask for clarification or use the existing fallback.
- Preserve Java's exact allocation evidence, authoritative product references,
  independent constraints and transaction checks. `RecommendationClient` currently
  requires EXACT listing allocation evidence. A semantic name proposal must not
  replace that exact ingredient/listing/quantity validation.
- Confirm recognized ingredients explicitly in Flutter. Camera denial, timeout,
  unknown images and disabled service keep the manual picker available.

## Runtime wiring and flags

The production service deliberately excludes neural weights and optional ML
dependencies today. There is **no implemented production neural enable flag**.
The existing model-off tests enforce that state. Acceptance is required before a
focused runtime activation integration change can introduce an accepted loader,
bounded API adapter, artifact mount and default-off per-model flag. That change
must document its actual flag name and independent reviews before release.
The offline `adapter/predict.py --isolated` runner is an evaluation tool, without
a production endpoint or activation authority. Starting it is not deployment.

For accepted V6, the controlled activation change adds V6 to the parser registry,
pins `LIVE_PARSER` to V6 and updates tests that intentionally name the live pin.
Rebuild both service images and run the existing Java admission/contract and
language/safety/memory regressions. Preserve the V5 source for rollback.

Conversation memory has an implemented independent flag,
`CONVERSATION_MEMORY_ENABLED`, default false. Enable only after Moayed's personal
V16 approval, controller/security and customer acceptance, and explicit lead
release authorization. Neither a model score nor memory consent grants release
authorization. Consent still defaults off for each customer after runtime enablement.

## Regression and rollback

For each accepted activation, require all four Foundation jobs on the synchronized
head and actual live tests for English/Malay/mixed constraints, unknown inputs,
allergy/diet preservation, unit/stock/price changes, pantry, saved-plan repair,
what-if, quote/cart revision/confirmation, checkout and retry rollback. Test missing
and corrupt artifact handling, timeouts, unknown-image fallback, concurrency and
bounded laptop memory. Java must refuse a result that fails authoritative validation.
Customer/API schemas and Flutter manual fallback remain compatible.

Record the accepted artifact hashes, release commit, image identity, actual flag
settings and tests. Keep the previous deterministic images and their configuration.
If the new path fails, disable its flag and deploy the previous verified image;
for V6 restore the prior V5 code pin and rebuild. Verify readiness, deterministic
recommendations, manual camera entry and cart/checkout after rollback. Rollback
does not reverse V16 migrations or erase customer data. Disabling memory's runtime
flag does not substitute for consent withdrawal or deletion; retention still runs.

If every candidate is rejected, preserve fallbacks and report the actual scientific
outcome. Phase 6 closure requires honest evidence and approved scope, without
forcing a failed model into production. No Phase 7 training is authorized here.
