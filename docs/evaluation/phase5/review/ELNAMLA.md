# Omar Elnamla: custodian, author and independent evaluator

## Prepare the human packets

Use the README prepare command. Author **40 new, distinct prompt texts** in inputs-to-author.json without consulting model outputs or existing failure lists. Cover budgets, numeric/text servings, ingredient preference/exclusion, preparation limits, dietary/allergy restrictions, missing/ambiguous/conflicting information. Use synthetic requests and canonical vocabulary; preserve realistic ambiguity. Do not generate expected labels using the candidate. Freeze an appropriate diverse set before any evaluation. Fill your actual authorship date, evidence record and prediction-exposure declaration in custodian.json; keep all files private.

The template contains 38 existing suitability requests and factual catalog/fixture overrides, with gold fields removed. This is an exposed legacy benchmark; prior knowledge must be declared, not described as unseen. If a broader genuinely unseen suitability claim is needed, propose its case count and multi-recipe scope for approval before a new study. Do not silently replace the 38-case denominator.

Run distribute, privately send each reviewer only their folder, receive completed sheets, validate and compare. Independently verify actual personal records and input hashes. Resolve disagreements with a person who did not supply either initial sheet. Keep Moayed/the model developer away from protected test labels; nominate an independent adjudicator for these new evaluation labels. Record exclusions and agreement denominators. The compare command deliberately does not auto-release labels or settle disagreement by predictions.

After lock, run the frozen parser and keyword baseline on identical reviewed cases and score normalized fields separately from clarification. Score top recommendation against independently acceptable recipe sets and hard feasibility, not a satisfaction proxy. Publish denominators, all failures, timing, hashes and limitations. No 80%/85% threshold changes. Existing component experiments must not be rerun as a substitute for human judgment.

## Exact protected protocol preparation

Work in your controlled evaluation checkout with private data and the lead's known-image custody access. Edit the existing final-test-protocol.json locally; do not commit protected labels, raw photos or private data. Matching requires datasetDirectory, splitSha256 (train/validation/test map from the actual reviewed release), neuralDirectory, neuralManifestSha256 and a new resultFile. It must be HUMAN_REVIEWED with review.json; model report must match manifest and split hashes and testScored=false. Use the already trained release-compatible artifacts; do not refit as part of preparation.

Image requires final modelDirectory, its correct manifestFile/manifestSha256 (the v3 candidate uses ood-gate-v3-review-manifest.json), oodManifest/oodManifestSha256 and a new resultFile. Personally confirm, with evidence links, both the six-class split at revision 481b45a and the onion/chilli calibration pool. Preserve the unverified capture-session disclosure. Confirm exact candidate/loader compatibility; do not default to the original failed candidate. Existing model hashes and v3 development results remain immutable.

Run `py -3.12 scripts/final_test_gate.py` after paths/hashes are frozen. The printed study checksums are provisional until that metadata is final. For **each** of matching and image, personally provide evaluationOwner.acceptedOn, acceptedSha256 equal to that exact study digest, and record linking your actual acceptance. Moayed separately supplies his projectLead fields and dated run authorization. Do not fill his entries yourself or treat the proposed/draft protocol as signed. Changing any frozen study field invalidates both checksum acceptances.

Only when the gate says OPEN and you personally verify the linked records may you score once:

```powershell
# Actual absolute private paths are supplied by the custodian, not guessed by the developer.
uv --directory ai-service/training run --locked python ../../scripts/matching_baselines.py --dir <frozen-private-reviewed-v0.3-directory> --neural <this-checkout-ai-service-directory> --final --out <exact-declared-matching-resultFile>
uv --directory ai-service/training run --locked python ../../scripts/cnn_final_evaluation.py --known-manifest <frozen-split-folder> --known-images <private-known-image-folder> --ood <private-ood-v3-folder>
```

The CNN scorer writes the declared resultFile itself. Results must not already exist; do not delete them to rerun. Matching compares exact/keyword/RapidFuzz/logistic/ANN/DNN; CNN compares the six-class candidate with majority/colour/gradient baselines on identical protected cases. Retain failures and single-run limitations. Review aggregate outputs for privacy before sharing; do not send protected labels/photos to Moayed or an AI service. Publish reviewed, non-label-bearing aggregate evidence under docs/evaluation/phase5 via your scoped branch, and personal evaluation conclusions on #42/#24/#25. Keep raw results, final protocol copy and labels in private custody with checksums.

## Submission locations

Private root: C:\Platera-review\phase5-acceptance-ec8ee6b (or your own approved equivalent outside the repository). Human sheets: qaid/labels.json and garrah/labels.json, each with its own attestation. Custody metadata: freeze.json, custodian.json; comparison: agreement.json. Keep an independent adjudication record and frozen final release privately. Public review evidence: your own #42 comments with hashes/aggregate counts and links; protected protocol acceptance records may link existing genuine records. No messages have been sent or signatures supplied by this packet.
