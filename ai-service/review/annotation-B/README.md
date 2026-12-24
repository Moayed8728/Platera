# Qaid's ingredient labelling packet

Use this packet after you personally accept the role with Omar Elnamla. Open `vocabulary.csv`
and work through the eight `batch-*.csv` files one at a time. Each has 30 rows except the final two.

For each row, enter one vocabulary ID under `label`, or enter `null` if none is the same
ingredient in an ordinary recipe. An alias, spelling or package size may still be the same
ingredient. A flavour, substitute or processed derivative does not count. For example, `Garlic
bulbs — 3 pieces` is `garlic`, while `garlic butter toast slices` is `null`. Treat these as
ingredient-identity decisions only. They do not establish allergy, halal or other safety facts.

Fill `uncertain` with `yes` or `no`. Explain any `yes` in `notes`. When two vocabulary ingredients
are plausible, choose the common Malaysian grocery meaning and record the assumption. When
you cannot decide between a match and null, enter `null` and explain. Leave `id` and `mention`
unchanged. Blank labels are incomplete.

Keep your filled copy outside Git and send it privately to Elnamla, along with any prior exposure
to labels or model predictions. Use only this blank packet and vocabulary while working. Elnamla
will compare complete sealed sheets and coordinate adjudication. The JSON template is an
alternative to the CSVs if you prefer the existing format. This packet contains no answers.
