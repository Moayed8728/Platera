# Preliminary ANN/DNN training quality

Refs #24/#40/#42. This audit reads the saved experiment, the approved train/validation pairs
and published partition summaries. No retraining or held-out predictions were run. See the
[raw report and artifacts](../../ai-service/models/matching-v0.1/experiment/) and
[benchmark record](../../ai-service/models/matching-v0.1/RESULTS.md).

| Partition | Families | Canonical ingredient IDs | Unique mention strings | Positive pairs | Negative pairs | Total pairs |
|---|---:|---:|---:|---:|---:|---:|
| Train | 8 | 29 | 126 | 102 | 605 | 707 |
| Validation | 3 | 9 | 43 | 32 | 177 | 209 |
| Test, published manifest only | 3 | 10 | 43 mentions | 34 | 191 | 225 |
| Total | 14 | 48 | 212 mentions | 168 | 973 | 1,141 |

The 212 mentions include 168 in-scope, 35 misleading decoys and nine out-of-scope texts. Product-like
phrases, aliases and misspellings are synthetic strings. The dataset has no independent SKU/product
ID field, so a count of unique real products cannot be measured from these rows. `mentionId` identifies
an annotation item and `candidateId` identifies a canonical ingredient. Treating every mention as
a unique product would overstate diversity. Family groups and unknown groups are disjoint by split.

Both models accept 523 features, 11 relational text-similarity features and 512 hashed extra-token
features. IDs, label type and split metadata are excluded. Normalization was fitted on train.
Hidden activation ReLU, weighted BCE-with-logits on train, Adam, learning rate .001, weight decay
.0001, batch32, seed20261225 and early-stop patience20. Validation loss is unweighted BCE and
should be compared across epochs within each column, separately from the weighted train loss.

| Model | Layers | Parameters | Epochs / restored | CPU train time | First train / val loss | Restored train / val | Last train / val |
|---|---|---:|---|---:|---|---|---|
| ANN | 523 → 32 → 1 | 16,801 | 50 / 30 | 3.665s | 1.1377 / .6187 | .3810 / .4331 | .3203 / .4771 |
| DNN | 523 → 64 → 32 → 16 → 1 | 36,161 | 30 / 10 | 1.868s | 1.1802 / .6002 | .4096 / .4115 | .3343 / .6555 |

| Method | Validation accuracy | Precision | Recall | F1 | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---|
| Exact | .8852 | 1.0000 | .2500 | .4000 | 8 / 0 / 24 / 177 |
| Keyword | .8852 | .7500 | .3750 | .5000 | 12 / 4 / 20 / 173 |
| RapidFuzz | .9043 | .7727 | .5313 | .6296 | 17 / 5 / 15 / 172 |
| Logistic | .8995 | .7200 | .5625 | .6316 | 18 / 7 / 14 / 170 |
| ANN | .9091 | .8824 | .4688 | .6122 | 15 / 2 / 17 / 175 |
| DNN | .8900 | .6957 | .5000 | .5818 | 16 / 7 / 16 / 170 |

Checkpoint thresholds were .81 and .66. Saved `ann.pt`/`dnn.pt`, `ann.json`/`dnn.json`, manifest,
checksums and all epoch curves are preserved. Restored-vs-JSON probability error ≤1.8e-7. CPU JSON
pair latency p50/p95 was ANN 2.120/2.931 ms and DNN 5.205/6.664 ms. A separate tabular optimizer
preflight measured CPU1.510ms versus CUDA2.019ms median, with 18.8MB peak allocated GPU tensors.
This establishes CUDA functional readiness. It does not measure GPU training duration for the
actual ANN/DNN models, which were trained on CPU. Hardware preflight detected RTX 3050 Ti Laptop
with 4GiB dedicated memory. Peak training process memory was about 694MB.

The lower late train losses paired with rising validation loss indicate overfitting, especially
for the DNN. Validation contains only 32 positives and nine ingredients, while the all-negative
baseline would already be .8469 accurate. The logistic baseline leads in pair F1. Public draft
labels, only 14 families, many rows generated from the same mention, synthetic wording and three
test families limit inference. The held-out label summaries above are counts only. No test metrics
were generated. The split prevents exact family identity leakage, while lexical overlap, author
style and pre-existing access to labels still limit independence. Approximate pair independence
should not be assumed when reporting uncertainty.

Use v0.2 to validate engineering. For stronger evidence, have human annotators review independently,
collect permitted realistic product titles and controlled misleading cases across more retailers and
ingredient families, group paraphrases and equivalent listings before splitting, and dedicate untouched
groups to final evaluation. Include Malay/English local forms, differing package descriptions and
close negatives such as flavoured and processed products. Increase positive/negative denominators
per slice. Freeze candidate pools, metrics and thresholds before later Phase 5 comparisons. Retraining
is justified when a reviewed release changes inputs or labels. Preserve these preliminary results.
