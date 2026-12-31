# Frozen recall policy extension

This package supplies acceptance policies for the existing combined-development ANN-48 and DNN-96. It requires the original reviewer package with the manifest SHA-256 recorded in this extension. The original fallback package, weight files, encoder, ontology and shortlist remain separately frozen.

## Inference contract

1. Verify the original bundle, extension manifest, model weights and runtime hashes before use. Use the original encoder, candidate engine, rank logits, outcome logits, temperature and title guard.
2. Pass the original head's `ranks`, `logits` and feature arrays to `acceptance_policy.proposal`. It yields the frozen top ingredient and title-only scoring evidence.
3. For each candidate, read `selected_budget` and use that entry in `operating_points`. Read the named fitter from `fitted_models`. Construct the hierarchy array in exactly the original active-ontology order. Pass it, the fitter specification and the proposal to `acceptance_score`.
4. Call `decide` with the frozen margin, threshold and title guards. It returns the original concept index for MATCH, the number of active concepts for NO_MATCH and that number plus one for ASK. Apply the selected `guard` ambiguity option. The `frozen_ask` alternative and other budgets are comparisons.

The extension does not change or replace the original independent scorer. The repository's `recall_study.py demo` command exercises the extension against the original package using four synthetic titles. The synthetic output receipt contains no private labels.

The nominal 4% configurations are frozen development candidates. Before any protected comparison, the project lead and independent evaluator must approve the combined asset hashes, eligibility protocol and independently established labels. Review the protected corpus's unresolved exposure history first. No development diagnostic results confer acceptance or production eligibility.
