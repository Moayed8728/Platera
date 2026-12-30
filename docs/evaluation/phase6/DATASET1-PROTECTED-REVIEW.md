# Dataset 1 independent review and scoring

Refs #43. This narrows the protected multiclass run to Dataset 1. Dataset 2 is excluded because the previous screen retained only 15 images and only two supported images from one PLATERA class. The frozen model files, taxonomy, preprocessing, CUDA precision, calibration and thresholds remain in their original receipts.

## Review and record the exact roster

1. Open the private Dataset 1 review index and compare the proposal SHA-256 with the supplied checklist. Review the class samples, quality flags and exclusion ledger. The proposal contains source folder labels. Its inventory and bytes were verified automatically. Semantic label checks and decisions about perceptual matches belong to the independent reviewer.
2. Review questionable perceptual cases, starting with the low-content-agreement queue. The image-pair scores only help order the work. Confirmed byte and decoded-pixel duplicates remain excluded. For any restoration, record the reviewed photo, the available matched references and the rationale that the images are distinct. For any quality or label exclusion, record the affected image and reason. Make a new Dataset 1-only proposal and verify its counts, unique bytes and pixels, label mapping and leakage status. Never overwrite the prior proposal or private ledger.
3. Omar Elnamla records independent approval of the final proposal SHA-256 in the agreed team approval record. If the roster stays the same, use the supplied proposal checksum. If it changes, use the new checksum. Save the review link or identifiable record privately alongside the proposal. The following JSON fields bind approval to the exact bytes. Use them after the actual personal approval exists.

```json
{
  "reviewer": "Omar Elnamla",
  "approvedProposalSha256": "<the exact independently approved proposal SHA-256>",
  "approvalRecord": "<link or identifier of the actual independent approval>"
}
```

The proposal retains `REVIEW_REQUIRED`. The sealing command writes a new receipt after approval. The scorer requires the sealed manifest SHA-256, the matching development corpus and both paired baseline receipts. The proposed roster cannot be scored directly.

## Run once after independent approval

From the PLATERA repository root, use the existing locked Phase 6 environment and the original CUDA device precision. Keep all row-level material in the private reviewer directory. Supply a fresh output location.

```powershell
$d1Python = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$d1Code = 'ai-service/experiments/phase6'
$d1Private = '<private review directory>'
$d1Protected = '<authorized Dataset 1 directory>'
$d1Dev = 'artifacts/phase6-multiclass/corpus-v2/manifest.json'
$d1Frozen = 'artifacts/phase6-multiclass/frozen-v1'
$d1Ready = "$d1Private/dataset1-reviewed.json"
$d1Baselines = "$d1Private/paired-baselines"
$d1Results = "$d1Private/aggregate-results"
$d1Digests = [ordered]@{
  'dino-adapted' = '9cf085dc97bb2dcd448aa50581908bdb7b6c2f28573b0e2e0e6914f584e786aa'
  'efficientnet-b0' = '203d9f37cce6e044d4913514cfae6944ed6698ba2fa2ca7f47fa0f81f8616a3e'
}
& $d1Python "$d1Code/multiclass_dataset1_review.py" seal-independent-review --proposal "$d1Private/dataset1-review-manifest.json" --approval "$d1Private/elnamla-approval.json" --out $d1Ready
if ($LASTEXITCODE -ne 0) { throw 'The independent review receipt was not created' }
$d1ReadySha = (Get-FileHash -LiteralPath $d1Ready -Algorithm SHA256).Hash.ToLowerInvariant()
& $d1Python "$d1Code/multiclass_dataset1_review.py" pair-approved-baselines --authorized --manifest $d1Ready --manifest-sha256 $d1ReadySha --development-manifest $d1Dev --dataset-1 $d1Protected --bundle 'artifacts/phase6/candidate-bundle-v4' --out $d1Baselines
if ($LASTEXITCODE -ne 0) { throw 'The approved paired baseline receipts were not created' }
New-Item -ItemType Directory -Path $d1Results -ErrorAction Stop | Out-Null
foreach ($d1Candidate in $d1Digests.Keys) {
    & $d1Python "$d1Code/multiclass_evaluate.py" score-protected --authorized --bundle "$d1Frozen/$d1Candidate" --receipt-sha256 $d1Digests[$d1Candidate] --test-manifest $d1Ready --test-manifest-sha256 $d1ReadySha --dataset-1 $d1Protected --baseline-predictions "$d1Baselines/phase5-cnn-gate-v3.json" --additional-baseline "$d1Baselines/colour-texture.json" --device cuda --out "$d1Results/$d1Candidate.json"
    if ($LASTEXITCODE -ne 0) { throw "Protected scoring failed for $d1Candidate. Preserve the evidence before investigating." }
}
& $d1Python "$d1Code/multiclass_protected_charts.py" --frozen-root $d1Frozen --scoring-results $d1Results --out "$d1Private/final-graphs"
```

Use this Dataset 1 scorer from the scoped branch. The scorer embedded in the frozen packages is retained for the original two-dataset study. Candidate weights and operational settings in the new run are still verified against those unchanged packages. The comparison uses the approved colour/texture logistic baseline and Phase 5 CNN gate v3. It reports each exact paired McNemar test on the same supported photographs and identifies the best baseline by correctly accepted supported images. A tie requires significant improvement against both tied baselines.

The accepted-accuracy threshold is at least 95%, coverage at least 70%, and unsupported/unknown false acceptance at most 5%. Statistical improvement requires more wins than losses and a two-sided p-value below 0.05. Dataset 1 measures unsupported produce in the trained taxonomy. Its absence of genuinely unfamiliar labels leaves real unfamiliar-object rejection unverified. Record the results and decision independently. Both candidates remain withheld.
