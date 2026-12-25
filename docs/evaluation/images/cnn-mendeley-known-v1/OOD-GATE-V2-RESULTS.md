# CNN rejection revision 2 handoff

Refs #25 and #42. Revision 2 adds a fixed 0.995 class-probability floor to the frozen v1 structural gate. The rule and development criteria were committed at `c6baf43` before execution.

| Check | Revision 2 |
| --- | --- |
| Known validation coverage | 783/1,190 (65.8%) |
| Known accepted-set accuracy | 781/783 (99.74%); 2 wrong accepts |
| Exposed procedural development | 3/600 groups, all graphics; 4/1,200 images |
| Exposed generated regression | 6/600; 2 gradients, 4 rectangles, 0/100 pixel noise |
| CPU runtime | 31.12 seconds for the development replay |
| CPU byte inference | Known example returned prediction requiring confirmation. Synthetic unknown and both default-guard inputs returned unknown. |

The development screen passed. These sources were already exposed during v1, so the result is candidate evidence only. The original checkpoint and default inference guard are unchanged. Camera activation stays withheld. No protected test, independent OOD photos, onion/chilli pool or reserved synthetic groups were scored.

The existing final scorer now supports the verified [review manifest](ood-gate-v2-review-manifest.json). Elnamla can validate the candidate as a prerequisite to final scoring. If Moayed and Elnamla choose it, bind the manifest name and SHA-256, untouched photo membership and split hashes to the final protocol before recording each review and run authorization. The required final protocol fields and human signatures are still pending. Reserve mixed scenes with visible target content for a separately reported ambiguity category. No reported general approval filled in protected scoring records.

Reproduce on approved local development data:

```powershell
uv run --project ai-service/training --locked python scripts/cnn_ood_gate_revision2.py --partition <approved-split-directory> --images <approved-image-directory> --out <new-report.json>
```

See the [frozen protocol](OOD-GATE-V2-PROTOCOL.md) and [full result](ood-gate-v2-report.json). AI assistance contributed to implementation and reporting.

Verification on main `a4df5db`: locked Cognitive/runtime and script tests passed 294 with six optional training-dependency skips. The affected suites run with the training environment passed 21 tests, including the candidate adapter and tamper detection. Existing model evidence checks passed 24/24. Flutter format and analysis passed, and all 106 Flutter tests passed. All four GitHub Foundation jobs passed on the base main commit. Independent review and final-head branch CI remain pending.

## Project lead approval record

Moayed Mohamed confirmed in the Phase 3 closeout conversation that he and the three affected teammates, Omar Elnamla, Omar Qaid and Garrah Thabit, approve the development handoff at `ba621778df35776758a48ab8695d058a3aaa065d`. The review manifest at that revision has SHA-256 `638db6383a0a55b4f809c3fe7f6887af002f5147dcb57ffb9f1965ef558b2f6f`. This records the project lead's report of team approval for the handoff. The final evaluation gate still requires the completed annotation and photo inputs, the finalized manifest-bound protocol, and the named evaluation records. GitHub review, CI and merge acceptance follow the repository workflow.

## Onion and chilli photo replay

The unchanged revision 2 gate accepted **214 of 1,333 groups (16.05%)**, above the 5% cap. It accepted 269 of 1,771 images, including 198 onion and 71 chilli. The CPU run verified the approved membership and each image checksum. These are previously exposed calibration photos. Neither protected test set was opened or scored. Revision 2 should stay withheld from activation and from final candidate selection. Any future change needs a separately frozen development revision.

```powershell
uv run --project ai-service/training --locked python ai-service/training/replay_ood_gate_photos.py --unknown <approved-pool> --out <fresh-report.json>
```

[Replay results](ood-gate-v2-onion-chilli-replay.json). Refs #25, #42.
The review adapter and final protocol regression suites passed all nine checks in the locked training environment. Diff verification passed.
