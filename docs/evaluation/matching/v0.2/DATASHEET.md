# Ingredient matching dataset v0.2 — datasheet

Task [EVAL-002 #40](https://github.com/Moayed8728/Platera/issues/40). Status: **draft, pending Omar Elnamla's human label review, an independent second annotator and Moayed's protocol review**. v0.2 extends [v0.1](../v0.1/DATASHEET.md) and replaces it as the working version. v0.1 stays in Git, unchanged and reproducible, as a historical record. Neither version is assessed evidence until the reviews below are recorded.

## What changed from v0.1

| Change | Why |
|---|---|
| 35 **decoys**: products that look like a family ingredient but are not that ingredient, labelled `null` | The matching task must reject flavoured products, misleading names, category differences and unsupported equivalence claims, not reward text similarity |
| 2 **ambiguous** mentions (`onion`, `chilli`) labelled with the most common default plus an uncertainty note | Ambiguity must be visible, not hidden in a confident label |
| **Uncertainty notes** on 6 existing labels | Records debatable labels found during review instead of silently relabelling them |
| New split seed `platera-eval-002-v0.2` | A new version gets a fresh seeded split; see the warning below |

**Warning.** v0.2's split differs from v0.1's. Families that were in v0.1's test (alliums, dairy-milk, leafy-greens) are in v0.2's train or validation. No model has been tuned on v0.1, so nothing leaked. But v0.1's test families must not be described as held out from anything trained on v0.2.

## Unit, labels and pairs

A **mention** is a shopper-, recipe- or product-label-style string. Its label is one canonical ingredient id, or `null` when no vocabulary entry is the **same ingredient**. The [annotation guidelines](../ANNOTATION_GUIDELINES.md) define "same ingredient": usable in a recipe in place of the canonical without changing the dish's nature or making a safety claim.

| Pair `negativeType` | Meaning |
|---|---|
| `null` (label 1) | The mention's own canonical ingredient |
| `hard` | Another ingredient of the same lexically confusable family |
| `misleading` | The ingredient a decoy imitates, such as `chicken-flavoured instant noodles` → `chicken stock` |
| `ordinary` | Two seeded ingredients from other families in the same split |
| `unknown` | Three seeded candidates for an out-of-scope mention |

Decoy kinds: `flavoured` (8), `category-difference` (14), `unsupported-claim` (7), `misleading-name` (6).

## Source, rights and personal data

All text is original synthetic content written for PLATERA in December 2026. No scraping, licensed third-party data, paid services or personal data was used, and it may be used freely within the project. **Synthetic assumption:** apart from the five catalog fixtures (chicken breast, broccoli, cauliflower, milk, eggs), the ingredients are not Merchant catalog facts yet. Garrah's catalog metadata should confirm or replace them.

## Composition

| | Count |
|---|---|
| Canonical ingredients | 48 in 14 families |
| In-scope mentions | 168: canonical 47, local (Malay) 42, alias 25, misspelling 21, descriptive 12, package 12, plural 4, spelling variant 3, ambiguous 2 |
| Decoys (label `null`) | 35 |
| Out-of-scope mentions | 9 in 3 groups |
| Uncertain labels | 8 (6 notes on existing labels + 2 ambiguous) |

## Splits (frozen by `scripts/evaluation_data.py build`)

Whole families, including their decoys, and whole unknown groups are the split unit. No ingredient, alias, decoy or hard-negative pair crosses splits.

| Split | Families | Mentions (null / decoys) | Pairs (misleading) | Uncertain | SHA-256 of `[id, text, label]` |
|---|---|---|---|---|---|
| train | alliums, brassica, chicken, chili, coconut, nightshade-tubers, seafood, soy | 126 (24 / 21) | 707 (21) | 6 | `25ccb2109ddefe90802250ce890c7b8ad34f861ee93e3a79bc45d5913c60427f` |
| validation | dairy-milk, eggs, leafy-greens | 43 (11 / 8) | 209 (8) | 1 | `9ea1978b7358ab8b1b82c6719208e0ee9e402e9f703117fb4eb0e23bbb4f6152` |
| test | noodles, red-meat, rice | 43 (9 / 6) | 225 (6) | 1 | `54e7652ca273565118640b270b46a3560de8c7869eeb1118eb3a0137ff30c87b` |

Source `dataset.json` SHA-256 (canonical JSON): `fb7e25cb368c1def2ebcbdd78505f4618f7e008a7ed2f032a13eda0fb0aa2062`. The test split has only **6 misleading pairs**, too few to compare methods on that slice alone.

The audit warns that the canonical words `chicken`, `fresh` and `milk` appear in both train and validation. This is deliberate cross-family lexical overlap, not identity leakage.

## Audits

`check` runs every [v0.1 audit](../v0.1/DATASHEET.md#leakage-and-label-audits) and also fails when a decoy has an unknown kind or imitates an ingredient outside its own family. The test split is protected by procedure: `export` and `matching_baselines.py` refuse it without an explicit final-run flag. Test labels are visible in Git, so review enforces that they stay out of tuning.

## Uncertain labels and reviewer notes

| Mention | Label | Note |
|---|---|---|
| `mutton shoulder` | lamb-shoulder | Mutton is older sheep; a culinary substitute, not strictly the same |
| `evaporated creamer, tin` | evaporated-milk | Many creamers are vegetable-fat blends; the label must be checked |
| `stock cube, chicken flavour` | chicken-stock | A bouillon cube makes stock but is a different product form |
| `ketchup` | tomato-sauce | Local "sos tomato" is ketchup-like; Western tomato sauce differs |
| `anchovy` | anchovies (dried) | The singular may mean fresh fish |
| `soy sauce` | light-soy-sauce | Usually light soy sauce, but can mean either |
| `onion` | red-onion | Could be red onion or shallot |
| `chilli` | fresh-red-chili | Could be fresh or dried |

The second annotator should label these blind. Disagreements go to adjudication, which may relabel an item `null` or split the vocabulary.

## Annotation status

| Review | Who | Date | Result |
|---|---|---|---|
| Annotator A human review | Omar Elnamla | pending | AI-assisted draft labels not yet reviewed |
| Independent annotator B (`evaluation_data.py blind B`) | to be agreed with Moayed | pending | — |
| Adjudication | to be agreed | pending | — |
| Protocol review | Moayed Mohamed | pending | — |

**No agreement figure is claimed.**

## Limitations and biases

All [v0.1 limitations](../v0.1/DATASHEET.md#known-limitations-and-biases) still apply: small size, English and Malay only, one author, invented misspellings, and one person's choice of families. In addition:

- Decoys were written by the same author. Real product names are more varied and may be harder.
- "Same ingredient" is a culinary judgement. It is not a food-safety, allergen or dietary assurance, and a match never certifies allergen compatibility.
- Grouping by family means test measures generalisation to **unseen ingredients**. String baselines cannot learn Malay local names they have never seen, which by design makes this protocol hard.

## Reconstruction

`uv --directory ai-service run --locked python ../scripts/evaluation_data.py build` (Python 3.12 standard library only). Tests: `uv --directory ai-service run --locked pytest ../scripts/tests -q`. Baselines and results: [results](results/RESULTS.md).
