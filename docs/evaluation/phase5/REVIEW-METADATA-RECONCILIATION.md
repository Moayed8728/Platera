# Matching v0.3 review metadata reconciliation

28 December 2026. Refs #24/#40/#42. Focused metadata/provenance investigation only; no experiment, label review, model inference or release regeneration. AI assistance prepared this note. No personal confirmation is supplied by it.

## What was verified

The staged private release, original frozen release and transferred package preserve the same review.json bytes. Its SHA-256 is `ab264a8fad7598ec0a447c5ba30d098706a67dc43ea83670ddba20e1e44fd4ca`. Elnamla's newer input-verification branch records the same 5,962-file transfer hash and successful input/hash checks at `7e2c7a4`, retained in `198dc73`'s branch history. [Input-verification record](https://github.com/Moayed8728/Platera/blob/198dc73/docs/evaluation/phase5/input-verification-2026-12-28.json). That record explicitly says approvalsRecorded=false; byte/input verification does not itself resolve declaration authorship.

The embedded `attestation` equals the prepared source attestation.json with its instructions removed. Each role has a name/date, both annotators have all three Boolean responses, and Qaid's acceptedRoleOn is filled. These are complete **machine fields**, not independently verified signatures. No declaration field is blank in the frozen file.

| Retained record | Actual finding | What it establishes |
|---|---|---|
| annotatorA | Garrah; completion 2026-12-26; three exposure/AI-use fields false; comment says authorship/declarations pending confirmation | A declaration-shaped entry exists; comment/provenance still qualifies its final personal status |
| annotatorB | Omar Qaid; completion 2026-12-26; three exposure/AI-use fields false; role acceptance 2026-12-25; comment still says declarations pending confirmation | Role acceptance was reported separately; final personal declaration provenance is not resolved by that role record alone |
| adjudicator | Moayed Mohamed; completion 2026-12-26; comment records 40 AI-assisted proposed decisions reviewed, then says final approval pending | AI assistance was disclosed; retained text conflicts with the handover's reported final approval |
| original submitted attestation | A and adjudicator entries are unchanged; B's role date was blank and later transcribed from the repository role-acceptance record, with an explanatory comment | Explains the difference between submitted and release-ready attestation without changing labels |
| imported A/B sheets | humanAcceptanceAndBlindness is REQUIRES_EVALUATION_OWNER_VERIFICATION | The imports do not independently certify final personal declarations |
| Garrah A provenance | Original export annotator omar-elnamla; identified annotator garrah-thabit; basis is lead report that Garrah used Elnamla's laptop; labelsChanged=0; personalAttestationPending=true | Identity correction is documented and did not alter labels, but the retained provenance still asks for Garrah's personal verification |

No annotation values, adjudication decisions or held-out labels were inspected or reproduced in this public note. Only role/attestation/provenance metadata and checksums were examined.

## Why “pending” survived release

`annotation_review.check_attestation` checks a nonempty name and valid date for each role, three Boolean answers for each annotator, AI-label-selection=false, Qaid's role date and three distinct people. It neither interprets free-text comments nor verifies who completed the fields. `release` copies the attestation comments verbatim into review.json.

Consequently, the filled fields passed the structural release check while the old pending comments survived. The source comments were already present in attestation-as-submitted.json; they were not newly introduced by the USB transfer. The separate personalAttestationPending flag makes this more than a cosmetic contradiction that an agent may safely erase.

The later [handover](../../handovers/COG-005-ADJUDICATED-PREVIEW.md), added at `dec7c662f039dfa6283cd93f212751038ddf010d`, reports completed declarations and a successful release. That is a lead-reported completion record, not a substitute for the authors' own records when the retained import metadata still requests verification. The older adjudication handover at `86eaccc` reports Moayed's approval of all 40 AI-assisted recommendations. Qaid's role acceptance was reported in `90b94f8ee0d9058f69f72758046e745096c1c35d` through Garrah's session; it need not be requested again.

The same new independent handover describes the pending comments as apparently out of date and asks for a one-line confirmation. That is a proposed reconciliation, not a supplied personal record; the retained provenance flags still require verification. Its completed image/copy checks are reused and not reopened.

At inspection, #42 had no personal approval comments, and the existing model protocol's named acceptance/authorization fields remained empty. This is separate from the historical matching annotations. A requested authorization draft is not a posted approval.

## Reconciliation without modifying frozen evidence

The frozen review.json, attestation files, imports, label/pair files, split manifest and model artifacts are preserved. Do not delete pending comments, flip provenance flags or backdate a declaration merely to make the narrative look consistent. No source-level release-check rule was weakened.

Elnamla should locate and link the already completed **personal** records first. This is a provenance check, not a request to repeat the annotation or seek the same approval again. If a required personal record cannot be found, obtain only the missing short confirmation now, dated when actually made:

- **Garrah:** confirm that Sheet A was his work under the retained Elnamla browser identity; confirm/correct the three historical exposure/AI-use answers. Preserve any qualification. The lead's attribution report alone is not Garrah's personal statement.
- **Qaid:** confirm/link his own Sheet B exposure/AI-use declaration. His already reported role acceptance is not outstanding. Do not ask him to relabel 212 items.
- **Moayed:** link or personally confirm that the 40 AI-assisted adjudication decisions were finally approved. Today's protected-run authorization alone should not be silently treated as that historical decision.

If genuine records already establish all three, the remaining task is simply a custodian-authored reconciliation identifying them. Record an append-only private addendum beside, **not inside**, the frozen release. Bind it to the existing review.json hash, actual personal record links/dates, attribution correction, retained qualifications and Elnamla's actual custody verification. Pending legacy text can then be described as superseded by linked evidence; until then its final personal status is unverified, not conclusively absent or completed.

An unsigned addendum template is prepared separately in private review storage. All confirmation fields are null; it asserts no human approval. The original package remains valid as a byte-identical transfer. Any signed addendum is additional evidence for Elnamla to verify before the matching run; it does not automatically open the machine gate or constitute model acceptance.

If a correction must instead be made **inside** the frozen release, preserve the original and use the approved new-version release/audit workflow. Check label/split/model-input parity, recompute affected hashes and obtain fresh acceptance wherever the frozen study changes. Do not silently patch review.json in the existing v0.3 package. A metadata discrepancy alone does not justify retraining or repeating an experiment.

The [ready-to-post authorization](ISSUE42-AUTHORIZATION.md) binds the unchanged matching/image checksums and authorizes one-time scoring only after each owner's genuine approval and the relevant provenance checks. It supplies no confirmation for Garrah, Qaid or Elnamla. Protected evaluations were not executed during this investigation.
