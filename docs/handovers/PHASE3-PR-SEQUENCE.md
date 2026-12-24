# Remaining Phase 3 integration

Main inspected at `7fb3a17`. [PR #64](https://github.com/Moayed8728/Platera/pull/64) landed CORE-005 and the V7–V11 reservations at `6483085`. [PR #65](https://github.com/Moayed8728/Platera/pull/65) landed the stacked ANN/DNN, knowledge, search, fuzzy ranking, CNN pipeline and request refinements at `9a140ac`. [PR #66](https://github.com/Moayed8728/Platera/pull/66) landed the postfix/budget corrections, annotation package, dataset audit and preliminary experiment evidence at `7fb3a17`. The ledger is merged. This does not establish deployed SQL or completion of #47.

## Remote branch audit

| Remote branch | Result against main |
|---|---|
| `feature/cognitive-COG-005` `d437cae` | Ancestor of main. Preliminary ANN/DNN and saved artifacts are included. |
| `feature/cognitive-COG-007` `81ef804` | Ancestor of main. Knowledge/rules included. |
| `feature/cognitive-COG-008` `10cdc5b` | Ancestor of main. Search included. |
| `feature/cognitive-COG-009` `5fc3335` | Ancestor of main. Fuzzy inference included. |
| `feature/cognitive-COG-006` `95fd0b1` | Ancestor of main. CNN pipeline included. |
| `docs/cognitive-eval-preparation` `92f28d5` | Different ancestry. Trial merge tree is byte-for-byte identical to main. The annotation material already landed through #66. |
| `feature/cognitive-COG-001-constraint-regressions` `c30202e` | Different ancestry. Trial merge tree is identical to main. The same correction already landed through #66. |
| `feature/cognitive-phase3-standalone` `2013605` | Historical aggregate. Trial merge tree is identical to main, so its apparent three-dot diff adds no work. |
| `feature/cognitive-COG-006-mendeley` | The only remaining Cognitive delta. The same branch includes the trained checkpoint and unknown-validation tooling. Latest main was merged cleanly into it. |
| `feature/administration-ADM-003-ui` `277deee` | The sole remaining Administration delta. One line adds run spacing to wrapped filter chips, alongside evidence and handover updates. Trial merge is clean. |

Branches deleted remotely before this audit include the merged CORE-005, NLP refinement and blocker-resolution branches. No published branch was deleted or rewritten by the consolidation. The GitHub API returned no open PRs during inspection.

## Review and merge order

**1. Train and verify the six-class CNN and prepare rejection calibration**

[Create PR from `feature/cognitive-COG-006-mendeley` to `main`](https://github.com/Moayed8728/Platera/compare/main...feature/cognitive-COG-006-mendeley?expand=1)

> Add the frozen six-class Mendeley CNN checkpoint, training curves, known-class validation and CPU verification. Prepare the audited unknown-validation pool, approval-gated threshold runner and fail-closed inference behavior. Preserve the ANN/DNN artifacts, test isolation and normal runtime dependencies. The model's 97.98% accuracy is known-class development validation. Refs #25, #40 and #42.

Elnamla independently reviews the model, data and calibration boundary. Garrah reviews class/catalog semantics and Qaid reviews confirmation behavior. The approved known-class training and the proposed unknown-validation pool are distinct decisions. Unknown-pool approval, actual rejection calibration, independent OOD/final held-out scoring and human annotation remain outstanding. Keep #25/#42 open as applicable.

**2. Fix wrapped Administration filters and retain UI evidence**

[Create PR from `feature/administration-ADM-003-ui` to `main`](https://github.com/Moayed8728/Platera/compare/main...feature/administration-ADM-003-ui?expand=1)

> Add vertical spacing when Administration filter chips wrap and retain the live UI evidence and handover update. This is the single unmerged follow-up to #61. Refs #39.

Omar Elnamla owns this branch. An independent human reviews the change, with Qaid reviewing affected shared UI behavior if needed. The branch remains unchanged by this audit. The lead/Elnamla can update its head against main before final review. The PR has no dependency on the CNN; these two reviews can run in parallel. Keep the UI evidence separate from model review and preserve Administration ownership. The lead opens both PRs and requires independent review and all four Foundation jobs on their synchronized final heads.

## Verification

- The reconciled CNN branch passed 250 Python tests and 12 explicit CPU/CUDA pipeline and calibration-gate checks. The CPU replay used 50 known validation images, verified checkpoint restore and abstention, and rejected malformed bytes. No held-out or unknown prediction scoring ran. The CNN checkpoint matched its manifest checksum and all four ANN/DNN artifacts matched main byte for byte.
- The Administration trial merge passed Flutter analysis and all 66 Flutter tests. The only runtime diff was wrapped chip spacing. Both trial merges were conflict-free. Neither delta changes Java, SQL, the Compose topology or deployed OpenAPI contracts. GitHub recorded green Backend, Cognitive and OpenAPI, Mobile and Compose jobs for merged PRs #64–#66. New PRs require their own final-head runs.
