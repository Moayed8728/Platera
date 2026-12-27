# Matching adjudication and validation handoff

Refs #24, #40 and #42. This run covers the 212 v0.2 items. Garrah Thabit completed Sheet A using Omar Elnamla's laptop, as confirmed by Moayed Mohamed. The browser retained Elnamla's annotator ID. Omar Qaid completed Sheet B. The original submissions stay intact in private review storage. The comparison uses Garrah's corrected attribution and the uncertainty markers he supplied separately. AI prepared recommendations for the 40 flagged cases. Moayed personally reviewed and approved all 40. This was AI-assisted adjudication with a human decision, and is separate from the independent first-pass labels.

| Agreement before adjudication | Count | Raw agreement | Cohen's kappa |
| --- | ---: | ---: | ---: |
| All items | 202/212 | 95.28% | 0.9492 |
| Guidelines examples excluded | 171/179 | 95.53% | 0.9530 |
| Guidelines examples and exact vocabulary names excluded | 134/141 | 95.04% | 0.9467 |

The 40 decisions covered 10 disagreements and 30 agreed items marked uncertain by at least one person. They changed 15 labels from the v0.2 draft, including 10 training, two validation and three held-out labels. All 212 mentions, all 48 canonical ingredients and the original split membership are preserved. The audit passed with zero errors. It reported the existing cross-split lexical overlap for chicken, fresh and milk.

## Development refit

Ten changed training targets justify refitting. Run the existing fixed CPU trainer with the lead-approved candidate inputs in version `0.3.0-rc.1`:

```powershell
uv run --project ai-service/training --locked python ai-service/training/train_matching.py --adjudicated-preview --data <private-preview-inputs> --out <new-private-artifact-folder>
```

The 707 train pairs fit the models and the 209 validation pairs select checkpoints and thresholds. Train-only feature scaling and disjoint group validation are preserved. ANN validation pair F1 was 0.5366 and DNN F1 was 0.5660. The selected DNN trailed the best conventional baseline, RapidFuzz, on these validation pairs. Both saved JSON models passed numerical inference replay. The model manifest hash is `16032c0a9b12181a912aa9a188ed76d2abb04198ba43a85f4318315d4d56f8bf`. The preview refuses final scoring. No held-out pair file was written or consumed, no test was scored and no production model was activated. The original models remain available.

## Release handoff

The 40 approved decisions and technical preview are staged privately. The regular release command still rejects the run because the existing personal attestations are blank. Once Garrah, Qaid and Moayed provide their own entries, validate and freeze the new release with the existing `annotation_review.py release` workflow. Before promoting the preview artifacts, compare the final train and validation pair hashes to the preview and require parity. The held-out scope and final protocol authorization remain separate. #24 and #42 remain partial, and #40 is already closed on GitHub with the final release criteria still pending.

On main `de24d7a`, the runtime and scripts suites passed 310 tests with seven optional-dependency skips. The annotation, dataset, baseline and final protocol suites in the training environment passed 43 tests. All 24 existing model-evidence checks passed. Running preview mode with `--final` returned an error before creating an output directory.

## v0.3.0 dataset freeze

The team completed the personal declarations. Qaid's role acceptance date was transcribed as 25 December 2026 from the existing [review record](../evaluation/matching/HUMAN_REVIEW.md). The submitted attestation and annotations were preserved.

The standard release command froze v0.3.0 privately with 126 train, 43 validation and 43 held-out items. Manifest SHA-256 is `7c4349e5cd09cb3fa6b6b74f43fd460c7a96c8d1a3623c8ced5e930016879939`. The audit passed with the expected shared lexical tokens warning. Train and validation pair files and split hashes matched the saved ANN/DNN run, so no additional refit was needed. The authoritative dataset, review, datasheet and splits remain in private custody. No held-out scorer ran and the final protocol still requires authorization.

## Metadata reconciliation — 28 December 2026

The freeze paragraph above reports completed personal declarations. A focused inspection found complete machine fields but retained pending comments, owner-verification requirements in the imported sheets, and personalAttestationPending=true in the A-attribution provenance. This handover alone does not resolve those conflicting records. See [the evidence and append-only reconciliation procedure](../evaluation/phase5/REVIEW-METADATA-RECONCILIATION.md). Preserve the frozen release unchanged; link existing personal confirmations first and obtain only genuinely missing ones. No experiment or annotation was repeated.
