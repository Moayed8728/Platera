# Open Food Facts cross-dataset contamination audit

The six-source development ZIP is reconstructed from its two supplied binary chunks in numerical order. Its SHA-256 is `d90d85de9a1306dfb46d6681c350c3a3723d1cbed032574694ceb5d949e5c7a3`. Both legacy CSV hashes and their counts of 236,840 training and 33,835 validation records are checked. The original files and partition assignments are preserved.

## Inputs and comparison rules

The new input is the existing local publisher gzip with a 211-column TSV header. The legacy receipt records a 163-column historical export. The format difference establishes distinct input receipts. Matching uses each record's identifiers and titles, since changed snapshots can retain the same products. The Open Food Facts publisher documents ODbL terms for its database and separate terms for individual contents. The pipeline keeps the product rows local. [Publisher license documentation](https://openfoodfacts.github.io/openfoodfacts-server/api/tutorials/license-be-on-the-legal-side/)

The scan read **4,988,346** physical rows from the local export. It retained **4,632,822** for identity screening and rejected 355,524 unusable titles. All 270,675 legacy development records were indexed. **1,170,436** source rows triggered at least one direct development signal, including 180,444 exact Open Food Facts source IDs and 38,632 possible near-title matches. Signal totals can overlap. The fuzzy screen skipped 40,839 oversized block lookups.

- Every legacy development record contributes available Open Food Facts source IDs, padded 8-, 12-, 13- or 14-digit numeric Open Facts barcodes, and normalized title keys. Quantity-folded and word-order keys catch non-semantic variations. A blocked, high-similarity title comparison flags further suspects for quarantine. It does not establish that two products are equivalent.
- New records are linked transitively by normalized exact title, quantity-folded word multiset and normalized product identity. Direct overlap flags apply to the entire linked group. Global exact-title and product-identity deduplication follows group selection. All links are built before partition assignment. The private ledger uses reason masks 1 for legacy development, 2 for the legacy holdout, 3 for both, and 4 for an internal duplicate.
- The split targets are 70%, 10% and 20%. Group assignment uses a private seed and the complete eligible roster. The output verifier reconciles exported rows to their assigned groups. Only aggregate counts and the official data and archive checksums are suitable for the repository.
- The original legacy test receipt reports its historical checks within the six-source corpus. It contains no individual fingerprints for comparison with a new snapshot. The provisional pipeline keeps legacy test data unopened. A separate mode can ingest only scoped identity fields to derive hashes in memory when the lead explicitly authorizes that action. The test CSV is validated against the legacy receipt in that mode.

This is an unlabeled candidate corpus. It supports future review and labeling. A partial title audit cannot detect every translation, reformulation, shared manufacturer variant or spelling difference. An exact match flag also may cover a genuine same-named product from another brand. Treat such exclusions conservatively. Neither the public source nor the new checksum establishes blind independent evaluation.

## Provisional partition result

| Partition | Rows | Groups |
| --- | ---: | ---: |
| Train | 1,615,902 | 1,568,247 |
| Validation | 230,843 | 224,032 |
| Private test | 461,686 | 448,070 |

The group totals meet the integer 70/10/20 targets exactly, with a largest retained group of 56. The audit quarantined 1,323,265 rows in groups linked to legacy development and set aside 1,001,126 internal duplicates. These dispositions and the 2,308,431 retained rows reconcile to the 4,632,822 usable records.

Every new test row passed the legacy development audit before assignment. New test and new development partitions are disjoint for the checked group, ID, barcode and normalized title-family keys. The new development and new test partitions still require row-level screening against the legacy holdout. The legacy receipt supports its internal historical checks only. The development and private test archives remain staged locally as provisional outputs. [Aggregate audit and checksum receipts](../../evidence/phase6-off-cross-dataset)

## Reproduction

```powershell
$python = 'ai-service/experiments/phase6/.venv/Scripts/python.exe'
$code = 'ai-service/experiments/phase6/ontology'
& $python "$code/off_release.py" reconstruct --parts $parts --out $legacy
& $python "$code/off_release.py" prepare --snapshot $snapshot --legacy $legacy --work $work
& $python "$code/off_release.py" partition --work $work --out $candidate --private-out $privateHoldout
& $python "$code/off_report.py" --release $candidate
& 'ai-service/.venv/Scripts/python.exe' -m pytest "$code/test_off_release.py" "$code/test_ontology.py" -q
```

Use a fresh private output directory per release. Reuse the verified staging CSV for a later holdout screen without decompressing the publisher snapshot again. For exact CSV partition reproduction, the original custodian can supply the existing 32-byte seed file with `--private-seed`. Keep the seed, raw staging file, private test ZIP and quarantine ledger outside development access. The PDF distinguishes the original receipt, actual cross-audit checks and unresolved risks.

AI assistance was used for the data reconstruction, scripts, tests, auditing and aggregate reporting. No models or separate Phase 6 evaluation datasets were used. Phase 6 tracking remains open under #43.
