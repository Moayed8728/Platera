# Combined semantic matching reviewer package

This package freezes the selected experimental ANN and DNN, their tokenizer and encoder, calibrated policy, ontology and baseline implementation. It contains no protected examples, reference labels, split seeds or real customer data. It grants no evaluation authorization.

## Labels and authorization

1. The project lead and independent evaluator verify the candidate manifest SHA-256, resolve earlier public-snapshot exposure and approve the exact benchmark and protocol. The retained protected candidate pool has unresolved exposure history. Record its disposition before making an independent acceptance claim.
2. The evaluator freezes reference labels and resolves ambiguity using the included ontology and labeling specification before opening model predictions. Keep reviewers blind to provisional catalogue-selection metadata where possible.
3. The input JSONL has one object per title with `id` and `text`. A separate reference JSONL has the same IDs with `decision` and `concept`. Valid decisions are MATCH, NO_MATCH and ASK. Include an active canonical concept ID on MATCH and an empty concept otherwise. Use one agreed eligibility roster for all candidates and baselines.
4. The evaluator records `AUTHORIZATION.json`. Required fields are `status` with value `AUTHORIZED_ONE_INDEPENDENT_RUN`, `lead_approval_reference`, `evaluator_approval_reference`, `approved_protocol_reference`, `labels_frozen_before_predictions` with value `true`, and `package_sha256`, `input_sha256` and `reference_sha256`. The references must point to actual approval evidence. Protect the approval receipt and both datasets outside the development branch.

## Local commands

Use the Python version and dependency pins in the bundle. The observed Windows CUDA build is recorded in `requirements-runtime.txt`. CPU packages with the equivalent Torch release are acceptable for correctness checks if the evaluator documents the binary and reruns latency on the approved environment.

```powershell
python runtime/combined/review_combined.py --bundle . --demo --device cpu
python runtime/combined/review_combined.py --bundle . --authorization $approval --inputs $titles --reference $labels --out $aggregate --device cuda
```

The demo exercises only four synthetic inputs. Protected scoring validates the approved file and candidate hashes and consumes a local receipt-specific execution lock before model prediction. Keep the lock with the evidence. An authorized evaluator handles recoverable failures under the same protocol.

## Metrics and review

- Exact accuracy requires both the decision and canonical ID where applicable.
- Unsupported false acceptance counts MATCH among reference NO_MATCH rows. Compute the supported recall denominator over reference MATCH records.
- Compute per-outcome and exact-label precision, recall and F1 and record confusion. Verify ASK metrics and coverage separately.
- The scorer uses identical rows for the five simple policies and neural candidates and reports paired exact McNemar comparisons. Apply the approved method names and scope if the official protocol selects a narrower baseline roster.
- The existing Phase 6 thresholds are at least 80% exact accuracy, at most 5% unsupported false acceptance and a positive win margin with exact two-sided p below .05 against the best approved simple method. Academic and independent review gates still apply.

An acceptance decision is a separate recorded reviewer action. The package produces aggregate evidence and does not activate models.
