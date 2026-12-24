# Human matching review and independent evaluation

Refs #24, #25, #40, #42, #47. Evaluation owner **Omar Elnamla**; proposed annotator B
**Omar Qaid**, only after his personal acceptance. Moayed coordinates protocol and adjudication;
Garrah reviews catalog facts. This packet prepares work for them; it does not assert a message
was delivered, availability accepted, human labels completed or independent review performed.
No owned `docs/evaluation/matching/**`, `images/**` or `scripts/**` implementation was changed.

## Qaid's short task

Use the standalone [unlabelled package](../../ai-service/review/annotation-B/): 212 short mentions,
48 vocabulary choices and eight CSV batches (30 each, last 2). Do one batch at a time. A planning
estimate is 10–20 minutes per 30-item batch plus a separate ambiguity discussion; actual time is
recorded by the human, not claimed measured. Pause freely. Elnamla gives you **only this packet,
the vocabulary, the instructions and the blank batches**, not repository access as a prerequisite.

1. Read [existing annotation guidelines](../evaluation/matching/ANNOTATION_GUIDELINES.md).
   They are the current definition; suggestions to change them require a new approved version.
2. Open `vocabulary.csv`. For each `mention`, put exactly one `ingredient_id` in `label`, or the
   literal word **`null`** when no vocabulary ingredient is the same ingredient. Blank means
   unfinished; it is never converted to a negative label automatically.
3. Put `yes` or `no` in `uncertain`. Explain `yes` in `notes` and note any assumption even when
   choosing a default. Leave `id` and `mention` untouched. No family, split, kind, original label,
   candidate scores or model guesses are supplied; item IDs are Elnamla's opaque hashes.
4. Return completed batches privately to Elnamla. Do not inspect `dataset.json`, other human
   sheets, model reports, source labels or proposed adjudications while labelling. Do not ask an
   AI to choose labels. Record any prior exposure honestly; nomination does not establish blindness.

**Compatibility means ingredient identity in an ordinary recipe**, allowing ordinary aliases,
spelling variants and packaging descriptions. It does not mean substitute, processed derivative,
shared flavour, nutritional equivalent, halal, vegan, allergen-free or medically safe. A listing's
authoritative ingredient mapping later controls live purchases regardless of a model's score.

Original practice examples below are explanatory only and excluded from the scored package:

| Practice product text | Candidate / action | Why |
|---|---|---|
| `Garlic bulbs — 3 pieces` | `garlic` | Packaging/count does not change identity |
| `brokoli crowns, small pack` | `broccoli` | Local spelling plus presentation |
| `tomato-seasoned noodle cup` | `null` | Flavour word does not make this a tomato |
| `garlic butter toast slices` | `null` | Prepared food, not raw garlic |
| `dishwashing liquid, lemon scent` | `null` | Non-food; no vocabulary match |
| A broad name that could match two vocabulary entries | Apply existing common Malaysian grocery convention **and flag uncertainty** | Current guidelines permit a provisional default, not a live safety decision |

If unsure between ingredient and null, choose null and explain. Do not invent an ingredient ID.
If an ambiguous default is controversial, preserve the uncertainty and request adjudication; do
not silently rewrite the guideline or use a model to resolve it. Mixed/misleading/processed foods
remain null under the current definition. Dataset identity labels never authorize dietary safety.

## Elnamla's preparation and custody checklist

- Obtain Qaid's explicit yes and record date, role, exposure/independence declaration and guideline
  hash. These are human attestations kept in the evaluation record, not auto-populated by code.
- First complete **annotator A's actual human review**. v0.2 says A's existing labels were drafted
  with AI assistance and await Elnamla's review: `evaluation_data.py labels` exports that draft,
  **not completed human annotation**. Use a separate blank A sheet for fresh review if possible.
- Give B only the standalone blank packet. Keep A/B sheets sealed from one another until both
  are complete. Store completed sheets outside Git until consent/redaction and publication are
  agreed. Current package contains no answers, previous uncertainty notes or negative-type hints.
- Verify both complete schemas, matching source/guideline hashes, unchanged texts, exact IDs,
  valid vocabulary/null choices, all 212 labels and uncertainty notes. Converter checks these
  mechanically but cannot verify authorship/blindness. Record missing/exposed cases explicitly.
- Run raw agreement and Cohen's kappa on A vs B using existing `evaluation_data.py agreement`.
  Report item count and label prevalence with kappa, not an invented target or only a percentage.
  Keep pre-adjudication scores and all ambiguous cases, including agreed-but-uncertain items.

Commands from repository root (completed files must be outside Git):

```powershell
py -3.12 ai-service/review/prepare_annotation.py prepare --annotator A --out C:\Platera-review\annotator-A
# Qaid edits a separate copy of annotation-B; Elnamla edits A independently.
py -3.12 ai-service/review/prepare_annotation.py collect --package C:\Platera-review\annotator-A --out C:\Platera-review\A-complete.json
py -3.12 ai-service/review/prepare_annotation.py collect --package C:\Platera-review\annotator-B --out C:\Platera-review\B-complete.json
uv --directory ai-service run --locked python ../scripts/evaluation_data.py agreement C:\Platera-review\A-complete.json C:\Platera-review\B-complete.json
```

`collect` rejects blank labels, invalid IDs, missing batches, duplicate rows, modified text and
unexplained uncertainty. It never fills labels or presents its output as proof of human work.
The original JSON `blind-template.json` is available for someone who prefers the existing format.

## Disagreements and new dataset version

After independent sheets are locked, Elnamla prepares an adjudication table with item ID/text,
A label, B label, each note, proposed decision, final canonical/null, rationale, adjudicator/date
and any catalog evidence. Moayed is the third adjudicator; Garrah verifies catalog definitions.
If Moayed supplied either original independent sheet, designate another human instead of calling
self-review independent. Never settle by majority of model predictions. Unresolved cases remain
explicitly ambiguous/null and receive clarification treatment in the live design.

Create a new independently reviewed release (normally v0.3) even if labels ultimately match:
record human review status/provenance and preserve frozen v0.2 unchanged. Any changed labels,
vocabulary, membership or split create new hashes and declared protocol. Elnamla owns this update;
the helper does not rewrite his dataset. A human sign-off ledger remains blank until actual review.

## Final evaluation protocol EVAL-1 — recommended, pending acceptance

1. Freeze guidelines, canonical catalog meanings, A/B/adjudication and exposure record **before**
   final training. Retain v0.2 preliminary metrics separately (ANN F1 .6122, DNN .5818, logistic
   .6316 on validation). They are not independent final results and test has not been scored by
   the neural trainer. Published gold labels in Git mean secrecy was procedural, not guaranteed.
2. Primary matching protocol: preserve whole ingredient-family and unknown-group separation
   toward 60/20/20; decoys stay with imitated ingredient family. Evaluate unseen-ingredient
   generalization explicitly. Keep the chosen family membership where compatible, record any
   necessary changes, and never choose a seed because its test score is favourable. A per-ingredient
   paraphrase protocol would be a separately named study, not blended with this result.
3. Retrain all six methods against the **same reviewed release**; only train data fits feature
   normalization/weights, validation selects thresholds/epochs/calibration. Freeze method versions,
   hyperparameters, candidate-pool/abstention rules, seed list and artifact/source hashes before
   Elnamla releases/scorers access test predictions. Methods: exact/alias, keyword, RapidFuzz,
   logistic, ANN and DNN. No final result without actual review and reproducible predictions.
4. Score fixed held-out matching once per declared protocol. Pair accuracy/P/R/F1/confusion,
   mention-level accuracy + Wilson95 interval, misleading/hard/unknown/kind breakdowns with
   denominators, abstention coverage/error, CPU p50/p95 latency/hardware. Preserve every failure;
   six misleading test pairs in v0.2 are too small for broad safety claims. If tuning follows a test
   failure, name a new study with new genuinely independent test data; do not reuse the old result
   as an untouched holdout. Reviewed v0.3 alone does not erase prior exposure.
5. CNN: approve six-class source decision and genuine original/session/near-duplicate grouping;
   Elnamla supplies frozen manifest, train/known+unknown validation, known test and independent
   unknown/OOD. Compare CNN and existing majority/colour/gradient baselines on identical splits.
   Report macro/per-class F1/confusion, false acceptance/correct rejection, counts, CPU latency,
   memory and capture/domain limitations. Keep classifier datasets separate from text pairs.
6. Request/search/fuzzy evaluations: Elnamla/Qaid author or review cases independently from the
   model developer, freeze expected normalized hard/soft fields and independent basket oracles,
   and assess hard-constraint feasibility before ranking. Current 38-request/150-search results
   and grammar fixtures remain **development evidence**. Elnamla's implemented runner is reused;
   neither code separation nor an AI-generated draft is itself independent human judgement.
7. Elnamla verifies prediction/schema/hash replay; an independent human reviews conclusions.
   No threshold is chosen after seeing test labels. Final comparison may show conventional
   methods outperform neural methods; record that honestly. #40/#42 acceptance is not claimed.

Coordination deliverable for Elnamla: this packet + blank B package + frozen source/guideline hashes.
He confirms availability/protocol changes through the lead's usual channel. No Slack/email/GitHub
comment was sent; branch handover is reviewable coordination, not invented owner acceptance.
