# Frozen CNN rejection candidate v3

The candidate combines the existing six-class CNN checkpoint and frozen structural gate with a confidence floor calibrated once on the approved exposed onion/chilli groups. The original checkpoint is referenced by its hash and remains in `../cnn-mendeley-known-v1`. Read the [pre-run protocol](../../../docs/handovers/COG-006-V3-PROTOCOL.md) and `report.json`.

| Development observation | Result |
| --- | --- |
| Known validation accepted | 497/1190 (41.76%) |
| Correct among accepted known images | 497/497 (100%); zero wrong accepts |
| Onion/chilli calibration groups accepted | 66/1333 (4.95%) |
| Onion/chilli calibration images accepted | 75/1771 |
| Original exposed generated probe accepted | 6/600 (1%) |
| Original exposed pixel-noise accepted | 0/100 |
| Synthetic development groups accepted | 2/600 (0.33%), both graphics |
| CPU calibration and replay duration | 47.8 seconds, two Torch threads |
| Confidence floor | 0.9993990063667297 |

Known accepts by class are brinjal 156/203, carrot 70/195, garlic 54/212, ginger 11/198, potato 97/192 and tomato 109/190. Ginger coverage is only 5.56%. All accepted known predictions were correct in this validation replay. The prior frozen screen required overall coverage above 360/1190 and at least 99% accepted-set accuracy, and imposed no per-class coverage floor. V3 passes that screen. This does not establish equal usefulness across classes.

The 5% photo cap is an empirical calibration result on the same groups that selected the floor. It is optimistic evidence. Source capture sessions remain unverified, the procedural probes are exposed, and generalization to new photos remains to be measured under the independent Phase 5 protocol. Protected known tests and Elnamla's independent photo set remain unscored.

Use `training/ood_gate_v3_review.py::load_photo_calibrated_gate` for offline CPU review. The existing final scorer recognizes `ood-gate-v3-review-manifest.json` after its protocol gate opens. It verifies checkpoint/evidence hashes before opening protected photos. The final scoring protocol is unchanged, and production activation stays WITHHELD.

For a reproduction on exposed development data, run `training/calibrate_ood_gate_v3.py` with the approved local known and unknown paths and a fresh output directory. No model weights or architecture were refitted. AI assistance contributed to implementation, the fixed calibration operation and reporting. Human independent review remains required.
