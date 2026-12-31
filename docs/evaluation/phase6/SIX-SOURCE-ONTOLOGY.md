# Six-source development ingredient ontology

The Phase 6 semantic-matching branch includes a training-derived recognition ontology and a reproducible weak-label pipeline. It covers product identity across markets and culinary forms. The archived ANN, DNN and vision artifacts remain frozen. This work includes no protected evaluation or neural training.

## Results

The rules screened 469 culinary concept hypotheses. Training produced observations for **405 concepts**, including 67 singletons. The frozen ontology contains **413 entries**, with 8 unobserved legacy entries preserved. Of its **338 supported concepts**, **303** are additions beyond the previous 48. The export retains all 48 old IDs, including 5 with singleton evidence and 8 without observations. The dictionary contains 1,798 aliases across 13 language tags.

| Partition | Original | Retained | MATCH | NO_MATCH | ASK | Quarantine |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Training | 236,840 | 53,738 | 3,917 | 49,769 | 52 | 183,102 |
| Validation | 33,835 | 7,378 | 493 | 6,876 | 9 | 26,457 |

Training has 6 positives per supported concept at the median and 104 concepts with at least 10 positives. Honey has 214 positives. Validation covers 171 of the 338 supported concepts, with seven classes reaching ten positives. The retained training data has negative mentions associated with 247 concepts and ASK alternatives linked to 99. These are related examples, with a single row potentially linked to more than one concept.

| Language cue | Training MATCH | Validation MATCH |
| --- | ---: | ---: |
| English | 1,625 | 207 |
| Malay | 10 | 2 |
| Malay–English | 0 | 0 |
| French | 1,658 | 212 |
| Spanish | 226 | 25 |
| Azerbaijani | 5 | 1 |

The strongest positives come from Open Food Facts, with 3,841 training matches and 477 validation matches. Eight training titles have both Malay and English cues, with four negatives and four quarantines. Script and lexical cues are incomplete. Media and unrelated product labels dominate many sources, and no balance corrections were applied to validation.

### Overlap and review

Audit checks quarantined 2,855 training rows and 1,488 validation rows. Validation flags include 351 exact quantity-folded train titles, 798 possible near-duplicate train titles, four possible branded translation families, 62 exact earlier-development titles and 53 earlier-development barcode matches. Flags can overlap. The historical audit uses five prior development receipts with 4,560 distinct title keys and 2,125 normalized barcodes. Earlier-development overlap in training is logged, so these rows cannot be presented as new independent training novelty. The approximate screen skipped 2,831 oversized blocks and cannot rule out all translations, pack variants or recipe-family overlap.

The 405-row training worklist is a deterministic evidence-stratified review queue. Training examples returned from a non-food source remain a priority for judging how often title and category evidence misidentified intended use. The final corpus is suitable for weak-label review and prototype preparation. A robust multilingual neural training release still needs adjudication and materially more Malay, mixed-language, ambiguity and supported rare-class coverage.

The [aggregate evidence](../../evidence/phase6-ingredient-ontology) includes source, language and rule counts, per-concept coverage, dataset and report receipts. All 15 data artifacts were verified against the manifest. The standalone reviewer ZIP and five-page PDF use the same frozen ontology.

## Dataset and label policy

The supplied train and validation files contain 236,840 and 33,835 rows. The pipeline uses titles and optional category corroboration. It ignores the contents of product formulations when identifying the whole product. The curated rules cover meaningful form distinctions and regional aliases. Observed concepts are discovered only from training. Two distinct product groups with distinct eligible title keys is the minimum for automatic MATCH in this release. This is a support threshold, with confidence tiers that describe the supporting evidence.

The training-only pilot surfaced cases where a food term identified the flavour, composition or name of another product. The final rules distinguish gummy supplements, German soap terms, unregistered forms such as salmon oil and animal analogues. Missing interpretation remains quarantine. The public source name, IDs and group identifiers are for provenance and auditing. Category-only evidence can support an explicit negative. Future learning should exclude source, row IDs, brand IDs and category taxonomy fields as prediction features. Audit scores separately for title-only and metadata-dependent labels. Strong performance on explicit non-food categories could otherwise hide performance on difficult unsupported foods.

Open Food Facts documents ODbL terms for its database and separate terms for individual contents. PriceCatcher's official catalogue states CC BY 4.0. These publisher terms do not establish the precise terms or required attribution for every supplied snapshot. Azerbaijani supermarket provenance at publisher and version level and the specific Open Beauty, Open Products and Open Pet Food Facts snapshot terms remain unresolved. Keep source-derived row exports local pending a provenance and redistribution review. No additional source snapshots were downloaded. [Open Food Facts license documentation](https://openfoodfacts.github.io/openfoodfacts-server/api/tutorials/license-be-on-the-legal-side/) · [PriceCatcher official catalogue](https://data.gov.my/data-catalogue/pricecatcher)

## Matching architecture for an extensible catalogue

| Stage | Recommended design | Development evidence needed |
| --- | --- | --- |
| Baselines | Normalized alias lookup plus RapidFuzz and BM25. Compare with exact cosine over cached multilingual E5 Small, using distinct query and passage prefixes and normalized embeddings. | Recall at K and worst-language coverage, with p50/p95 latency. Keep the previous frozen models for comparison where their 48-class scope applies. |
| Candidate retrieval | Index canonical display names, reviewed aliases and item form descriptors. Merge lexical and dense retrieval while retaining exact identity evidence. Start with a flat vector scan for hundreds of concepts. Benchmark approximate nearest-neighbor indexing as the catalogue grows and justify it by latency and recall. | Candidate recall before ranking and a held-out concept registration test that adds an embedding and local aliases while keeping trained weights fixed. |
| ANN ranker | A shallow shared pair scorer over the query and each shortlisted concept. Use embedding similarity, fine-grained lexical/form agreement and candidate margins. | Measure matching accuracy separately from unsupported false acceptance and ASK recall. Compare to lexical, fixed archive and dense-only baselines on eligible cases. |
| DNN ranker | A residual pair or listwise ranker with a shared candidate scoring function. Trial a multilingual cross-encoder on a small shortlisted set as a latency-bounded challenger. Compare ranking quality and calibration against the shallow ANN. | Contrastive hard negatives from sibling forms, plant/animal analogues and packaged products containing or describing an ingredient. Group-disjoint splits by title, product family and provenance. |
| Open-set decisions | Predict MATCH, NO_MATCH or ASK using absolute score, candidate margin, form conflict and meaningful alternative evidence. Use held-out development calibration. Distinguish a generic ingredient with competing choices from an intelligible out-of-scope item. | Supported coverage at the official unsupported-acceptance limit, calibrated error by language and source, and family-level confusion. Use a properly adjudicated ambiguity set. |

Assign the rankers dynamic input pairs. This lets catalogue registration add or remove candidates without a fixed 48-neuron output layer. Similarity is an aid to retrieval and clarification. It cannot establish cooking equivalence, nutrition or product safety. [Multilingual E5 Small model card](https://huggingface.co/intfloat/multilingual-e5-small)

## Application impact

| Component | Compatibility requirement |
| --- | --- |
| Java and PostgreSQL | The recognition ontology uses stable concept slugs and UUIDs. Existing Java ingredient IDs are authoritative and distinct. The export preserves all 48 prior slugs and contains explicit links for the three reviewed developer fixture IDs. A future reviewed registry must resolve actual production mappings. The existing global alias key needs a deterministic resolution policy for colliding multilingual aliases before broad import. |
| Merchant and Smart Pantry | Merchant product identity, inventory, stock unit and availability remain Java facts. Pantry stores verified ingredient references. A recognized but unregistered term needs review before creating an app-linked item. |
| Recipe discovery, meal planning and repair | Deliver registered ingredient IDs with bounded Java snapshots. The current Python snapshot rejects more than 500 ingredients and duplicate normalized aliases. Shortlist only when it preserves required recipes, exclusions and safety evidence. Return uncertainty when authoritative data cannot support a result. |
| Substitution, nutrition and dietary safety | Knowledge links require review specific to recipe, quantity, diet and evidence. Similarity cannot authorize a substitution or generalize an allergen across an ingredient family. Java independently enforces mandatory constraints and any user confirmation. |
| NLP, vision and Flutter | Use contextual typed NLP mentions to propose recognition candidates in a future reviewed integration. The image classifier's taxonomy and protections stay separate. Flutter continues to send requests through Java and can handle existing clarification responses. |

See [Java knowledge lookup](../../../backend/src/main/java/com/platera/cognitive/KnowledgeRepository.java), [ingredient alias schema](../../../backend/src/main/resources/db/migration/V3__curated_ingredient_knowledge.sql), and [Python snapshot contract](../../../ai-service/app/snapshot.py).

## Reproduction and handoff

From the repository root using the existing local Phase 6 Python environment and development receipts:

```powershell
$ml = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$src = 'ai-service/experiments/phase6/ontology'
$work = 'C:/Platera-review/phase6-ingredient-ontology-v1'
$previous = 'C:/Platera-review/phase6-semantic-matching-v1/semantic-data-v3.json'
$data = 'C:/University 47/SEMESTER 5/Cognitive Computing/PLATERA_six_sources_development'
& $ml "$src/label_development.py" --data-dir $data --legacy-catalog $previous `
  --prior-development docs/evaluation/phase6/matching-development-v1/dataset.json `
  --prior-development artifacts/phase6-recovery/matching-data-v1.json `
  --prior-development artifacts/phase6-recovery/matching-data-v2.json `
  --prior-development artifacts/phase6-readiness/regional-matching-v1.json `
  --prior-development $previous --specification docs/evaluation/phase6/ONTOLOGY-LABELING-SPEC.md `
  --out "$work/release-v1.1/dataset"
& $ml "$src/report.py" --data "$work/release-v1.1/dataset" --out "$work/release-v1.1/report"
& 'ai-service/.venv/Scripts/python.exe' -m pytest "$src/test_ontology.py" -q
```

The pipeline streams CSV rows and writes atomic partition checkpoints tied to policy, input and provenance hashes. Continue an interrupted run at the same path with identical inputs and code. Use a fresh run directory for an intentional change. The reporting script reads the completed aggregate outputs. The [labeling specification](ONTOLOGY-LABELING-SPEC.md) travels with a standalone frozen ontology and rule snapshot for independent reviewers.

AI assistance was used for rule authoring, development label generation, scripts, targeted training-only review and analysis. The blanks in the training worklist are pending reviewer judgments. The automated labels have no independently measured error rate. Phase 6 tracking remains open under #43.
