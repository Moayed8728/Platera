# Independent evaluation handoff for COG-006 and matching

Elnamla's [final-test draft at 773b612](https://github.com/Moayed8728/Platera/blob/773b612/docs/evaluation/FINAL_TEST_PROTOCOL.md) already provides owner approvals, a photo collection plan, and blind label import. Reuse that workflow for review. The proposed final scoring date and provider activation stay governed by the repository phase plan.

| Owner | Decision to record before protected scoring |
| --- | --- |
| Elnamla | Confirm the earlier known split and onion/chilli approval directly. Keep the two protected pools sealed. Record each photo source and the permission to use it, capture group, stratum, duplicates and manifest SHA. Review any revised gate/checkpoint hashes and CPU scorer separately. |
| Garrah | Confirm the six-class boundary. Classify scenes containing a target among other produce as a separate ambiguity stratum, distinct from photos with zero target ingredients. Confirm no unsafe quantity/allergen interpretation. |
| Moayed and Elnamla | Select a qualifying candidate before binding the scorer and signed manifest. The frozen development protocol suggests 100 groups per stratum and 5% per stratum, while Elnamla's draft proposes 200 across eight strata with an overall 5% cap. For an initial independent screen, use Elnamla's practical 200-scene plan, stratify and report Wilson intervals and acceptances, apply the overall cap to zero-target scenes, and report ambiguity separately. More groups are needed to support a per-stratum limit with useful precision. Agree the known coverage and accepted-set accuracy floors before scoring. |
| Qaid and Elnamla | Submit 212 independent labels each, in the existing browser or CSV format. Return true attestations and disclose prior exposure. Moayed adjudicates after both submissions. |

Reserve first-party generator IDs 450–549 per family for a sealed synthetic supplement. Its generator recipes also appear in development, so document that relationship and keep photographic evidence separate. The published 600-image regression set is exposed. No external image collection or scoring was performed by the model developer.

For matching, compare accepted v0.3 train/validation targets and candidate inputs with v0.2 before deciding to refit. Changed training inputs or targets can justify a versioned refit. Changes limited to validation justify validation replay and a separately documented calibration decision. With matching train/validation hashes, reuse the original weights and record the hashes. Elnamla keeps held-out labels and scores sealed during this decision. Freeze eligibility, paired metrics and all model/preprocessing hashes before scoring. No reviewed human release was available in this workspace.
