# Ingredient matching annotation guidelines

These guidelines apply to every version of the [EVAL-002](https://github.com/Moayed8728/Platera/issues/40) ingredient matching dataset, from v0.2 on. Annotators label blind from a sheet made by `evaluation_data.py blind <name>`. Do not open `dataset.json` or another annotator's sheet.

## The question

For each mention, choose the **one** vocabulary ingredient that the mention *is*, or `null` if none is.

A mention **is** an ingredient when a cook could use it in place of the canonical ingredient in an ordinary recipe without changing what the dish is, and the substitution needs no safety, dietary or nutritional claim. Text similarity is not evidence: `chicken nuggets` resembles `chicken breast` but is a different product.

## Label `null` when

| Case | Examples |
|---|---|
| Flavoured product: the ingredient is only a flavour | chicken-flavoured instant noodles, salted egg potato chips, prawn crackers |
| Misleading name: the ingredient word names something else | milk chocolate bar, coconut cookies, rice vinegar |
| Category difference: a prepared or processed product made from the ingredient | chicken nuggets, garlic bread, tomato soup, potato chips |
| Unsupported claim: sold as a replacement, but not the same ingredient | plant-based chicken-style pieces, egg substitute powder, soy milk for milk |
| Out of scope: not a grocery ingredient, not in the vocabulary, or too vague | dish soap, saffron threads, something for dinner |

## Choose the ingredient when

- **Alias, local or other-language name:** santan → coconut milk, ayam → whole chicken.
- **Misspelling or spelling variant:** chiken breast, chilli.
- **Plural, package or size label:** Broccoli, 250 g; eggs, six pack.
- **Descriptive phrase with no change of product:** boneless chicken breast.

## Ambiguity and uncertainty

- If a mention can reasonably mean more than one vocabulary ingredient, choose the most common Malaysian grocery meaning and **write a note** in the sheet's `notes` (add it if missing), keyed by mention id. Examples: `onion`, `soy sauce`.
- If you cannot decide between an ingredient and `null`, choose `null` and write a note. A false "same ingredient" claim is worse than a missed match.
- Never infer allergen, halal, vegetarian or other dietary status from a name. This dataset makes no such claim.

## Process

1. Label every mention. Leave none blank.
2. Return the sheet to the evaluation owner. Agreement (raw and Cohen's kappa) is computed with `evaluation_data.py agreement`.
3. A third team member adjudicates each disagreement. The datasheet records the decision and the reason.
4. Adjudicated changes create a new dataset version with new split hashes. A frozen version is never edited in place.

## Adding items

New mentions and decoys go in the family whose ingredients they resemble, so they share that family's split. A decoy names the ingredient it imitates (`decoyFor`), which must belong to the same family. Use original or permitted text only, with no personal data.
