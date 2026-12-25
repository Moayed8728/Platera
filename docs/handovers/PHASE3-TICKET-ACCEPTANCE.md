# Phase 3 tickets: evidence for the acceptance pass

For Moayed Mohamed, who decides acceptance and closure. State of `main` at `569d04f`, 25 December 2026. Prepared with AI assistance (Claude Code) for Omar Elnamla. Nothing was accepted or closed by this page.

**Every ticket below lacks one shared criterion:** an independent human review. All four CI jobs pass on `569d04f`, but GitHub shows no review on the merged pull requests checked (#68–#70 and #86–#91). A named person who did not write the code should record a short review on each ticket.

| Ticket | Technical criteria | Still needed | Suggestion |
|---|---|---|---|
| [#23](https://github.com/Moayed8728/Platera/issues/23) Request understanding | Met in tests: all listed fields, missing against unknown, contradictions ask for clarification | Review | Close after review |
| [#24](https://github.com/Moayed8728/Platera/issues/24) ANN/DNN matching | Met: training on the training split only, fixed splits, threshold from validation, saved models | Held-out scores for the ANN and DNN. They wait for human labels and Phase 5 | Lead decides: close with the scoring moved to #42, or keep open |
| [#25](https://github.com/Moayed8728/Platera/issues/25) CNN | Partly: trained, with a second rejection version that is [much better on generated images](../evaluation/images/cnn-mendeley-known-v1/OOD-GATE-V2-REVIEW.md) | Onion and chilli check on version 2, independent unknown photos, capture sessions unverified | **Keep open** |
| [#26](https://github.com/Moayed8728/Platera/issues/26) Knowledge and rules | Met in tests: directed substitutions with matching units, unknown diet or allergy facts never count as safe | Review. No reviewed diet or allergy facts exist for live products yet | Close after review; live facts are Phase 4 work |
| [#27](https://github.com/Moayed8728/Platera/issues/27) Search | Met. The benchmark was run again: all 20 cases give the published costs, and the three exact methods agree with the separate check | Review | Close after review |
| [#28](https://github.com/Moayed8728/Platera/issues/28) Fuzzy ranking | Met in tests: repeatable results, defined fallback, hard rules checked before ranking | Review of the rules and weights by someone else | Close after review |
| [#34](https://github.com/Moayed8728/Platera/issues/34) Checkout and orders | Met in PostgreSQL tests: no overselling, one order per retry, rollback, ownership. Both checkout bugs found on 25 December are fixed | Review of the transactions | Close after review |
| [#36](https://github.com/Moayed8728/Platera/issues/36) Shopping screens | Met in Flutter tests and a recorded browser run | Review. No Android run. An old order can lose its store and item names (contract gap in the [handover](MKT-003.md)) | Close after review; track the contract gap separately |
| [#47](https://github.com/Moayed8728/Platera/issues/47) Contracts | Partly: planning, adaptation and picker drafts exist with examples | Each owner's own recorded approval, and the [five privacy changes](CORE-005-PRIVACY-REVIEW.md) | **Keep open** |

## Closed too early

[#39](https://github.com/Moayed8728/Platera/issues/39) and [#40](https://github.com/Moayed8728/Platera/issues/40) have been closed since 21 December, before most of their work was done.

- **#40 Evaluation data: reopen.** No human labels, no agreement measurement and no unknown-photo set exist.
- **#39 Administration:** the code is merged. It still needs an independent security review and acceptance of the administrator setup steps. Reopen it, or record both there.

## Not part of Phase 3

Final scoring of the held-out matching and image tests is Phase 5 ([#42](https://github.com/Moayed8728/Platera/issues/42)). Atomic checkout sign-off with the Cognitive basket is Phase 4 ([#41](https://github.com/Moayed8728/Platera/issues/41)).
