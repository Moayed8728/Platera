# Phase 6 Cognitive coordination

Main inspected at `a6a149e`. Refs #43. Codex assisted the repository check,
implementation, synthetic regression work and documentation.

| Dependency | Recorded status |
|---|---|
| PR #138 | Merged as `a6b7689`. GitHub lists zero submitted reviews. Elnamla's later technical review is on main through PR #139 and calls for separate human confirmation. |
| Elnamla's PR #139 | Merged as `231efb4`. Confirms the original four fixes, supplies the planner oracle and reports three remaining defects. |
| Qaid's PR #140 | Merged as `a6a149e`. Supplies plain refusal wording, retained form choices, minimum-cost display and synthetic browser workflow evidence. |
| ADR 0006 and context contract | Both **Omar Qaid** and **Omar Elnamla** still owe explicit decisions. Qaid's handoff gives a proposed position only. Elnamla's handoff asks about disabled accounts, rate limits and backup retention. The lead's final architecture decision and version reservation are also outstanding. |
| Phase 6 independent studies | Matching, vision and NLP gate checks all return CLOSED. Seven proposed rules await joint decision. The protocol still requires frozen candidate/scorer and dataset identities, provenance, independent records, both signatures and the lead's one-time authorization. |

See [PR #138](https://github.com/Moayed8728/Platera/pull/138),
[Elnamla's fix review](PHASE6-FIX-REVIEW.md),
[Qaid's handoff](MKT-PHASE6-REFINEMENT.md) and
[ADR 0006](../decisions/0006-conversational-context-proposal.md).
Cross-request memory is held at the contract decision. No migration is reserved.

## Cognitive corrections on this branch

- **Planner completeness.** Run the full bounded affordable search before allocating
  remaining time and states to budget diagnosis. A feasible plan or an exhausted
  primary search skips the diagnostic. Repair and what-if reuse the same planner.
  An exact minimum is reported only when every eligible schedule was priced
  and no unresolved source or other cause invalidates the budget-only result.
- **Decimal money.** The old zero-exclusion pattern could consume the last digit
  in `RM30.0`. V5 requires the cue to start outside decimal punctuation while
  retaining real standalone exclusions such as `with 0 egg`. V4 remains
  selectable, and the existing V4 descriptor points to its original code at
  `a6b7689` through the new candidate's provenance. Java already accepted the
  amount. The Java-to-Python persistence integration case now exercises it.
- **Missing safety hint.** Failed schedules examine matching ingredient and unit
  keys across horizon-eligible offers when search encounters uncertainty.
  This preserves allergen and diet clarification alongside other evidence,
  including when stock at independent stores appears adequate but no safe
  same-store basket is known. Unknown products remain excluded.
- **Shared sentences.** The Java admission grammar now reads a bare list after
  currency and servings are removed. For a complete positive list, both services
  allow a generic chicken or ayam preference to refer to one unambiguous chicken
  entry in the authoritative catalog. They ask back about multiple entries.
  Hard requirements, exclusions and allergies still need an exact identity.
  The rule applies to the food list using the same budget and serving constraints
  even when inventory or budget later rules out a basket.

## Development verification

The independent arithmetic oracle compared 360 large synthetic kitchens (two
published seeds) and found 302 affordable plans. The merge baseline found
228/302 and missed 74. This branch found 279/302 and missed 23. Optimal results
rose from 147 to 219. The remaining misses occurred in eight-recipe kitchens
under existing limits. The normal 1,500-world invariant run and both large
cohorts report zero broken rules. These are synthetic development checks.
[Seed 20270113](../evaluation/phase6/parser-safety-v2/planner-oracle.json) and
[seed 20261229](../evaluation/phase6/parser-safety-v2/planner-oracle-second-seed.json).

The shared replay ran against an isolated Java/PostgreSQL/FastAPI stack and
matched **35/37** original outcomes and baskets (Qaid's previous receipt
reported **2/37**). All 30 budget and stock variants and the missing-ingredient,
expired-listing and small-package cases now reach the proper checks. E01 (typo)
still asks about an unknown identity. E08 still asks for explicit substitution
approval. For the same public texts, the offline V4→V5 comparison had **4→37/37**
whole requests under the explicitly documented clarification policy,
**76→109/109** annotated fields and **0→0** unsafe interpretations using its
three designated safety controls. Its whole-request score treats the E01 and
E08 clarifications as correct. The original live benchmark still counts them as
mismatches. [Per-case evidence](../evaluation/phase6/parser-safety-v2/shared-sentence-results.json).

The focused Python planner, grammar and oracle checks passed. Local Java covered
55 tests before the added shared-list test. Foundation exercises the expanded
Java-to-Python and cross-module regression checks. The original V4 snapshot
matched all eight recorded checksums. All 28 model-source and 69 frozen bundle
files matched their declarations.

## Android handoff

Built and signature-verified the debug APK at
`mobile/build/app/outputs/flutter-apk/app-debug.apk` using API origin
`http://localhost:8080`. It includes arm64-v8a, armeabi-v7a and x86_64, uses
package `com.platera.platera`, min SDK 24, target and compile SDK 36, and
declares INTERNET. It has an Android Debug certificate. Its SHA-256 is
`61e7618b0d4225cc2072f1c723a9b7334ec60b51b442eccf6e3d01da1ffe2b69`.
No release key configuration or authorized HTTPS origin was available here.
ADB listed no attached hardware. The prior tablet crash remains unverified.
See the [physical-device runbook](../ANDROID_RELEASE.md#phase-6-device-verification).

Use the [new V5 descriptor](../evaluation/phase6/parser-safety-v2/candidate.json)
to nominate the corrected live parser for Elnamla's fresh acceptance. The blind
adapter is `scripts/phase6_parser_candidate.py predict --candidate en-ms-grammar-v5-dev1`
with the approved vocabulary, blind input path and private output path. Developer
tests use only synthetic fixtures. Protected inputs and the frozen model bundle
are preserved, and neural models stay disabled.

## Remaining integration and acceptance work

- Qaid's P08 and X06 reports reflect legacy reason-code expectations on reliably
  refused plans. X04 remains a real explanation gap. An expired listing disappears
  from the available-offer snapshot. Repair can establish that it is unavailable
  from that snapshot, while a verified expiry reason needs a Merchant-authoritative
  historical status projection. The stored purchase has ID, quantity and price.
  Qaid's wording safely covers unavailable items. Coordinate the projection with
  Garrah and Qaid before changing the shared contract.
- Java remains the authoritative purchase grammar. Broader language coverage and
  actual Android phone and tablet evidence remain separate review items.
- Elnamla's handoff still calls for candidate bundle receipt, completion of the
  fresh image inventory, independent blind name/photo labels and adjudication.
  The candidate operator must confirm delivery integrity on their own machine.
  Applicable lecturer approval for pretrained academic alternatives still lacks
  a recorded decision. No model activation or issue closure is justified.
