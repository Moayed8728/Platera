# COG-006 unknown-validation review

The prepared pool uses the locally held **onion and chilli** folders from the same
[Mendeley Vegetable Recognition Dataset V1](https://data.mendeley.com/datasets/chv7dmvtfm/1).
Authors: AKSHAT karwal, Avantika Som, Aryan Singh Patel and Divesh Sisodia. DOI
`10.17632/chv7dmvtfm.1`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
PLATERA filtered, deduplicated and grouped the excluded classes for validation of the original
six-class checkpoint. They remain unknown labels and do not change the known training classes.

The importer checked **2,052 publisher entries**, retained **2,033 unique verified images** before
cross-split screening, and quarantined **262** images in components connected to known examples.
The resulting pool has **1,771 images** (1,014 onion, 757 chilli), in **1,333 provisional similarity
groups**. The known checks used archived EXIF-aware perceptual and normalized pixel hashes, including
the earlier protected memberships' audit metadata, without opening or scoring protected images.
Unknown-original grouping additionally uses the existing EVAL-002 perceptual hash. Groups do not
establish independent specimens or sessions. Same-source onion and chilli rejection provides a
limited validation challenge, with a distinct external/team OOD set still required for assessment.

[Audit summary](../../ai-service/review/evidence/cnn-unknown-validation-review-v1.json).
The review membership and local JPEGs are at `C:\Platera-review\mendeley-v1-unknown-review`.
No image bytes are tracked. Reproduce into a fresh directory using `prepare_unknown_validation.py`
with the original local source and the pinned known audit.

## Approval and validation-only calibration

- Moayed confirmed in this session that Elnamla and Garrah approved the exact 1,771-image
  onion/chilli membership and class exclusion. His confirmation answered the validation-only
  approval question with the 5% empirical cap and protected test/OOD sets sealed. Record this
  as lead-confirmed stakeholder acceptance, separate from independent GitHub code review.
- Approved criterion: maximize correctly accepted known validation examples subject to at most
  **5% of unknown validation groups having any accepted image**, then fewer incorrect known accepts,
  then the higher threshold. A group maximum prevents counting adjacent frames as independent
  failures. This is an empirical acceptance target within this pool, and a future OOD study supplies
  distinct evidence. If no finite threshold meets the cap, the result remains abstain-all.
- The runner uses the frozen checkpoint and known-only temperature. It outputs a candidate
  threshold with counts, and writes no checkpoint or deployment manifest. It accepts an approval
  JSON with `purpose: KNOWN_UNKNOWN_VALIDATION_ONLY`, `reviewRecord` (actual owner review reference),
  `unknownManifestSha256`, `checkpointSha256`, `knownValidationSha256` and
  `maxGroupFalseAcceptance`. Use the hashes in the audit summary and training report.

```powershell
uv --directory ai-service/training run --locked python calibrate_mendeley_rejection.py --known-manifest C:\Platera-review\mendeley-v1-split-proposal --known-images C:\Platera-review\mendeley-v1 --unknown C:\Platera-review\mendeley-v1-unknown-review --model C:\Platera-review\cnn-mendeley-known-v1 --approval C:\Platera-review\actual-unknown-approval.json --out C:\Platera-review\cnn-mendeley-known-v1\rejection-validation.json
```

The [approval](../../ai-service/models/cnn-mendeley-known-v1/rejection-approval.json) and
[calibration report](../../ai-service/models/cnn-mendeley-known-v1/rejection-validation.json)
bind the reviewed membership, the original checkpoint hash and the known validation hash.
The chosen threshold was **0.9998183846473695**. Independent execution through single-image
CPU inference reproduced **66/1,333 unknown groups accepted (4.95%)**, including 69/1,771
unknown images. On the 1,190 known validation images it accepted **360 correct, zero incorrect**
and abstained on **830**. This is roughly 30.25% known acceptance under the empirical cap,
with substantial abstention. The low coverage is a validation finding, not a reason to tune on
the protected test. See the [CPU replay](../../ai-service/models/cnn-mendeley-known-v1/rejection-cpu-replay.json).

The [candidate manifest](../../ai-service/models/cnn-mendeley-known-v1/validation-manifest.json)
is available through explicit `CameraClassifier.load(directory, validation_candidate=True)` for
CPU validation. It checks the original weights and both evidence hashes. Default inference still
abstains, and accepted outcomes require confirmation. Final known test and external OOD scoring
remain pending under an independently frozen evaluation protocol. No weights were retrained.
