# CORE-006 — branch-push handoff policy

Date: 21 December 2026. Responsible human: Moayed Mohamed. Task: [CORE-006 #48](https://github.com/Moayed8728/Platera/issues/48). Branch: `docs/core-CORE-006`, from current main `b271aa97df801174715d36c9488c26178d8863b8`. Scope: collaboration guidance only; no feature implementation or Phase 2 reopening.

## Owner instruction and resulting workflow

The project owner directed that all implementing collaborators and coding agents perform their scoped branch work, test it, commit/push and report the related issues. The project lead or explicitly designated human handles PRs, review coordination, merging and issue/milestone closure. Agents stop at branch handoff. This replaces earlier standing PR/merge responsibilities; it does not change module/shared-file ownership, contract approval, human review or CI acceptance requirements.

AGENTS.md is the common authority; Claude and Cursor wrappers explicitly repeat the delivery boundary. CONTRIBUTING, README, workflow, start/resume prompts, ownership, task index/register, setup guidance and issue/PR templates distinguish implementer and human lead roles. Existing open GitHub tasks receive the same dated policy; closed issues and historical handovers retain their original evidence. No collaborator account, branch protection, workflow trigger or permission is changed.

Required handoff: branch/name/link, pushed commit, task/issue IDs, implemented scope, actual commands/outcomes, pending/unrun checks, remaining criteria/dependencies and full/partial coverage per issue. A partial delivery must not recommend closing its entire issue. Agent commits use `Refs #N` rather than automatic-closing keywords. A push/local check is not PR CI or a merge. Any existing PR may be inspected read-only for task context; follow-up fixes are pushed to the task branch and handed back to the lead.

## Verification and delivery

Documentation-only checks: **PASS** for complete/staged diff and `git diff --check`, local Markdown links/fences, policy presence in root/Claude/Cursor and the 14-file documentation-only scope. The same dated delivery policy is verified on all **25 open GitHub issues**; closed historical records are unchanged. No runtime source, dependency, SQL, CI or CODEOWNERS change. No new unit tests or application builds are needed for prose changes. Remote CI is not claimed for a branch-only push: the existing workflow runs on main/PR/workflow-dispatch, and the human lead controls any PR stage.

The issue's complete implementation scope is covered by this policy change and open-task updates; the lead verifies it after integration and decides when to close #48. No PR is created/updated, no review requested, no merge performed, no issue/milestone closed. The branch push and final handoff are the agent's delivery. Other worktrees/history and running application services remain intact.

AI assistance: Codex drafted the guidance, synchronized open-task instructions and verified the diff under Moayed's instruction. Responsible-human authorship and assessed disclosure rules remain unchanged.
