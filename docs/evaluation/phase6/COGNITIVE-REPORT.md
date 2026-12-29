# Phase 6 Cognitive development results

28 December 2026. Moayed Mohamed's implementation, with disclosed Codex assistance.
**Development completed for this delivery; independent acceptance pending. Every
neural candidate remains withheld.** This supplements, and does not replace,
Elnamla's [draft independent protocol](PROTOCOL.md).

## Data and experimental boundaries

No Phase 5 protected names, known test photos or 200 unknown photos were used for
training, tuning, selection or scoring. The original models, protocols and receipts
are preserved. Development uses:

- [1,535 original synthetic product mentions](matching-development-v1/dataset.json),
  with 48 canonical candidates, English/Malay/mixed text, packages, spelling errors,
  flavored-product negatives and unsupported/ambiguous nouns. Labels and Malay
  lexical declarations are AI-assisted synthetic declarations, **not human labels**.
  Train/validation target families are disjoint (37/11 targets); validation has
  308 mentions, including 111 unmatched mentions. All 48 candidates are available.
- The previously approved known-image **train 3,559 / validation 1,190** partitions,
  plus a declared development-only Onion/Chilli pool split by provisional group:
  1,248 train / 523 validation. An additional 96 procedural images per split
  represent backgrounds and packaging; these are **not photographs**. Unknown
  validation therefore contains 619 images. [Membership receipt](results-v1/vision/data-manifest.json).
- Public synthetic language patterns and synthetic kitchens. No subjective
  satisfaction, human accuracy, food-safety certification or production accuracy
  is inferred from them.

Limitations: known photos share one dataset source; photographer/session separation
is unverified. The synthetic corpus includes generated validation typo variants;
this differs from the stricter training-only augmentation recommendation in
[DEVELOPMENT_DATA.md](DEVELOPMENT_DATA.md). Family separation prevents those words
from appearing as training targets, but this remains an exploratory corpus, not an
independently approved benchmark. Elnamla must check development overlap before
freezing fresh tests. No claim of compliance with the draft fresh-test collection
rules is made for this corpus.

## Matching

Frozen multilingual E5-small supplies 384-dimensional representations. The custom
heads combine 11 existing lexical features, cosine similarity, an alias feature,
a flavor-negative marker, absolute embedding differences and elementwise products
(782 features). Scaling is fitted on training pairs only. Original custom ANN/DNN
implementations remain intact. The new ANN has 64 hidden units; DNN has 128/64,
dropout 0.2, AdamW, early stopping and saved checkpoints. Two seeds were run once.

| Method | Correct / 308 | Accuracy | Unmatched names incorrectly accepted / 111 |
|---|---:|---:|---:|
| Exact | 111 | 36.04% | 0 |
| Alias | 145 | 47.08% | 99 |
| RapidFuzz | 176 | 57.14% | 93 |
| E5 similarity | 182 | 59.09% | 46 |
| E5 + logistic | 278 | 90.26% | 21 |
| E5 + ANN, seed 20261228 | 273 | 88.64% | 14 |
| E5 + ANN, seed 20261229 | 290 | 94.16% | 9 |
| E5 + DNN, seed 20261228 | 293 | 95.13% | 9 |
| E5 + DNN, seed 20261229 | 277 | 89.94% | 23 |

These initial thresholds maximize development name accuracy. Exact matching
rejects everything in this decorated product-name set: its 111 correct answers
are unmatched-name rejections, **not successful ingredient recognition**.
Pair F1, language slices, false matches and all seeds are retained in the
[actual report](results-v1/matching/report.json).

An additional [same-corpus comparison](original-matching-development-v1.json)
ran the original frozen Phase 5 ANN/DNN on these **new public development** inputs,
against all 48 canonical English names, with their original weights and thresholds:
ANN **111/308 (36.04%)**, DNN **118/308 (38.31%)**. Numeric batched inference was
checked against the original matcher. This does not repeat either protected test.
The new system changes training data and bilingual metadata as well as representations,
so the difference cannot be attributed to pretrained embeddings alone.

The accuracy winner accepted too many development negatives. A separate
validation-only calibration, **without changing trained weights**, targets at most
2% unsupported acceptance. It leaves the proposed independent 5% rule unchanged:

| Separately frozen candidate | Correct / 308 | Wrong unmatched / 111 | Correct matched / 197 |
|---|---:|---:|---:|
| `ann-20261229-risk2-v1` | 283 (91.88%) | 0 | 172 |
| `dnn-20261228-risk2-v1` | 292 (94.81%) | 2 (1.80%) | 183 |

The conservative DNN is the primary development submission, with ANN as a declared
comparison. [Calibration settings and hashes](supplement-v1/matching-calibration/report.json)
are selected on the **same** validation data and are consequently optimistic.
Rejecting more uncertain names is intentional; symbolic identity/constraint
validation remains mandatory. No Phase 5-to-Phase 6 improvement percentage is valid
because the datasets and candidate sets differ.

![Matching comparisons](../../evidence/phase6/matching-comparison.png)
![All ANN/DNN learning curves](../../evidence/phase6/matching-curves.png)

## Vision and unknown rejection

Frozen pretrained feature extractors plus newly trained heads are sufficient for
this delivery; backbone fine-tuning is not justified by the near-ceiling known
development accuracy. A new custom CNN retains a from-scratch comparison. Training
uses bounded batches, CUDA mixed precision for the custom CNN, augmentation on
training images, early stopping and uniform outlier exposure. Temperature and
thresholds are fitted on development validation only.

| Method | Known accuracy / 1,190 | Macro F1 | Known coverage at 2% development OOD cap | Correct accepted known |
|---|---:|---:|---:|---:|
| Original custom CNN, new softmax calibration comparison | 98.24% | 0.9825 | 0% | 0/0 |
| Improved custom CNN + head | 98.07% | 0.9810 | 66.89% | 792/796 |
| MobileNetV3-small + head | 99.58% | 0.9959 | 99.92% | 1,184/1,189 |
| EfficientNet-B0 + head | 99.66% | 0.9967 | 98.66% | 1,174/1,174 |
| Colour + texture logistic, converged Phase 6 baseline | 93.70% | See supplemental receipt | 19.66% | 233/234 |

The original CNN row does **not** modify or re-evaluate its Phase 5 protected gate.
Its saturated softmax confidence illustrates why confidence alone can be unreliable.
The independent comparison runner separately retains the actual frozen gate-v3
baseline. Maximum softmax, energy and feature-distance alternatives, including poor
results, are retained in [vision results](results-v1/vision/report.json).

The four new calibrated heads accept 12/619 unknown validation images at the 2%
cap. This number is produced by threshold selection on those images, **not a passed
independent test**. Narrow Onion/Chilli and procedural images do not establish
reliable rejection of general real-world objects. EfficientNet is the primary
precision-oriented development candidate; MobileNet is the faster comparison.

The classical baseline initially failed convergence at 1,000 and 5,000 L-BFGS
iterations. Both unsuccessful receipts and sources remain archived. Newton-Cholesky
solved the **same fixed regularized objective** in 50 iterations; no held-out data
or accuracy threshold was used to change its regularization. [Converged receipt](supplement-v1/classical-vision/report.json).

![Known accuracy and rejection coverage](../../evidence/phase6/vision-accuracy-coverage.png)
![Vision training curves](../../evidence/phase6/vision-curves.png)
![EfficientNet confusion matrix](../../evidence/phase6/vision-confusion.png)

## Performance and model provenance

Measured hardware reports **RTX 3050 Ti Laptop, 4,096 MiB**, rather than the task's
shortened RTX 3050 name. Vision training peak allocated CUDA memory was 379,003,392 bytes;
this excludes driver/context overhead and is not whole-machine memory use.
The fixed optional experiment environment is isolated from the live service and
original training lockfiles.

| End-to-end warmed adapter, batch 1 | CPU median | CUDA median |
|---|---:|---:|
| E5 + DNN, all 48 catalog candidates | 114.41 ms | 125.80 ms |
| MobileNetV3 | 15.22 ms | 20.10 ms |
| EfficientNet-B0 | 33.91 ms | 27.86 ms |

[Raw timings](adapter-benchmark-v1.json) include preprocessing/head inference,
3 warmups and 20 measurements, four CPU threads. Model loading is excluded. The
matching benchmark measures the original DNN adapter; conservative calibration
changes its decision threshold, not the computation. These small serial timings
do not establish concurrent production throughput. CPU is a sensible initial
deployment choice; a GPU is not automatically faster at batch size one.

| Pretrained source | Frozen revision | Publisher-card license |
|---|---|---|
| [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | MIT |
| [MobileNetV3-small](https://huggingface.co/timm/mobilenetv3_small_100.lamb_in1k) | `76b303ec28c466e9df37f4745dfb7aef20ab87ae` | Apache-2.0 |
| [EfficientNet-B0](https://huggingface.co/timm/efficientnet_b0.ra_in1k) | `1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a` | Apache-2.0 |

Weight hashes are in the frozen receipts and local bundle manifest. E5's hash is
`1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`.
ImageNet pretraining and the upstream cards are disclosed; publisher model licenses
do not certify rights to every pretraining image or grant blanket production
clearance. The known development photographs are attributed to the
[Mendeley vegetable dataset, version 1](https://data.mendeley.com/datasets/chv7dmvtfm/1),
CC BY 4.0. Source cards are included in the local handoff bundle. No protected
photos or personal records are distributed with it.

## Language, reasoning and integration

- Closed English/Malay lexical normalization preserves original evidence spans.
  Unknown text, unsupported diets, ambiguous identities and conflicts still ask
  for clarification. Ingredient translations require supplied canonical knowledge
  in Python; Java independently resolves exact names against its own snapshot.
  Generic `susu` never silently becomes a specific type of milk.
- A 32-case objective synthetic regression improved from 23/32 to 32/32 after
  fixing English `use` as a hard requirement. The failed first receipt is retained.
  The final broader public development-pattern check reads **225/257 fields
  (87.55%)**, fully handles **38/94 requests**, invents 22 extra fields and has
  **0/94 unsafe readings**. These are serious limits on broad language understanding;
  clarification remains necessary. Malay phrases still need native-speaker review.
- Live Java/PostgreSQL/FastAPI checks passed four bilingual request pairs and the
  withheld-camera check: **9/9**. The seed store initially lacked a pickup slot;
  an explicit isolated synthetic fixture corrected that test precondition. A
  mistaken recognition URL/content type in the initial probe was corrected too.
- A day-specific recipe what-if preserves all other saved days. Plans remain
  immutable until explicit confirmation. Repair explains missing offers as
  unverified facts instead of inventing a stock or budget cause. Recommendations
  explain actual budget remainder, preparation time, pantry use and ranking score.
- Elnamla's checker on the revised code tested **1,500 synthetic kitchens with
  zero broken hard rules**. Existing symbolic/search/fuzzy/LangGraph components
  are reused, not replaced by a language model. Persistent consent, pantry,
  preferences and Java transaction guarantees remain in place.
- Elnamla's merged feedback throttling/replay changes were inspected and retained.
  OpenAPI now records the existing body-size, throttling and unavailable responses.
  No schema, migration, Flutter interface, identity or inventory writer was added.

## Acceptance disposition

All new models are isolated candidates. No live API imports optional ML code or
weights. Every proposal still requires authoritative validation; photos never
certify freshness, allergens, quantity or purchase eligibility. Original failed
ANN/DNN/CNN stay off. No broad production-readiness claim is made.

**Academic approval update, 29 December 2026.** Moayed confirms Dr. Sim approved
pretrained E5, MobileNetV3 and EfficientNet in PLATERA. This records the lead's
confirmation, without claiming a lecturer letter or signature is in the repository.
Fresh independent data,
blind human photo/name labeling, protocol decisions, actual independent scoring,
and the lead's written activation decision remain external requirements. Historical
Phase 5 declaration limitations are not erased by this development work.

See the [technical study guide](../../development-history/phase-6-cognitive-engineering.md)
and [delivery/reviewer instructions](../../handovers/PHASE6-COGNITIVE-DEVELOPMENT.md).
