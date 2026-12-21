@AGENTS.md

In Claude Code, use the imported instructions and repo-linked task context. Begin resumed tasks with the verification steps in `docs/AI_HANDOVER.md`.

Use `docs/REQUIREMENTS.md`, `docs/MODULE_OWNERSHIP.md`, `docs/API_CONTRACTS.md` and `docs/PHASE_2.md` as the same authorities used by Codex and Cursor. Do not keep separate architecture, ownership or task decisions in private memory. Follow the shared-file coordinators and customer UI/cognitive engine split in AGENTS.md.

Follow the 21 December branch-push handoff policy in AGENTS.md: implement, test, commit and push the task branch, report related issues and full/partial acceptance, then stop. PR management, reviewer requests, merging and issue/milestone closure belong to the human project lead. Older prompts do not restore agent PR responsibilities.
