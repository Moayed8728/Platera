# Phase 6 recovery experiments

Refs #43. Moayed's Cognitive development, with disclosed Codex implementation,
training and reporting assistance. Started from main `55fe4ad`, including
[PR #164](https://github.com/Moayed8728/Platera/pull/164) and the
[failure analysis](FAILURE-ANALYSIS.md). Phase 6 acceptance stays open.

The pipeline and experiments here address confirmed data, calibration and parser
limitations. Model outputs are research proposals. Java retains authority over
ingredient identity and food safety. The live parser remains V5. Camera
recognition and neural matching remain off. Previous development and protected
results retain their original version and decision.

## Data and experiment design

| Source | Material | Label and separation |
|---|---|---|
| [Open Food Facts](https://openfoodfacts.github.io/openfoodfacts-server/api/#before-you-start) | Genuine titles, product IDs, supplied names by language, brands and source categories | Product-category label hints, not verified ingredient equivalence. Database ODbL and individual contents DbCL. The normalized package-insensitive identity is deduplicated, contradictory hints are removed and each brand stays in one partition. |
| [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) | English and Malay labels and aliases from deliberately linked concepts | CC0 with entity IDs and revisions. Concept families stay in one partition. These links need bilingual semantic review, especially cultivar, species and ingredient-form differences. |
| [Wikimedia Commons](https://commons.wikimedia.org/wiki/Help:Machine-readable_data) | Real photographs across six nominal ingredients and eight nominal unknown categories | Per-file CC BY 4.0, CC BY-SA 4.0, CC0 or public-domain metadata, author and file page retained. Category membership supplies weak labels. Exact bytes and perceptual image hashes are screened. Each normalized author stays in one partition. |
| [Public request patterns](request-patterns-development.json) | Existing English, Malay and mixed test patterns | Exposed regression only. The V7-specific quantity and framing checks are authored development fixtures. |

Local raw snapshots, manifests and trained weights live under
`artifacts/phase6-recovery/`. Git carries attributable source links, aggregated
counts, training curves, artifact hashes and code. The product responses contain
no images. Acquisition logs record unavailable endpoints and failed requests.
Use publisher data exports for substantial future Open Food Facts collection.
Honor individual photo attribution and share-alike terms before redistributing
any source files or derivatives.

Four development partitions separate fitting, checkpoint selection, calibration
and scoring. Matching expansion excludes the first pilot benchmark's groups and
normalized identities. The photo split can balance source labels before model
training. Its grouping uses published author strings as a proxy for capture
groups. It does not establish independent photographers behind pseudonyms or
multiple acquisition sources. No protected inputs were used.

## Models and decisions

The matching pilot compares exact and RapidFuzz retrieval, pinned frozen
multilingual E5 similarity, a linear head and compact custom ANN/DNN rerankers.
Pair features use lexical overlap and semantic similarity without a dedicated
flavor keyword. The listwise objective ranks the catalogue against an explicit
no-match logit. Known ambiguous concepts and alias collisions return `ASK`;
low score can return `NO_MATCH`. Neither output authorizes a product or substitutes
for Java validation. Calibration searches a group-separated partition for a 2%
unsupported-name budget and records recall separately from accuracy.

The vision pilot trains a custom CNN and two transfer candidates, MobileNetV3
and EfficientNet-B0. All see real augmentations and an explicit unknown class.
The first two transfer epochs train just the head, then the last backbone
block and head convolution become trainable while pretrained batch normalization
statistics stay fixed. Checkpoint selection uses class-balanced validation loss.
Softmax, known energy relative to the learned unknown logit, prototype similarity
and a combined gate are calibrated separately. The previous frozen references
are measured on the same public pilot benchmark for an apples-to-apples
comparison. The 224 px follow-up uses selection and calibration only after the
128 px benchmark was opened.

The offline V7 grammar adds an explicit quantity-scope check and removes a
bounded set of recognized request frames while preserving original evidence
spans. Approximate amounts, alternatives and per-unit rates can become unresolved
hard fields without losing other confirmed facts. It reuses existing V6
interpretation for other clauses. It does not implement general multilingual
semantic parsing or a new multi-turn memory contract.

See [measured receipts](recovery-pilots.json) and [learning curves](../../evidence/phase6/recovery-pilots.png).

## Measured outcomes

The first commercial-title pilot contained 1,317 rows in four brand-grouped
partitions (762 / 202 / 182 / 171). The DNN scored 155/171 overall and matched
only 4/20 supported names. This ruled out reading the 90.6% total as strong
recognition. The expansion produced 2,411 deduplicated titles and terms
(1,444 / 445 / 384 / 138). It retains 50 explicitly Malay rows across partitions,
seven in the benchmark. There are no reviewed mixed-language or vague benchmark
rows. Ambiguity dispatch was exercised separately with a public input.

| Expanded matching benchmark | Correct of 138 | Matched of 70 supported | False matches of 68 unsupported |
|---|---:|---:|---:|
| Exact | 74 | 6 | 0 |
| RapidFuzz | 109 | 41 | 0 |
| Frozen E5 | 103 | 35 | 0 |
| Listwise linear | 106 | 38 | 0 |
| Listwise ANN | 112 | 45 | 1 |
| Listwise DNN | 110 | 43 | 1 |

The ANN's 81.16% and 1.47% false acceptance on this weak-label pilot are short
of the internal recognition target. A three-answer lead over RapidFuzz cannot
meet the protocol's paired significance criterion even if all three differences
favored the ANN. The dataset mixes category hints and Wikidata concept links.
A useful next corpus must resolve product identity, language and ambiguity
with real review.

Vision acquired 635 Commons JPEGs. After content and visual de-duplication
626 remained (349 training, 114 selection, 77 calibration and 86 benchmark).
The benchmark
has 38 category-labeled known photos and 48 unknown photos.

| Photo pilot | Forced known correct | Known accepted | Correct among accepted | Unknown accepted |
|---|---:|---:|---:|---:|
| Existing color/texture reference | 8/38 | 2/38 | 1/2 | 4/48 |
| Existing custom CNN reference | 7/38 | 15/38 | 2/15 | 9/48 |
| Existing MobileNetV3 reference | 24/38 | 28/38 | 21/28 | 36/48 |
| Existing EfficientNet-B0 reference | 21/38 | 18/38 | 13/18 | 18/48 |
| Recovery custom CNN, combined gate | 16/38 | 6/38 | 6/6 | 0/48 |
| Recovery MobileNetV3, combined gate | 21/38 | 9/38 | 7/9 | 2/48 |
| Recovery EfficientNet-B0, combined gate | 25/38 | 7/38 | 5/7 | 0/48 |

The recovery gates reduce unknown acceptance, with an unacceptable loss of
known coverage. Even 0/48 unknown acceptance leaves substantial statistical
uncertainty on this pilot. At 128 px both transfer models selected epoch 1
before backbone updates. Later fine-tuned checkpoints had worse selection
loss on this small corpus. The 224 px experiment tested whether keeping more
input detail improved selection on this data. It improved the minimum
select-set loss for all three models, but EfficientNet's combined gate was only
9/12 correct at 12/33 coverage on calibration. No benchmark was scored in
that follow-up. The 224 px configuration, weights and curves are recorded.

V5, V6 and V7 each scored 257/257 fields, 92/94 whole requests, zero unsafe
readings and two unnecessary clarifications on the exposed public patterns.
Twelve targeted V7 tests pass. These cover explicitly uncertain amounts,
preserved exclusions/allergies, safe request framing and unchanged live
selection. This supplies regression evidence and no broad NLP gain.

## Reproduce

Run from the repository root using the already locked optional Phase 6
experimental environment. Existing snapshots make exact replay possible
locally. Reacquiring from a live publisher creates a new snapshot and can produce
different counts. Output paths must be new for each receipt.

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$py = 'ai-service/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/recovery'
$root = 'artifacts/phase6-recovery'
$bundle = 'artifacts/phase6/candidate-bundle-v4'
$weights = "$bundle/pretrained"

& $ml "$src/acquire.py" products --out "$root/products-v1"
& $ml "$src/acquire.py" products --out "$root/products-v2" --pages 2
& $ml "$src/acquire.py" concepts --out "$root/concepts-v1"
& $ml "$src/acquire.py" photos --out "$root/photos-v2"
& $ml "$src/matching_data.py" --source "$root/products-v1" --out "$root/matching-data-v1.json"
& $ml "$src/matching.py" --data "$root/matching-data-v1.json" --e5 "$weights/e5" --out "$root/matching-run-v1"
& $ml "$src/matching_data.py" --source "$root/products-v2" --concepts "$root/concepts-v1/manifest.json" --previous "$root/matching-data-v1.json" --out "$root/matching-data-v2.json"
& $ml "$src/matching.py" --data "$root/matching-data-v2.json" --e5 "$weights/e5" --out "$root/matching-run-v2"
& $ml "$src/vision.py" --source "$root/photos-v2" --bundle $weights --out "$root/vision-run-v2"
& $ml "$src/vision_reference.py" --source "$root/photos-v2" --partition "$root/vision-run-v2/partition.json" --bundle $bundle --out "$root/vision-reference.json"
& $ml "$src/vision.py" --source "$root/photos-v2" --bundle $weights --out "$root/vision-run-v3" --image-size 224 --epochs 3 --selection-only
& $py "$src/nlp_benchmark.py" --out "$root/nlp-v7-final.json"
& $ml "$src/publish.py" --root $root --out "$root/recovery-pilots.json" --figure "$root/recovery-pilots.png"

& $ml "$src/infer.py" match --run "$root/matching-run-v2" --data "$root/matching-data-v2.json" --e5 "$weights/e5" --text 'beras' --method dnn
& $ml "$src/infer.py" photo --run "$root/vision-run-v2" --pretrained $weights --image <public-pilot-photo> --method efficientnet-b0 --gate energy+prototype
```

The v2 product acquisition reused cached v1 response files before requesting
more pages. The v2 photo acquisition reused successful v1 API and image files
and added categories without replacing the original snapshot. The first vision
split attempt refused training because selection contained no carrot examples.
The recorded v2 split balances nominal classes at author-group level.

## Evaluation handoff

No pilot is eligible for fresh independent acceptance. The matching set needs
reviewed ingredient identity, balanced matchable and unsupported titles,
ambiguous titles and a meaningful English/Malay/mixed coverage. Film or collect
photos from independent sources and actual capture sessions, verify visible
ingredient identity and OOD category, and retain a separate realistic
development benchmark for screening potential submissions. V7 needs broad
bilingual request coverage and safety review, including composed clauses and
approved memory behavior. Prioritize these data improvements before consuming
another independent test.

Once a new candidate clears representative development screening, deliver
catalogue and data membership hashes, model and dependency hashes, selected
configuration, input/output adapter and risk/coverage evidence to Elnamla.
Coordinate source overlap checks without receiving protected examples, record
scores alongside decisions in the future protocol subject to approval, and
retain all thresholds and approval requirements. Any new protected dataset and
run belong to the evaluator.
