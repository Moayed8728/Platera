# Phase 6 Cognitive acceptance preparation

Refs #43. Based on main `9b9843e` with PRs #136 and #137. Moayed Mohamed owns
the Cognitive delivery. Codex assisted implementation, development evaluation and
documentation. The corrected candidate is `en-ms-grammar-v4-dev1`.

## Findings and changes

1. The original extractor matched ingredient nouns without requiring a recognized
   scope marker. Short allergy phrases and zero-quantity exclusions could therefore
   land in the default positive-preference bucket. V4 normalizes explicit English,
   Malay and mixed safety cues before extraction, preserves source spans and keeps
   spelling uncertainty and contradictory safety statements in clarification.
   Hard exclusions and allergies suppress conflicting tastes. Java's purchase
   grammar independently refuses unverified allergy and dietary requests.
2. The original offline adapter chose the prior frozen parser while the live
   LangGraph workflow directly imported v3. Docker runs the same FastAPI factory
   as local launches. There was no injected parser or environment switch. The new
   registry pins the runtime selection in source, and the separate blind adapter
   requires a candidate name. The response rule version and source checksums
   identify the live implementation. Earlier frozen scripts and weights retain
   their identity. A promotion requires a reviewed code change to the pin.
3. Budget pruning produced no causal signal. The planner then tested whether
   *any* source was filtered and Java translated that into a generic safety
   message. A bounded diagnostic search now changes only the budget and uses
   remaining state and time limits. It never returns an over-budget draft.
   Availability and safety reasons come from unmet requirements, relevant sources
   and symbolic evidence. The optional minimum is omitted if the verified cost
   search cannot substantiate it. Java validates its shape and budget relation.
   Flutter displays the reason and minimum verified cost.
4. Java sent the previous schedule for repair only, leaving recipe what-if free
   to replace an unrelated day. It now sends the saved schedule and verifies
   every returned day against the requested change. Cart and plan confirmation
   still use the existing boundaries.

## Evidence

| Public development controls | Preserved v3 | Corrected v4 |
|---|---:|---:|
| Correct whole requests | 10/24 | 24/24 |
| Correct stated fields | 49/62 | 62/62 |
| Missed fields | 12 | 0 |
| Extra fields | 13 | 0 |
| Incorrect fields | 1 | 0 |
| Unsafe controls | 14/24 | 0/24 |

The unsafe count covers prohibited positive preferences or treating a request
expected to clarify as parsed. Three controls are exposed reviewer examples.
The other 21 are original AI-assisted synthetic development cases covering
negation, ambiguity, corrections, quantity, time and planning. A Malay speaker
has yet to review the language. These results describe inspected controls.
See [inputs and metrics](../evaluation/phase6/parser-safety-v1/metrics-v1.json).

A new seed exercised 400 synthetic kitchens through recommendations, planning,
alternatives and repair with zero broken rules. Dedicated cases cover a
RM27.00 verified minimum, missing ingredients, insufficient stock, mixed stock
and storage failures, unknown allergen/diet metadata and search limits.
Novel composition and real-world performance require independent review.
Windows picker cleanup coverage compares filesystem identity. The cleanup helper
also handles mixed path separators on Windows so it can find the picker's parent
cache. The user-facing checkout and pantry
semantics are exercised by Foundation's configured external test environment.

## Frozen vision and matching

All 69 frozen bundle files and 28 declared source files matched their hashes.
The existing local adapter keeps checksum validation, bounded JPEG/PNG decoding,
the frozen training-time crop and normalization and the rejection settings below.
The API continues to use manual camera entry. Original and transfer weights stay
disabled. Values are from the saved development receipts, with thresholds selected
on the same 619 unknown development images.

| Candidate | Known accuracy | Known coverage | Unknown accepted | MSP threshold | Temperature | CPU / CUDA median |
|---|---:|---:|---:|---:|---:|---:|
| Improved custom CNN | 98.07% | 796/1190 | 12/619 | 0.9899643659591675 | 0.75 | 6.20 / 2.94 ms |
| MobileNetV3 | 99.58% | 1189/1190 | 12/619 | 0.6737838387489319 | 0.75 | 15.22 / 20.10 ms |
| EfficientNet-B0 | 99.66% | 1174/1190 | 12/619 | 0.9890578985214233 | 0.5 | 33.91 / 27.86 ms |

CPU/CUDA latency uses the saved warmed single-image transfer adapter measurements.
The custom CNN receipt adds 20 serial measurements on one synthetic flat PNG.
It includes decoding and inference and excludes model loading.
See [custom CNN timing](../evaluation/phase6/parser-safety-v1/custom-camera-timing.json).
See [frozen vision results](../evaluation/phase6/results-v1/vision/report.json)
and [adapter benchmark](../evaluation/phase6/adapter-benchmark-v1.json).

## Acceptance dependencies

- Elnamla can review and freeze the separately declared v4 source with the
  [candidate descriptor](../evaluation/phase6/parser-safety-v1/candidate.json).
  The standalone predictor uses the same parser registry:

  ```powershell
  uv run --project ai-service --locked python scripts/phase6_parser_candidate.py predict --candidate en-ms-grammar-v4-dev1 --knowledge docs/evaluation/phase6/request-patterns-development.json --inputs <approved-blind-inputs.jsonl> --out <new-private-output.jsonl>
  ```

  Only the custodian runs that command on protected data after protocol approval
  and authorized opening. The prior declarations remain in force for their
  original candidate versions. Include the disclosed and synthetic cases in
  overlap screening and record fresh independent results.
- Qaid reviews the Flutter reason wording and optional minimum field. Elnamla
  reviews allergy/ambiguity behavior and the independent candidate freeze.
  Required owner review and Foundation govern the merge.
- ADR 0006 still records pending decisions and PR #137 had no recorded review.
  Cross-request storage awaits Qaid/Elnamla contract and privacy approval.
  Purpose-approved feedback for additional model training remains unavailable.
  Existing consented ingredient feedback, neutral defaults and opt-out remain
  available under their current contract.
- Lecturer permission for assessed pretrained alternatives and independent
  acceptance remain pending. #43 remains open. Phase 6 acceptance is partial.
