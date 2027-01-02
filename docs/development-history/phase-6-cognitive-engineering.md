# Phase 6 Cognitive engineering study guide

The [final NLP recovery](../evaluation/phase6/NLP-FINAL-RECOVERY.md) covers
V8's quantity scope, source-span provenance, safety checks, comparative
development results and frozen reviewer package. V5 remains active.

The [real-world readiness follow-up](../evaluation/phase6/REAL-WORLD-READINESS.md)
adds a loopback browser lab, prototype-adapted matching, a cross-source DINOv2
comparison, new V7 framing rules and human-localized off-domain controls.

The [recovery experiment record](../evaluation/phase6/RECOVERY-PILOTS.md) follows
the independent failures. It documents public data acquisition, a four-way
split, listwise matching, explicit clarification, partial transfer fine-tuning,
open-set rejection and V7 quantity scope. The pilots do not complete Phase 6.

28 December 2026. This explains Moayed's Phase 6 development delivery and its
limitations. Read alongside the [measured report](../evaluation/phase6/COGNITIVE-REPORT.md),
[phase history](phase-6-quality-and-refinement.md) and
[handover](../handovers/PHASE6-COGNITIVE-DEVELOPMENT.md). AI assistance: Codex helped
implement, test and document the work; no AI-generated judgment is a human review.

## Frozen representations and custom heads

A pretrained encoder turns text into a numeric vector. E5-small uses masked mean
pooling, normalizes its 384 coordinates to length one and uses the documented
`query:` prefix on both sides of this symmetric matching task. Cosine similarity
then becomes a dot product. Sharing meanings across languages helps where spelling
similarity fails, but similarity is not ingredient identity or safety evidence.

`ai-service/experiments/phase6/encoder.py` pins the exact source revision and weight
hash, disables remote model code and performs local inference. Public catalog
descriptions may be cached; customer-derived embeddings use `encode_transient`
and never enter the disk cache. The optional local-directory path is for a verified
handoff bundle, not an arbitrary user upload.

`train_matching.py` combines lexical evidence with cosine, embedding difference
and product features. An ANN learns one hidden transformation; a DNN learns two.
Neither sees ingredient IDs, split IDs, language tags or labels as input features.
`StandardScaler` learns numeric scales from training pairs. Applying a scaler fitted
on validation/test data would leak information into the model.

Heads train from scratch over **frozen pretrained representations**, a form of
transfer learning. They do not fine-tune E5's weights. This is much cheaper than
backpropagating through a multilingual transformer on a 4 GB GPU. Seeds, learning
curves, dropout, weight decay, early stopping and checkpoints are recorded. Different
seeds did produce different outcomes; all are reported rather than hiding poor runs.

`head.py` reads a bounded numeric JSON artifact, validates its checksum, dimensions,
finite values and normalization, and replays the head without unsafe object
deserialization. `candidates.py` adds isolated verified adapters. Its default
constructors refuse loading; no live FastAPI route imports them.

## Accuracy, rejection and calibration

Name accuracy asks whether the final ingredient or unmatched answer is correct.
Pair F1 measures a different task: correct positive name/ingredient pairs among
all 48 candidates. They must not be reported interchangeably. An exact matcher
can get unmatched cases right while recognizing none of the actual products.
`original_matching_comparison.py` also benchmarks the unchanged old ANN/DNN on
the new public corpus, using their original thresholds and validating numeric
replay. It never reads their old protected names or labels. That comparison changes
both training data and representation, so it cannot isolate a pretrained-only effect.

Sigmoid/softmax scores are not automatically calibrated real-world probabilities.
A model can be confidently wrong. The first DNN settings maximized development
accuracy but accepted 9/111 negatives. `calibrate_matching.py` retained the weights
and exported a new, conservatively named candidate: 292/308 correct with 2/111
negatives accepted. This uses the same development validation and is optimistic;
it is not independent acceptance or proof of a general false-acceptance rate.

Thresholds and the gap between the top two scores determine whether the system
proposes an identity. Rejecting a proposal must leave the customer able to clarify
manually. Symbolic constraints still run afterwards. A neural score never overrides
an allergy, excluded ingredient, unit, expiry, budget or authoritative identifier.

## Vision transfer and outlier exposure

`train_vision.py` retains the original custom CNN and trains a separate improved
CNN. Frozen MobileNetV3-small and EfficientNet-B0 feature extractors supply stronger
representations to small learned heads. These networks were selected for small
weights, suitable publisher-card licenses and measured laptop performance. ResNet,
large ViTs and local conversational LLMs were not downloaded without an identified
gap that justified their resource cost.

Outlier exposure adds a training penalty that encourages a uniform distribution
over known vegetables on development unknown images. The aim is to make an unknown
less likely to look confidently like one known class. It cannot cover every possible
unknown. In this delivery those images are mostly Onion/Chilli plus disclosed
procedural objects, so broad real-photo rejection remains unproven.

Temperature rescales logits; a threshold decides whether to answer. Energy and
distance to train-fitted feature centroids were compared as alternative rejection
scores. A known-image classifier with excellent accuracy can still reject almost
every known input when constrained to reject unknowns. **Known accuracy, accepted
precision, known coverage and unknown false acceptance all matter.** See the
report's retained poor original-CNN and feature-distance results.

`classical_vision.py` combines a 64-bin color histogram with a 144-value gradient
histogram, then fits logistic regression. It receives the same development outliers
as uniform soft-label exposure. Two L-BFGS attempts did not converge; Newton-Cholesky
converged on the same regularized objective. Sources and unsuccessful receipts
remain available. We changed the optimizer, not a protected score or acceptance rule.

## Deterministic language understanding and context

`app/request_language.py` translates a closed set of English/Malay phrases and
maps every normalized character back to its source span. `app/understanding.py`
reuses the existing conservative parser and preserves evidence provenance. This
is a bounded grammar, not a trained multilingual NLU transformer or unrestricted
translation. Native-speaker review is still required.

Malay negations such as `jangan guna` remain exclusions. The English word `use`
now expresses a hard ingredient requirement. Generic milk/egg/rice terms are not
silently specialized to one of the 48 matching-catalog subclasses. Unknown words,
contradictory budgets and unsupported dietary facts require clarification.

`RequestLanguage.java` and `RecommendationIntent.java` independently admit bounded
budget/servings, one ingredient clause and an optional time limit in the live
purchase path. Python's broader offline field extraction is **not** a promise that
Java admits every natural sentence. Time constraints are rechecked against
authoritative recipe preparation times. Both implementations need to agree before
returning a purchasable recommendation.

Context currently means explicit clause scope, source evidence and a saved plan's
selected days. This delivery does not add conversational memory, resolve pronouns
across arbitrary chats or let an LLM invent missing constraints. Those would need
a reviewed context/confirmation contract and suitable consent/privacy controls.

```mermaid
flowchart LR
    UI[Flutter request] --> Java[Java identity and authoritative snapshot]
    Java --> Grammar[Bounded language understanding]
    Grammar --> Rules[Symbolic hard constraints]
    Rules --> Search[Constrained search and planning]
    Search --> Rank[Fuzzy and consented preference ranking]
    Rank --> Draft[Explained draft or clarification]
    Draft --> Confirm[Explicit customer confirmation]
    Confirm --> Check[Java revalidation and Marketplace transaction]
    Candidate[Isolated E5 and vision candidates] -. independent acceptance pending .-> Rules
```

## Search, fuzzy reasoning, repair and learning

`app/planning.py`, `plan_api.py` and `workflow.py` now carry the existing schedule
into a day-specific what-if. Fixing day two should not cause the price optimizer
to replace days one and three. Preserved-day constraints are part of search,
including when considering the original schedule first.

Repair operates on a fresh snapshot and produces a proposed before/after draft.
A removed listing proves unavailability, not necessarily stock exhaustion.
`MealPlanController.java` no longer turns an inconclusive no-schedule result into
a false budget explanation. Changes still require explicit confirmation; cart and
order mutation stay with their original Java owners.

`app/recommendation.py` describes computed cost, budget remainder, preparation,
pantry allocation and fuzzy ranking score. Fuzzy preferences rank only feasible
baskets; they do not soften hard constraints. Existing search algorithms and
membership functions were retained instead of retuning them without evidence.
Elnamla's independent arithmetic checker verified 1,500 generated kitchens on the
new code with no broken hard rules.

The existing bounded `app/adaptation.py` policy and Java persistence, idempotency,
consent generation, withdrawal and reset are retained. Semantic propagation of
likes and a learned ranker were **not** trained on invented user satisfaction.
Real consented feedback and independent validation are needed before such a
personalization model can be claimed or activated.

## Reproducibility and honest failure records

The optional `experiments/phase6/pyproject.toml` and `uv.lock` isolate heavy ML
dependencies from the service image and original training environment. Exact
training-time sources/lock are preserved in `development-training-source-v1.zip`.
Later changes add serving guards, transient encoding, portable adapters and metadata;
they do not modify the original trained checkpoints.

The local candidate bundle contains original and calibrated heads, pretrained
weights, source cards and a checksum for every included file. Large weights and
private data remain outside Git. Git contains public development data, receipts,
code, graphs and hashes. `publish_results.py` charts saved outputs;
`verify_phase6_evidence.py` checks their arithmetic and hashes without training.

Failed attempts are evidence too: an expired ambient Hugging Face token initially
blocked public downloads; implicit authentication was disabled. A module-name
collision initially broke the new adapter; import ordering was fixed. A live seed
without a pickup slot correctly produced no feasible basket. Baseline optimizer
nonconvergence and the first language benchmark's failures are retained. These
fixes do not justify changing frozen scientific data or signatures.

The final independent process belongs to Elnamla: fresh data, overlap checks,
blind labels and declarations, protocol decisions, frozen candidate/source hashes,
one-time opening, then aggregate-only results. Academic pretrained approval is
currently **unconfirmed**. Neither automated tests nor an AI-generated report
substitutes for those decisions. Phase 5's failed models and unresolved provenance
limitations remain part of the historical record.

## External vision evaluation handoff

The external proposal contains 3,320 images. Its leakage screen covers the local reference index, with the archived Phase 5 perceptual fingerprints and earlier 836-photo Phase 6 membership evidence outstanding. The current 39 ginger photos fall 21 short of the existing protocol minimum. Moayed reports Elnamla delegated the remaining work to him. The protocol still assigns independent execution to Elnamla and requires both owners to accept the final checksum. The lead's report does not record either exact-checksum acceptance. At that handoff no external inference had run. [External review and evidence](../evaluation/phase6/EXTERNAL-VISION-REVIEW.md)

Moayed subsequently authorized a separate developer-led run on that provisional roster. Frozen DINOv2-S Adapted achieved 83.18% external trained-class accuracy and 73.16% supported coverage, compared with 72.56% and 57.79% for EfficientNet-B0. DINOv2-S met all four thresholds numerically on the combined roster. Both had higher false acceptance on the unfamiliar-food subset than their pooled numbers indicate. The scored roster is permanently ineligible for independent reuse. No protected external run was opened. Both candidates remain disabled. [Developer results and limitations](../evaluation/phase6/EXTERNAL-VISION-DEVELOPER.md)

## Semantic matching recovery

The follow-up separates lexical shortcuts from learned ranking by keeping a new USDA source holdout, train-only hard-negative mining, and a separate calibration split. Explicit shallow ANN and deeper residual DNN designs learn supported matches, rejection and ambiguity over the same E5 features. The observed lexical trade-off on 253 developer cases was 71.94% exact-answer accuracy with 10.40% unsupported false acceptance for RapidFuzz, and 66.80% accuracy with 1.60% false acceptance for BM25. The monitored local preflight could not verify CPU package temperature and stopped before E5 initialization. No new neural candidate was trained or promoted. [Semantic recovery, results and commands](../evaluation/phase6/SEMANTIC-RECOVERY.md)

The subsequent ACPI fallback completed two locally monitored encoder sweeps. Both validation-selected candidates use E5 Small and width 96. On 279 development cases, the ANN scored 206 and the DNN 201. An explicit ambiguity and product-role overlay added six correct decisions to each. Unknown false acceptance and low multilingual correctness remain weaknesses. The exact candidate checksums, curves, paired comparisons and sensor limitations are recorded with both heads withheld. [Monitored semantic matching study](../evaluation/phase6/SEMANTIC-RECOVERY-RESULTS.md)

## Six-source ingredient ontology

The development labeling pass identified 405 training-observed ingredients and supported 338 concepts across nine culinary families. It preserved all 48 prior ingredient IDs and added 303 supported concepts. The supplied 236,840 training rows and 33,835 validation rows were labeled after a training-only ontology freeze. Quarantine preserved uncertain identities, forms and duplicates. Few observed Malay examples, zero positive mixed-language examples and sparse clarification labels remain the main limits for the next matching candidate. No protected examples were used or models trained. [Ontology results and matching architecture](../evaluation/phase6/SIX-SOURCE-ONTOLOGY.md)

## Sanitized combined matching recovery

The subsequent offline study used the specifically approved 452,312-row development release. It trained shallow and residual heads from fitting groups, calibrated on reserved groups and measured the frozen policies on 13,733 retained development labels. The ANN and DNN achieved 90.60% and 90.36% exact decision accuracy against 86.04% for the strongest simple hybrid in the main comparison. Exact supported recall stayed below 58% despite full recall at 12, and real Malay and mixed-language assessment remains sparse. Both experimental candidates were frozen, with independent clearance and assessment still pending. [Combined recovery evidence](../evaluation/phase6/COMBINED-SEMANTIC-RECOVERY.md)
