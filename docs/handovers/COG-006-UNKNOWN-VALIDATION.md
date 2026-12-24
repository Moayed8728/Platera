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

## Approval and executable calibration

- Elnamla reviews the indicated membership hash, source classes, quarantine, attribution, grouping
  limitation and no test access. Garrah confirms onion/chilli are outside the six target categories.
  Moayed records approval of this exact validation pool and the empirical threshold criterion. The
  earlier six-known-class approval did not include this pool.
- Proposed criterion: maximize correctly accepted known validation examples subject to at most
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

No approval record has been made on behalf of a human. Calibration and final known test/OOD scoring
remain pending. The published checkpoint retains its abstaining inference guard. No retraining.
