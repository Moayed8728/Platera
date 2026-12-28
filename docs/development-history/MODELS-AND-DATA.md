# Models and data

[Index](MASTER-INDEX.md) · Terms are explained in [Concepts](CONCEPTS.md).

**No neural model is used in the live app.** All three failed their final tests in [Phase 5](phase-5-scientific-evaluation.md).

## Datasets

| Data | Content | Used for | Limits |
|---|---|---|---|
| Names v0.1 | First draft with grouped splits | History only | AI-assisted labels |
| [Names v0.2](../evaluation/matching/v0.2/DATASHEET.md) | 212 names, 48 ingredients, 14 families, 35 look-alikes; 126 / 43 / 43 names | First training and baselines | AI-assisted labels; test labels public in Git |
| Names v0.3 (private) | Same names and splits; labelled by Garrah and Qaid, 40 items settled by Moayed; 15 labels changed | Retraining and final test | Statements on how labels were made are missing |
| [Vegetable photos](../handovers/COG-006-MENDELEY.md) | Mendeley Data, CC BY 4.0. Brinjal, carrot, garlic, ginger, potato, tomato: 3,559 / 1,190 / 1,189 photos | CNN | One source; photo sessions unknown |
| [Onion and chilli photos](../handovers/COG-006-UNKNOWN-VALIDATION.md) | 1,771 photos in 1,333 groups, same source | Setting the rejection limit | Too narrow |
| [Unknown photos v3](../evaluation/images/OOD_COLLECTION.md) | 200 web photos in 8 categories | Final test only, now used up | Not customer photos |
| Phase 6 names and photos (private) | 476 names; photos partly collected | Next final tests | Not labelled by people |

Splits: whole ingredient families or groups of similar photos stay together, so near-copies do not appear in both training and test data. The photo source does not record sessions, so this is not certain for photos.

## Name matching: ANN and DNN

- **Question:** do this name and this ingredient mean the same?
- **Input:** 523 numbers: 11 text-similarity values and 512 marks for extra words.
- **Training:** Adam, learning rate 0.001, batch 32, early stopping, on CPU, a few seconds.

| Model | Layers | Weights | Validation F1, v0.2 | After retraining on v0.3 | Final test |
|---|---|---|---|---|---|
| ANN | 523→32→1 | 16,801 | 0.612 | 0.537 | 26 of 43, failed |
| DNN | 523→64→32→16→1 | 36,161 | 0.582 | 0.566 | 25 of 43, failed |
| Logistic regression | – | – | 0.632 | – | 28 of 43 |
| RapidFuzz | – | – | 0.630 | – | 28 of 43 |

Do not read v0.2 to v0.3 as "worse training": the labels changed too. The committed files in [models/matching-v0.1](../../ai-service/models/matching-v0.1) are the older v0.2 models; the retrained ones are private.

**Why it failed:** the inputs describe spelling. "Telur" and "egg" share no letters that help. A larger network cannot add meaning that is not in its input.

## Photos: CNN

- **Design:** three blocks of convolution, ReLU and pooling (16, 32, 64 filters), then 64 units with dropout. 40,422 weights, 128×128 colour photos, trained from zero.
- **Training:** 30 rounds in 578 seconds on a laptop graphics card. Validation accuracy 98.0%; comparing colours only already gave 87.4%.

| Rejection version | Idea | Outcome |
|---|---|---|
| v1 confidence | Refuse when unsure | Called random noise a potato |
| Gate v1 | Learn what a real vegetable photo looks like, using generated images | 98.2% right among accepted; rule was 99% |
| Gate v2 | Gate v1 and a confidence floor of 0.995 | Accepted 214 of 1,333 onion and chilli groups |
| Gate v3 | Gate v1 and a floor set on those groups | Passed development, **failed the final test: 19 of 200** |

"v1 confidence" and "Gate v1" are two different steps. Some reports use "v1" for either.

**Lesson:** 98% on known photos says nothing about photos of something else.

## Parts without training

Request reading, rules, search, planning, repair, what-if and fuzzy ranking are written by hand. Preference learning is a simple counter per ingredient, not a network. These are the parts customers use today.

## What comes next

Phase 6 plans to try embeddings, which place words with similar meaning close together, and pretrained photo networks. No candidate existed on 28 December 2026. The used test names and photos must not be used to tune them.
