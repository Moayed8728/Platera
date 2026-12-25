# Preliminary matching ablation on v0.2

Refs #24, #40, #42. Ran 18 CPU experiments using the frozen train/validation split and three
fixed seeds per model/variant. Kept the existing network sizes and training rules. One experiment
masked all 512 standardized extra-token hash features to isolate the 11 relational features.
Another changed Adam weight decay from `.0001` to `.01`. All observed results are reported.
The original models are still in their original directories. No held-out predictions were run.

| Variant | ANN mean F1 (range) | DNN mean F1 (range) |
|---|---:|---:|
| Reference | .6063 (.5938–.6129) | .5793 (.5660–.5902) |
| Relational features only | .6023 (.5926–.6071) | .5992 (.5882–.6129) |
| Stronger weight decay | .6207 (.6122–.6250) | .5956 (.5532–.6182) |

The original logistic validation F1 of .6316 remains above every run. Stronger weight decay
improved mean validation F1 for the ANN on these seeds. Its DNN results varied materially.
The relational-only DNN improved mean F1 on this split, while the ANN was similar. These are
development observations on the same small validation set rather than statistical evidence of
generalization. The reduced dependence on string tokens is worth testing alongside broader
independent multilingual title and misleading-product coverage. Keep logistic as the reference
and retain the published models until a new reviewed release justifies selecting another model.

The [evidence](../../ai-service/review/evidence/matching-ablation-v1.json) includes losses, metrics,
selected epochs, timings, checksums and file provenance. New checkpoints are local only at
`C:\Platera-review\matching-ablation-v1`. Reproduce into a fresh directory with
`uv --directory ai-service/training run --locked python matching_ablation.py --out <new-dir>`.
The CLI has no held-out scoring option. Data and label review remain with Elnamla and Qaid.
