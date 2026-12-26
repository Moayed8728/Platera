# Evaluation harness

Phase 4 preparation for [EVAL-001 #42](https://github.com/Moayed8728/Platera/issues/42), by Omar Elnamla with AI assistance (Claude Code). **Status: proposed; Moayed has not reviewed the format.** It records and scores runs. It has not scored any protected test.

```sh
# Smoke test on development data
uv --directory ai-service run --locked python ../scripts/evaluation_smoke.py --out <new file>.json
# Is the protected data intact and unscored?
uv run --no-project --python 3.12 python scripts/protected_data_check.py
# Tests of the harness itself
uv --directory ai-service run --locked pytest -q ../scripts/tests
```

## Connecting a component

Write a function that takes the scenario's input and returns the output, or `(output, measurements)`. Then:

```python
harness.run("plan-repair", scenarios, repair, evidence="SYNTHETIC_DEVELOPMENT",
            candidate={"id": "repair", "role": "CANDIDATE", "modelVersion": "..."},
            dataset={"id": "...", "version": "...", "sha256": "..."})
```

- A scenario has `id`, `input` and `expected`. Add `"feasible": False` when no valid answer exists.
- Use `"unknown"` as the expected value when the right answer is "no match".
- Raise `IntegrationFailure` when the service failed rather than the model.

Each record keeps the scenario, input, expected and actual output, result, error category, time and measurements. The run adds the commit, model version, dataset version and checksum.

## Kinds of evidence

| `evidence` | Meaning |
|---|---|
| `SYNTHETIC_DEVELOPMENT` | Invented or training data. Shows that things work, not how good they are |
| `VALIDATION` | Data used to choose settings, so the result is optimistic |
| `SIMULATED_PREFERENCE` | A simulated customer, not people |
| `PROTECTED_HELD_OUT` | A frozen test, scored once under the [protocol](FINAL_TEST_PROTOCOL.md) |

A protected run is refused while the [gate](../../scripts/final_test_gate.py) is closed, and its record leaves out the input. Development runs refuse examples marked `test` or `ood`.

## Results of a case

| Category | Meaning |
|---|---|
| `OK` | The expected answer, including correctly finding no solution |
| `MODEL_FAILURE` | A wrong answer, or a crash on valid input |
| `INTEGRATION_FAILURE` | The service could not be reached or broke its contract |
| `TIMEOUT` | No answer before the deadline |

Failures stay in the denominator. A component that could not be measured is `notRun` with a reason and has no numbers.

## Metrics

| Component | Metrics | Measurements the adapter must supply |
|---|---|---|
| `nlp-extraction` | Correct fields, invented fields | — |
| `matching-baseline`, `matching-ann`, `matching-dnn` | Correct names, share accepted, unknown names rejected, macro F1, confusion | — |
| `image-classification` | The same, per class | — |
| `symbolic-reasoning`, `fuzzy-ranking` | Feasible and infeasible cases, hard-rule violations | `hardViolations` |
| `search` | The same, cost against the best possible, states explored | `costCents`, `oracleCostCents`, `states`, `hardViolations` |
| `pantry-balance` | Opening + purchased = used + leftover | `balances` |
| `multi-day-planning` | Feasibility, balances, cost against the best possible | `balances`, `costCents`, `oracleCostCents`, `hardViolations` |
| `plan-repair` | Recovery, changes beyond the smallest repair | `changedEntries`, `oracleChangedEntries`, `hardViolations` |
| `what-if` | Correct outcome, budget increase beyond the smallest one | `deltaCents`, `oracleDeltaCents`, `hardViolations` |
| `adaptive-learning` | Reward against the static policy, regret | `reward`, `staticReward`, `bestReward`, `hardViolations` |

- `hardViolations` counts broken budget, stock, expiry, allergy or confirmation rules. The target is zero.
- An oracle must be calculated by separate code. A value better than the oracle means that the oracle or a rule is wrong.
- Every share has its count, total and 95% interval. `compare` refuses runs with different cases or data.
- Precision and recall on name pairs stay in [matching_baselines.py](../../scripts/matching_baselines.py), and the protected image test in [cnn_final_evaluation.py](../../scripts/cnn_final_evaluation.py).

## Needed from Moayed

1. Accept or change this record format.
2. A version for the planner, repair and what-if. Only ranking, request parsing, learning and the models have one today.
3. The adaptation reward and simulated customers, fixed before the first comparison. The smoke test uses its own: 1 when the liked meal comes first.

## Smoke test, 26 December 2026

Commit `d8de29d`, which contains Moayed's Phase 4 code. [Full record](harness/smoke-2026-12-26-d8de29d.json). **These are not results about quality**: the matching names are the ones the models were trained on, and the rest is invented.

| Component | As expected | Compared with |
|---|---|---|
| Request fields | 9 / 9 | Written answers |
| Matching: exact, ANN, DNN | 53, 89 and 91 / 126 | Training labels |
| Rules | 16 / 16 | Written answers |
| Search: greedy, branch and bound | 30 / 30 each | Separate price calculation |
| Fuzzy ranking | **1 / 2** | [Finding 4](responsible-ai/RESULTS.md) |
| Pantry balances | 5 / 5 | Written answers |
| Multi-day plan | 24 / 24; always the lowest price; 57 / 57 balances exact | Every combination of meals, priced separately |
| Plan repair | 24 / 24; always the fewest package changes | Every possible basket |
| What-if | 26 / 26; always the smallest extra budget | Separate price calculation |
| Learning: consent, reset and limits | **4 / 5** | [Finding 4](responsible-ai/RESULTS.md) |
| Learning: 40 simulated rounds | Ran; liked meal first in **0 / 40**, with and without learning | One simulated customer |
| Image model | Not run | Recognition is withheld |

The plan, repair and what-if cases are small: at most two shops, three ingredients and two recipes.

[Protected data check](harness/protected-data-2026-12-26-d8de29d.json): 42 of 42 passed, and both final tests are closed. It cannot check the files kept outside Git: the photos, near-duplicate photos and the reviewed v0.3 labels.

An [earlier run](harness/smoke-2026-12-26.json) on `2d310d0` had no planning, repair, what-if or learning. Its ranking result, 2 / 2, was wrong: one case passed through an alphabetical tie.
