# AI task execution and handover

The repository holds task context, decisions, contracts and tests. Codex reads `AGENTS.md`, Claude imports it through `CLAUDE.md`, and other agents read the same file explicitly. Record significant decisions in ADRs and task progress in issues and PRs. For unpublished work or when the issue lacks context, add a task-specific handover under `docs/handovers/`.

For Phase 2, recover the active owner and dependency order from [Phase 2 coordination](PHASE_2.md). Garrah is the active Merchant owner; preserve all historical contributions. Keep MER and COG handovers independent. Customer cognitive Flutter screens belong to Omar Qaid; the engine belongs to Moayed.

## Start task prompt

> I am [NAME], responsible for [MODULE] in PLATERA. Execute task [TASK ID and GitHub issue number if available]. Read AGENTS.md, the matching task and module docs, requirements, architecture, contracts and existing tests. Verify my ownership, task dependencies and clean working scope. Follow DEVELOPMENT_WORKFLOW.md. I authorize ordinary terminal, testing, Git and GitHub CLI operations for this task, including safe branch sync, commits, feature-branch push and PR creation when the remote and access are verified. Coordinate shared contract and schema changes. Report actual verification, blockers and outstanding decisions. Wait for authorization and required human reviews and CI before merging.

## Resume task prompt

> I am [NAME], resuming [TASK ID and issue] in PLATERA. Read AGENTS.md, the issue, module docs, existing PR and handover. Check the branch, uncommitted changes, latest relevant commits and test results. Preserve and continue the existing work. Verify what remains against acceptance criteria. Follow DEVELOPMENT_WORKFLOW.md with routine task-scoped terminal, Git and GitHub permissions. Report verification and remaining blockers. Merge only when authorized and the required checks and human reviews are satisfied.

## Handover record

Record task ID and issue/PR links, developer and module, branch and last relevant commit, completed and pending criteria, changed files, commands and actual outcomes, blockers and pending decisions, and the next concrete action. A current issue and PR with all fields already serve as the handover. Keep AI-use disclosure evidence separately for assessed documents.


## Four-agent resumption checklist

The repository and GitHub are shared memory for Codex, Claude Code and Cursor. Before resuming, read current requirements, ownership matrix, design/navigation specification, contract status and migration ledger; fetch main and inspect the actual branch/diff. Do not follow historical acting-owner assignments or assume a closed issue proves all later requirements work. Check proposal/AI-policy approval separately from engineering tests.

Every cross-module handover records: human owner and verified GitHub login (or explicit unverified status), task/phase, allowed files, shared-file reservation/delegation, prerequisite issue/PR/head, approved versus proposed contracts, migration allocation, completed/partial/planned/blocked behavior, exact commands/outcomes/skips, conflict decisions/regressions, evidence links, compatibility/rollback, reviewers and next action. Update the issue/PR as work progresses and link the repository handover. Never place credentials, raw private images, personal student details or private chat transcripts in these records.

AI-use record for this reconciliation belongs in `docs/handovers/PHASE2-V3.md`; the responsible human reviews it and carries permitted assistance into assessed disclosures. AI tools are not Git authors/co-authors or PR authors.
