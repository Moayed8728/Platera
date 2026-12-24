# Preliminary matching experiment v0.1

COG-005 #24, responsible human Moayed Mohamed, 25 December 2026. The lead explicitly
approved v0.2 family-grouped splits for **preliminary** ANN/DNN training. Independent human
labels and assessed evaluation remain pending. This is actual supervised training on original
synthetic PLATERA text, not simulated curves or production-model approval.

Data: 707 train pairs / 126 mentions; 209 validation pairs / 43 mentions. Families/ingredient
identities are disjoint. Train and validation mention hashes match the frozen manifest. The
225-pair test split was not opened/scored by this run. Split hashes, pair-file checksums,
feature/config/source hashes, environment and dirty working-tree status are in
[experiment/report.json](experiment/report.json). No dataset/label file was modified.

| Method | Validation accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Exact | .8852 | 1.0000 | .2500 | .4000 |
| Keyword | .8852 | .7500 | .3750 | .5000 |
| RapidFuzz | .9043 | .7727 | .5313 | .6296 |
| Logistic | .8995 | .7200 | .5625 | **.6316** |
| Shallow ANN | .9091 | .8824 | .4688 | .6122 |
| DNN | .8900 | .6957 | .5000 | .5818 |

ANN confusion: TP15 FP2 FN17 TN175; DNN: TP16 FP7 FN16 TN170. ANN used 50 epochs,
restoring epoch 30, threshold .81; DNN used 30, restoring epoch 10, threshold .66. Their
measured training durations were 3.665 s and 1.868 s. ANN is the selected **neural** checkpoint,
but logistic remains the best validated method by the frozen pair-F1 selection rule. There
is no claim that more depth improves this small dataset. Native model weights and JSON
exports are stored with checksums in [manifest](experiment/manifest.json).

Loaded JSON inference agreed with restored PyTorch scores to maximum absolute errors
1.78e-7 (ANN) / 1.07e-7 (DNN). CPU single-pair JSON inference p50/p95: 2.120/2.931 ms
(ANN), 5.205/6.664 ms (DNN), 209 validation calls each. These are local per-pair timings,
not service/full-catalog latency guarantees. Peak training-process RAM: 694,026,240 bytes.

The [hardware preflight](hardware.json) detected RTX **3050 Ti** Laptop, 4 GiB, driver 610.91
(the earlier supplied description omitted Ti), and verified `torch.cuda.is_available()`, a GPU
matrix operation and 30 optimizer steps. Measured warm tabular step medians: CPU 1.510 ms,
CUDA 2.019 ms, so this lightweight tabular training used CPU. GPU preflight peak allocated
memory: 18,834,432 bytes; process peak RAM: 1,133,228,032 bytes. These describe the small
preflight network, not a CNN training claim. Disk preflight had about 409 GiB free; installed
training dependencies are isolated and excluded from Git. Earlier task-owned emulator/stack
and Gradle resources were stopped before training; unrelated applications were preserved.

Failure analysis: all individual mistakes, negative-type denominators and mention failures
are in the report, referenced by synthetic IDs. Both neural models miss many positives
on unseen ingredient families; high pair accuracy is inflated by the many negatives. The
data's ambiguous labels and lack of independently reviewed examples preclude assessed
generalization claims. Confidence is not calibrated; no neural score certifies food safety.
The fixed candidate margin is provisional. Production activation is withheld pending label,
symbolic, contract and independent review. No private data, paid compute or external LLM.

Reproduce using [training instructions](../../training/README.md); ordinary CI loads the tiny
saved artifacts without retraining. AI assistance: Codex implemented/trained/tested under
Moayed's authorization; Moayed reviews the work and records permitted course disclosures.
