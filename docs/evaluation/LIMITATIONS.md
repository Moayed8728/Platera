# Evaluation limitations

Report text for EVAL-002 ([#40](https://github.com/Moayed8728/Platera/issues/40)), as of 25 December 2026. Drafted with AI assistance (Claude Code) for Omar Elnamla to review. Update it when a human label review or a held-out test is completed.

Evidence: [matching results](matching/v0.2/results/RESULTS.md), [dataset v0.2](matching/v0.2/DATASHEET.md), [image model review](images/cnn-mendeley-known-v1/REVIEW.md), [second rejection version](images/cnn-mendeley-known-v1/OOD-GATE-V2-REVIEW.md).

**Update, 27 December 2026.** Two statements below have changed since they were written:

- **People have now checked the labels.** Garrah Thabit and Omar Qaid each labelled all 212 names and agreed on 202 (95.3%, kappa 0.949), as recorded by Moayed. The text of 33 names appears in the guidelines they read first; without those, agreement was 171 of 179. Moayed decided the 40 open items and also trains the ANN and DNN, so the test labels were not hidden from the developer.
- **The CNN has a third version.** It accepts 497 of 1,190 validation photos (41.8%), all named correctly, but only 11 of 198 for ginger. It accepts 66 of 1,333 onion and chilli groups, the photos on which its threshold was chosen.

The protected tests have still not been scored. See the [Phase 5 report](../handovers/PHASE5-INDEPENDENT-EVALUATION.md).

## Limitations of the ingredient-matching evaluation

**The labels have not been independently checked.** The matching dataset (version 0.2) contains 212 ingredient and product names, each labelled with one of 48 ingredients or "no match". The names and labels were drafted with an AI assistant. No team member has completed a full review of them, and no second person has labelled them independently. We therefore report no inter-annotator agreement and treat every result based on these labels as preliminary.

This matters in three ways:

- **Some labels may be wrong.** A method can be marked wrong for a correct answer, or right for an incorrect one. The size and direction of this error are unknown.
- **Some items have no single right answer.** Eight items are recorded as uncertain. For example, "onion" could mean red onion or shallot. Without a second annotator, we cannot say how often people would disagree.
- **The names may favour some methods.** They were written for this project and not collected from real shops. Real product names are more varied, and the invented misspellings may not match the mistakes people make.

The Merchant module owner confirmed the 43 ingredients that were not already in the product catalogue. This supports the list of ingredients, not the label given to each name.

**The dataset is small.** The validation and test sets have 43 names each. On the test set, RapidFuzz and logistic regression each matched 25 of 43 names correctly (58%, 95% confidence interval 43% to 72%). Differences of a few names between methods are not meaningful.

**The neural models have validation results only.** On the validation set, the F1 scores were:

| Method | F1 |
|---|---|
| Logistic regression | 0.632 |
| RapidFuzz | 0.630 |
| ANN | 0.612 |
| DNN | 0.582 |
| Keyword match | 0.500 |
| Exact match | 0.400 |

The same data was used to choose each method's threshold, so these scores are likely to be optimistic. We kept the test set closed for the ANN and DNN because its labels had not been reviewed. These results do not show that the neural models are better than the simpler methods.

**The dataset covers English and Malay only, and Malay remains unsolved.** No method matched any of the eight Malay names in the validation set, because the methods compare spelling and cannot link "telur" to "egg".

**What can be concluded.** The evaluation shows that the pipeline is repeatable: related ingredients are kept in the same split, the settings were fixed before the test set was scored, and the recorded neural validation counts were reproduced exactly. It also shows where spelling-based matching fails. It does not establish how accurate the matching would be for real users, and it is not evidence of food or allergy safety.

**Next step.** Two people would label all 212 names separately without seeing the drafts, and a third would settle their disagreements. The instructions and tools for this are ready. The corrected labels would form a new version, the ANN and DNN would be retrained on it, and all methods would be scored again. Those results would be reported separately from the ones above.

## Limitations of the ingredient image model

**The model has validation results only.** The convolutional neural network (CNN) recognises six vegetables: brinjal, carrot, garlic, ginger, potato and tomato. It named 98.0% of 1,190 validation photos correctly (macro F1 0.980). The same photos were used to choose the best training epoch and the confidence settings, so this score is likely to be optimistic. The held-out test photos have not been scored.

**It cannot reliably say "I don't know".** This is the most serious limitation. The model should answer "unknown" when a photo does not show one of its six vegetables. In the first version, we set a confidence threshold that let through at most 5% of the unknown photo groups used for calibration, and found two problems:

- **It rejects most correct photos.** Only 360 of the 1,190 validation photos (30.3%) passed the threshold, although all 360 were named correctly.
- **It still accepts images that are not vegetables.** In a separate check with 600 computer-generated images, the model named a vegetable in 275. It called all 100 images of random noise a potato, almost always with very high confidence.

The generated images are not photographs, so 275 of 600 is not an error rate for real use. It does show that high confidence does not mean the model has recognised something.

A second version adds a check trained on generated images. It accepted 6 of the same 600 images, 2 of 600 new ones and 5 of 500 of kinds it was not trained on. It also accepted 783 of the 1,190 validation photos (65.8%), of which 781 were named correctly. It has not been tested on photographs of anything other than the six vegetables. Its confidence threshold is lower than before, so it may accept more photos of other foods than the first version did. For this reason the feature is still switched off: the default version answers "unknown" to every image, and the app does not use the model.

**The unknown photos were too narrow.** They showed only onions and chillies, from the same source as the training photos. The first version's threshold accepted 66 of 1,333 unknown groups (4.95%, 95% confidence interval 3.9% to 6.3%), but it was chosen and measured on the same photos. The rate for other foods, packaging, people or empty tables is not known and may be higher.

**The photos may be easier than real ones.** They come from one public dataset (Mendeley Data, CC BY 4.0). A simple method that compares only colours already reached 87.4%, and its settings were not searched fully, so the CNN's advantage may be smaller than it looks. Similar images were grouped by content, but the dataset does not record which photos show the same vegetable or were taken in one session. Photos of one vegetable may therefore appear in both the training and validation sets.

**What can be concluded.** A small CNN can separate these six vegetables within this dataset. The results do not show that it would work with photos from a customer's phone, and they say nothing about quantity, freshness, expiry or food safety.

**Next step.** The second version should be checked on the onion and chilli photos. A new set of 200 unknown photos is ready but has not been scored. They are web photos from Wikimedia Commons, not pictures from customers' phones, so they may be clearer and better framed than real ones. The model, threshold and method would be fixed in advance, and the held-out test scored once.
