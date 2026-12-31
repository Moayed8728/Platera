# PLATERA ingredient identity labeling specification

**Release `platera-ingredient-labels-v1.1`** · Culinary product recognition

## Labeling unit

Read the product title and ask what the whole product is. The catalogue category and brand can corroborate a title. Use the size or pack only to resolve product-family overlap. Ingredient composition, brand, source, region, price, packaging and a nearest-neighbor guess cannot establish identity. An ingredient may be an input to the product without identifying the product itself.

| Decision | Required evidence | Examples |
| --- | --- | --- |
| MATCH | One eligible canonical concept. Its name, form and aliases agree with the whole product. | Fresh ginger → `ginger`. Ground ginger → `ground-ginger`. `Tepung gandum` → `wheat-flour`. Canned tomatoes → `canned-tomato`. |
| NO_MATCH | The product has an explicit, intelligible identity outside the supported culinary catalogue. | Ginger shampoo, ginger-flavoured soft drink, apple cider vinegar gummies. |
| ASK | The intelligible title refers to multiple materially different supported possibilities and resolving the difference would change the result. | Fresh meat with no animal or cut specified. “Basmati rice or jasmine rice.” |
| QUARANTINE | Evidence is missing, contradictory or too weak to support the other decisions. | Untranslated foreign wording, questionable metadata, a singleton concept, or a suspected duplicated validation product. |

For MATCH, attach exactly one stable slug and keep the supporting evidence. For ASK, retain plausible alternatives as a guide to clarification, without selecting a canonical identity. An explicit but currently unsupported culinary form is an unresolved ontology gap when a legacy or weak rule cannot establish the distinction. Preserve it as QUARANTINE during development. A reviewer may record an explicit unsupported identity as NO_MATCH under the frozen evaluation taxonomy, but must document the distinction from unclear wording. Never derive an allergy, diet, ingredient list, nutrition claim, or substitution from a recognition label.

## Frozen ontology and aliases

- `ontology.json` and `ontology.csv` contain the stable slug, ontology UUID, hierarchy, coverage and status. Slugs already present in the previous 48-entry catalogue remain unchanged. The three explicitly linked Java fixture UUIDs retain their existing values. The other ontology UUIDs identify recognition concepts and do not establish a Java registration.
- A new supported concept needs two distinct product groups with corroborating title matches in the training partition, after quantity-folded title deduplication. A training singleton is recorded as a candidate with insufficient support. A previously registered concept without an observation remains in the ontology for compatibility. Neither status generates new automatic MATCH labels for this release.
- Treat white, brown, basmati and jasmine rice as distinct where the title supports the distinction. Keep equivalent name translations under the same concept. Preserve culinary differences such as ground versus fresh, and plain versus a different ingredient or product form. Do not split brands or package sizes.
- `aliases.json` and `aliases.csv` preserve authored multilingual aliases. Language hints describe lexical or script evidence, not verified locale. `und` is unresolved, including shared spellings. `ms-en` requires cues from both languages.

## Evidence and review

Record the rule or human evidence, language cue, any alternative IDs and the reason for quarantine. Evidence tiers are categorical. `title` means identifiable from the title rules, `title+category` uses structured category agreement, and `source-taxonomy` is only negative evidence from an explicit taxonomy. `review` and `unresolved` require adjudication. No calibrated probabilities are supplied.

Review likely errors by decision, source and language with the training worklist. Review prepared products, flavour references, plant-based analogues, transliterations, form qualifiers, broad ingredient families and alias collisions first. A reviewer should record the corrected decision and evidence. Keep adjudication versioned and preserve the original weak labels and frozen ontology.

## Partition boundaries and reproducibility

The runner reads only the supplied `train.csv` and `validation.csv` under the named development directory. It checks both inputs against their supplied hashes. It exports and hashes the training-derived ontology before reading validation. Each row stays in its original partition. Later validation cannot add aliases or classes. `manifest.json` binds the inputs, rule table, policy, earlier development receipts, output files and frozen ontology.

Checks use normalized and quantity-folded titles, group and record IDs, source product IDs, permitted historic titles and normalized Open Facts barcode keys. Blocked title similarity and comparable branded families flag uncertain variants and potential translations. Ambiguous validation findings are quarantined, and only the first occurrence of a repeated quantity-folded title is eligible in its supplied partition. Blocked search is partial and cannot establish that all independently phrased translations, brandless variants or formulation families were removed. No protected datasets are used for comparison.

## Independent use

Hand the reviewer this specification, `ontology.json`, the alias exports and `manifest.json`. Keep original labels and examples in the reviewer's protected workspace. The reviewer can use `frozen-labeler.py`, `frozen-concept-rules.psv` and `legacy-48-catalog.json` to reproduce rule proposals with Python 3.12, without product IDs or sources influencing product identity. Resolve rule proposals against the frozen concept statuses. Independently establish labels under the approved evaluation protocol. A rule proposal is not independent ground truth. Record unresolved or out-of-scope items separately and follow the approved rules for scoring and disclosure. The development runner is restricted to its two development files.
