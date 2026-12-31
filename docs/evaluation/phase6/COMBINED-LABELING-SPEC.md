# Combined semantic matching label specification

Use the frozen `ontology.json` and its alias table. The ontology includes entries with insufficient fitting evidence. Use an active `supported` ID for MATCH. The development protocol required at least three distinct observed fitting product groups before a concept became supported. Recognition does not establish store availability or culinary safety.

| Decision | Evidence | Examples |
| --- | --- | --- |
| MATCH | The whole product is one supported ingredient or supported culinary form. | Fresh ginger, ground ginger, wheat flour and coconut milk each have specific IDs when the title supports the form. |
| NO_MATCH | The whole product is clearly outside the supported identities. | Ginger shampoo, a chicken-flavoured instant snack, chicken and rice pet food. |
| ASK | The wording itself leaves at least two plausible supported identities and a choice matters. | Fresh meat without an animal or cut, or a choice between fresh and ground ginger. |
| Unresolved outside scoring | The evidence is inadequate, contradictory, untranslated or outside the agreed evaluator coverage. | Brand-only titles, contradictory source metadata, forms that cannot be distinguished, questionable overlaps. |

An ingredient mentioned in composition, scent, flavour, colour or a recipe suggestion does not identify the product. Some processed culinary products are eligible when their identity is explicit. Prefer independent reviewer judgment for subjective boundaries and ambiguous names.

The developer data uses categorical rule evidence. The developer treated some corroborating secondary or translated names plus a specific category as proposals. A frozen E5 screen using a fitting-only cosine and margin policy admitted a proposal only when its candidate agreed. Those labels remain weak and should be adjudicated independently before protected scoring. Marketplace source, quality metadata and provenance never serve as prediction inputs.

The trial hypotheses include unsupported-product rejection and genuine ambiguity. Treat epistemic uncertainty as unresolved evidence during labeling. The runtime may abstain through its conservative rejection path if a title is unfamiliar or its evidence is weak. It is evaluated as NO_MATCH for the three-outcome metric, with selective coverage reported separately.

Keep all protected labels and reviewer decisions in the authorized independent workspace. Resolve conflicts before opening predictions. Preserve any later correction as a separate version. No actual protected judgments are included in this package.
