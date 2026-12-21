# GitHub setup and initial publication

Current delivery responsibility (21 December 2026): all implementing collaborators/agents deliver tested, committed, pushed task branches with issue coverage to the project lead; the lead or explicitly designated human manages PRs, reviews, merges and issue/milestone closure. Agents stop after branch handoff. The setup/publication/PR commands below are human-lead procedures, not standing agent authorization. The owner's earlier decision to leave branch-protection settings and Garrah's GitHub addition unchanged still applies.

The verified shared repository is `Moayed8728/Platera`. The initial publication instructions below also apply to new repositories. The project owner must choose the destination, visibility and collaborator handles. Review `git status`, `git ls-files` and the academic sharing permissions before publishing. The course brief's local reference copy and `.env` are ignored. Initial publication is a one-time main bootstrap, followed by feature branches and pull requests.

In PowerShell from the repository root, after the local foundation commit exists:

```powershell
gh auth status
gh auth setup-git
$repo = Read-Host 'Approved OWNER/REPOSITORY'
$visibility = Read-Host 'Approved visibility: private, public or internal'
if ($visibility -notin @('private','public','internal')) { throw 'Choose an approved visibility' }
gh repo create $repo "--$visibility" --source . --remote origin --push
git remote -v
gh repo view $repo --json nameWithOwner,visibility,defaultBranchRef
gh run list --repo $repo --workflow foundation.yml
```

If an approved existing repository already has a history, clone it, inspect it and apply the foundation on `feature/core-CORE-001` in that clone. Open a reviewed PR. For an existing **empty** repository, use `gh repo clone $repo` in a separate directory to confirm identity, then add its verified remote URL from `gh repo view $repo --json url --jq .url` and push the initial main once the owner authorizes it. [GitHub CLI import guide](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)

Run the following for each verified teammate and have them accept before requiring code-owner reviews:

```powershell
$member = Read-Host 'Verified GitHub username'
gh api --method PUT "repos/$repo/collaborators/$member" -f permission=push --silent
```

Repository Settings → Collaborators is the equivalent UI. Assign repository write access for contributors and reserve repository administration for the owner. Point the team at the [module ownership](MODULE_OWNERSHIP.md) table. Uncomment and replace the handles in `.github/CODEOWNERS` through the first PR, adding an eligible fallback reviewer where necessary. [Invitations](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository) · [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

In Settings → Rules → Rulesets, create an active branch ruleset targeting the default branch. Require pull requests, one eligible human approval, code-owner review after assigning real owners, stale approval dismissal, resolved conversations, four successful Foundation jobs and up-to-date branches. Block force pushes and branch deletion. Keep the bypass list empty. Run the workflow once and select the check names shown by GitHub for **Backend**, **Cognitive and OpenAPI**, **Mobile**, and **Compose integration**. For plans with restricted enforcement, use available branch protection controls and agree to human-mediated review and merge with the team. [GitHub rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

Create or link a GitHub Project with Status values Backlog, Ready, In Progress, In Review, Blocked and Done. In the project, link the repository and add assigned issues. Owner-level CLI operations may require `gh auth refresh -s project`; verify permissions before changing access.

```powershell
$projectOwner = ($repo -split '/')[0]
gh project create --owner $projectOwner --title 'PLATERA'
gh project list --owner $projectOwner
$lead = gh api user --jq .login
gh issue create --repo $repo --title '[CORE-001] Review foundation and release gates' --body-file '<approved issue body file>' --assignee $lead
gh issue list --repo $repo
```

Import actionable tasks from [the backlog](tasks/README.md). Record the returned issue numbers and link them to their project task IDs. First recommended PR activates verified CODEOWNERS and records reviewed contracts, AI policy and the approval state for the design milestone. Verify credentials and data sharing, CI status, collaborator permissions, reviewers and the issue map before assigning implementation tasks.
