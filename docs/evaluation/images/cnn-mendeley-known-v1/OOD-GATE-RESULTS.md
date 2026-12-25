# COG-006 CNN rejection development result

**Decision: keep default abstention.** The frozen CPU gate improved rejection on generated inputs but missed the 99% known accepted-set accuracy floor. Keep the original model and calibration, withhold the experimental gate from deployment and protected evaluation, and retain both outcomes in the evidence. Refs #25 and #42.

| Split or check | Result |
| --- | --- |
| Known validation coverage | 1,160/1,190 (97.5%), compared with 360/1,190 (30.3%) before |
| Known accepted-set accuracy | 1,139/1,160 (98.2%), 21 wrong accepts, below 99% |
| New procedural development groups | 6/600 accepted (1.0%); 10/1,200 images accepted; graphics 4/100, materials 2/100, all other families 0/100 |
| Exposed 600-image regression | 8 accepted, down from 275; six rectangles and two gradients |
| Exposed pixel noise | 0/100 accepted, down from 100/100 |
| CPU byte inference | A known garlic image required confirmation, a synthetic sensor image returned unknown, and the default model abstained on both |
| Runtime | 88.79 seconds on CPU with two Torch threads |

The old onion/chilli calibration (66/1,333 groups) is specific to that pool and was not repeated. Generated inputs do not establish unknown-photo performance. The protected known test, external photos, reserved synthetic groups and quarantined images were never scored. Mendeley capture sessions remain unverified. Garrah and Elnamla's previous approvals cover the recorded original revisions. The photographic protocol and any future final candidate require new exact approval.

Reproduce the locked development experiment with approved local train and validation data:

```powershell
uv run --project ai-service/training --locked python scripts/cnn_ood_gate_development.py --partition <approved-split-directory> --images <approved-image-directory> --out <new-directory>
```

The protocol and source were frozen at `18a25ec`. The first run fitted the gate and hit a NumPy scalar serialization error while writing metrics. A reporting-only fix preserved the fit and threshold rules. Its deterministic replay reproduced the exact same gate SHA-256, `61061cbd78c61ec5a1f4a65abd0ec0f2661636393f66b2e7da311c9017935896`. No threshold, architecture, split or data was searched after the run. See the [frozen protocol](OOD-GATE-PROTOCOL.md), [results JSON](ood-gate-v1-report.json) and [evaluation approval handoff](OOD-GATE-EVALUATION-HANDOFF.md).

Validation outside the experiment: on synchronized main `2f056b5`, locked Cognitive and script tests passed 294 with five optional-dependency skips. The affected image, matching and final-protocol suites ran with the training environment and passed all 19 tests, the existing artifact evidence verifier passed all 24 checks, and `git diff --check` passed. No runtime providers or original model artifacts changed. The four Foundation jobs and independent review remain human-led acceptance steps. AI assistance contributed to implementation and documentation. Elnamla's published failure evidence was reused without rerunning the original model probe.
