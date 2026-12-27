# Remaining Phase 5 synthetic studies — final evidence

Prepared and run once on 28 December 2026, from `45c6244` plus the exact source
bytes in [frozen-source.zip](frozen-source.zip). New work authorized by the lead;
no completed component/protected experiment was repeated. No model weights,
protected labels or private photo folders were opened. AI assistance generated
these synthetic scenarios and evaluation code; no human judgment is implied.

## Frozen procedure

[Protocol](protocol.json), [manifest](manifest.json),
[inputs](frozen-inputs.json), [start receipt](run-receipt.json),
[completion receipt](completion-receipt.json), [raw rows](results.json),
[summary](summary.json), [sensitivity CSV](sensitivity.csv),
[independent arithmetic/fixture verification](verification.json).
The protocol, inputs and source archive were written before execution.
Manifest hashes use normalized LF source bytes, with exact original source
in the archive. Every result and start receipt has a retained completion hash.
The runner refuses existing preparation folders and a second run receipt.
No new scientific threshold or activation gate was introduced.

The symbolic arm uses **already saved** public TRAINING proposals from the old
`cog-005-preliminary-family-v1` ANN/DNN experiment, not the final private v0.3
models. Per model, the first 12 non-abstaining and first four abstaining records
are selected by the predeclared rule. Source indices/model versions are frozen;
mention texts and expected matching labels are not imported. Those identical
proposals face 16 new artificial mapping/reference/category/exclusion/diet/
allergen conditions. Rules-off accepts any extant proposal; rules-on uses the
unchanged production `KnowledgeGraph.validate_candidate` and its decision.
The baseline is offline only and never serves an unsafe basket.

## Symbolic result

| Per model, same 256 conditional cases | Rules off | Rules on |
|---|---|---|
| Accepted prohibited mapping/safety declarations | 84 | 0 |
| Accepted unknown-evidence declarations | 60 | 0 |
| Valid accepted, among valid cases with a cached proposal | 48/48 | 48/48 |
| Valid accepted, including missing-proposal cases | 48/64 (75%) | 48/64 (75%) |
| No proposal supplied, all scene types | 64 abstentions | 64 abstentions |

Each model has 192 cases with a proposal and 64 without, totaling 256; across
both models there are **512** conditional cases. Rules-on matches all declared
oracle decisions. There are no rule-induced misses among the 48 available valid
proposals per model. Overall valid recall stays at 75% because rules do not invent
a match after model abstention. Without rules, 144/192 (75%) emitted proposals
violate a prohibition or lack required safety evidence in this **intentionally
balanced artificial workload**. This rate is not a deployment-risk estimate.

The same cached proposals recur across scenes; 512 is not 512 independent samples
and no population confidence interval is claimed. These trials isolate validation
effects; they do not measure current matcher accuracy, whole-meal feasibility,
substitution-consent coverage, or real-world biological safety. The original
16-case rule checks remain separate historical evidence.

## Ranking sensitivity result

Sixty newly generated menus each contain six feasible single-ingredient recipes
and three hard-invalid controls (overbudget, declared allergen and unknown product
allergens). Same snapshot, pantry, budget and preferred ingredients are used for
every configuration. The nominal row executes the production ranker unchanged.
Twelve predeclared interventions change global low/middle/high membership knots
for both input/output sets while retaining the rule base, weighted tie-break,
101-point centroid grid and hard validation. No production source is patched on
disk; a bounded offline context restores the membership function after each row.

| Measure | Actual result |
|---|---|
| Menu/configuration trials | 60 × 13 = 780 |
| Maximum top-choice changes relative to nominal | 3/60 (5%); other configurations changed 0/60 |
| Pair order inversions | 0–21 out of 900 comparisons per configuration |
| Maximum mean absolute fuzzy-score change | 1.5613 points on a 0–100 scale |
| Maximum single-candidate score change | 4.2783 points |
| Hard-invalid candidates admitted / invalid control trials | **0/2,340** |
| Valid candidate-set mismatches | **0/780** |
| Nominal fuzzy winner agrees with weighted baseline | 56/60 (93.33%) |

Winner agreement with weighted ranking is not human suitability or evidence of
superiority. Interventions/menus are paired and correlated, not independent
replications. No breakpoint is chosen for deployment. Median end-to-end ranking
times, including validation, are retained per configuration in the CSV; the
nominal median was 3.329 ms/menu on the recorded machine. These are not neural
inference times. Quantities, recipe diversity and pantry distributions are
synthetic; sensitivity could be greater on other menus.

## Commands

Read-only review of the retained result (recommended; no inference):

```powershell
uv run --project ai-service --locked python scripts/phase5_completion_studies.py audit docs/evaluation/phase5/completion-study-v1
uv run --project ai-service --locked python scripts/phase5_completion_verify.py docs/evaluation/phase5/completion-study-v1
```

The second verifier uses only the standard library, imports no candidate code,
derives decisions from the serialized synthetic facts and independently checks
rank ordering, weighted scores, inversion counts, top switches and score deltas.
It verifies **512 symbolic and 780 ranking rows**, not human acceptance.

For an explicitly authorized reproducibility investigation only, extract the
recorded source archive into an isolated checkout and use fresh output paths:

```powershell
uv run --project ai-service --locked python scripts/phase5_completion_studies.py prepare --out <new-study-directory>
uv run --project ai-service --locked python scripts/phase5_completion_studies.py run <new-study-directory>
uv run --project ai-service --locked --with matplotlib==3.11.2 python scripts/phase5_completion_studies.py plot <study-directory> --out <new-figure-directory>
```

Do not rerun these or earlier experiments for closure paperwork. Figures are
[symbolic ablation](../../../evidence/phase5/completion-study-v1/symbolic-ablation.png)
and [ranking sensitivity](../../../evidence/phase5/completion-study-v1/ranking-sensitivity.png);
[plot environment](../../../evidence/phase5/completion-study-v1/plot-environment.json)
records matplotlib 3.11.2/Python 3.12.7. Runtime dependency locks are unchanged.
The [environment supplement](environment.json) records the machine and disclosed
non-isolated timing conditions. Two narrow .gitattributes entries preserve the
original Windows run-receipt/CSV bytes exactly, rather than rewriting frozen
receipt hashes during Git line-ending conversion.
All neural activation decisions remain **KEEP_OFF**.
