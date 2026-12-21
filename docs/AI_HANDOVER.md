# AI task execution and handover

The repository holds task context, decisions, contracts and tests. Codex reads `AGENTS.md`, Claude imports it through `CLAUDE.md`, and other agents read the same file explicitly. Implementers record significant decisions in ADRs/task notes; the human lead records PR/review/merge progress. For unpublished work or when the issue lacks context, add a task-specific handover under `docs/handovers/`.

Current delivery policy, 21 December 2026: all implementing collaborators/agents finish by testing, committing and pushing a scoped branch, then reporting its issue coverage to the project lead. The lead or explicitly designated human owns PRs, reviews, merging and issue/milestone closure. Agents may read existing PR/CI context and implement requested branch fixes; they do not manage PRs or close work. Older start/resume prompts and prior standing merge/PR permissions are superseded.

For Phase 2, recover the active owner and dependency order from [Phase 2 coordination](PHASE_2.md). Garrah is the active Merchant owner; preserve all historical contributions. Keep MER and COG handovers independent. Customer cognitive Flutter screens belong to Omar Qaid; the engine belongs to Moayed.

## Start task prompt

> I am [NAME], responsible for [MODULE] in PLATERA. Execute task [TASK ID and GitHub issue number if available]. Read AGENTS.md, the task/module docs, requirements, architecture, contracts and existing tests. Verify ownership, dependencies and existing changes. Follow DEVELOPMENT_WORKFLOW.md. Implement within scope, coordinate shared files/contracts/schema, run affected checks, inspect the diff, commit and push the task branch. Report the branch/link, pushed commit, related issues, actual checks, remaining criteria and full/partial issue coverage. Stop at handoff; the human lead handles PRs, reviews, merging and closure. Use Refs #N, not automatic-closing commit keywords.

## Resume task prompt

> I am [NAME], resuming [TASK ID and issue] in PLATERA. Read AGENTS.md, the issue/module docs and handover; inspect existing PR/CI read-only if relevant. Check the branch, uncommitted changes, main synchronization, commits and actual results. Preserve and finish the scoped work, run affected checks, commit and push the task branch. Report its name/link, commit, related issues, actual checks, remaining criteria and full/partial coverage. Stop at handoff. The human lead handles PRs, reviews, merging and issue closure.

## Handover record

Record task ID and issue/PR links, developer and module, branch and last relevant commit, completed and pending criteria, changed files, commands and actual outcomes, blockers and pending decisions, and the next concrete action. A current issue and PR with all fields already serve as the handover. Keep AI-use disclosure evidence separately for assessed documents.

Use the [required branch handoff](DEVELOPMENT_WORKFLOW.md#required-branch-handoff) even when no PR exists. Name each issue the branch fully covers and recommend closure only after human acceptance/merge; mark partial coverage and list the remainder. The agent does not close issues or milestones. Existing PR links are context, not an instruction to create or update them.


## Four-agent resumption checklist

The repository and GitHub are shared memory for Codex, Claude Code and Cursor. Before resuming, read current requirements, ownership matrix, design/navigation specification, contract status and migration ledger; fetch main and inspect the actual branch/diff. Do not follow historical acting-owner assignments or assume a closed issue proves all later requirements work. Check proposal/AI-policy approval separately from engineering tests.

Every cross-module handover records: human owner and verified GitHub login (or explicit unverified status), task/phase, allowed files, shared-file reservation/delegation, prerequisite issue/branch/head, approved versus proposed contracts, migration allocation, completed/partial/planned/blocked behavior, exact commands/outcomes/skips, conflict decisions/regressions, evidence links, compatibility/rollback, reviewers and next action. Implementers update task notes and the repository handover; the human lead maintains any PR/review/merge records. Never place credentials, raw private images, personal student details or private chat transcripts in these records.

AI-use record for this reconciliation belongs in `docs/handovers/PHASE2-V3.md`; the responsible human reviews it and carries permitted assistance into assessed disclosures. AI tools are not Git authors/co-authors or PR authors.
