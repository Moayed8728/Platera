# PLATERA development history

A study guide to how PLATERA was built: what was done, why, what worked and what did not. Written for Omar Qaid, and open to the whole team.

**Covers:** `main` up to [`fe03ecd`](https://github.com/Moayed8728/Platera/commit/fe03ecd) (PR [#134](https://github.com/Moayed8728/Platera/pull/134)), 28 December 2026.

## Start here

1. Read the phase records in order.
2. Look up unknown words in [Concepts](CONCEPTS.md).
3. For the AI story, read [Models and data](MODELS-AND-DATA.md).

## Phases

| Phase | Dates | State | In one sentence |
|---|---|---|---|
| [1 Foundation](phase-1-foundation.md) | 15–16 Dec 2026 | Complete | Three applications, a database and checks that work together |
| [2 Marketplace foundation](phase-2-marketplace-foundation.md) | 16–20 Dec | Complete, owner sign-off | Accounts, catalog, browsing and the V3 plan |
| [3 Commerce and AI components](phase-3-commerce-and-ai-components.md) | 21–26 Dec | Merged, acceptance qualified | Real checkout, and each AI part built alone |
| [4 Live AI](phase-4-live-ai-integration.md) | 26–27 Dec | Merged; reported accepted, not signed off in Git | Assistant, pantry, plans, repair and learning for customers |
| [5 Scientific evaluation](phase-5-scientific-evaluation.md) | 27–28 Dec | Tests finished, human records missing | All three neural models failed and stay off |
| [6 Quality](phase-6-quality-and-refinement.md) | from 28 Dec | **In progress** | Security, reliability, better screens, new test rules |
| [7 Release](phase-7-release.md) | from 3 Jan 2027 | **In progress** | Report, demo and release (#44, [roadmap](../ROADMAP.md)). Customer part recorded first |

Later phases are added as new rows; there is no fixed number.

## Reference pages

- [Concepts](CONCEPTS.md): ideas explained simply, with links to the code
- [Models and data](MODELS-AND-DATA.md): every dataset and model version
- [Commits and pull requests](COMMITS-AND-PULL-REQUESTS.md): all of them, by phase
- [Phase template](PHASE-TEMPLATE.md): for the next record

## How the project grew

| End of | Java tests | Python tests | Flutter tests | Database version |
|---|---|---|---|---|
| Phase 1 | 8 | 10 | 2 | V1 |
| Phase 2 | 96 | 27 | 38 | V6 |
| Phase 3 | 219 | 310 with scripts | 107 | V11 |
| Phase 4 | 342 | 318 | 170 | V15 |
| Phase 5 | 344 | 318 | Not in the closure record | V15 |
| Phase 6 so far | 356 | 318 | 198 | V15 |

Counts are the last ones recorded in the reports. They were not run again for this history.

## Commits by person

| Person | Phase 1 | Phase 2 | Phase 3 | Phase 4 | Phase 5 | Phase 6 | Total |
|---|---|---|---|---|---|---|---|
| Moayed Mohamed | 2 | 17 | 56 | 14 | 7 | 0 | 96 |
| Omar Elnamla | 0 | 5 | 28 | 15 | 15 | 4 | 67 |
| Garrah Thabit | 0 | 0 | 19 | 3 | 3 | 0 | 25 |
| Omar Qaid | 0 | 2 | 3 | 9 | 6 | 5 | 25 |
| **All** | 2 | 24 | 106 | 41 | 31 | 9 | 213 |

Merge commits are not counted. **Commits do not measure effort or quality:** some people make many small ones, others few large ones. Commit names map to people as follows: `Mr.Moayed` is Moayed Mohamed, `Boss.Omar` is Omar Qaid (`Oshrjabi`), `Garrah` and `Garrah Algalal` are Garrah Thabit (`GARRAH-10`).

## Lessons that return in several phases

1. **Simple methods are hard to beat with little data.** RapidFuzz and logistic regression did at least as well as both networks.
2. **High confidence is not knowledge.** The photo model was sure that noise was a potato.
3. **Unknown must not mean safe.** Two early allergy errors came from treating an unmatched word as "no problem".
4. **Tests can pass for the wrong reason.** One ranking test passed because of alphabetical order.
5. **Fix the rules before looking at the result.** That is why the Phase 5 failures can be trusted as failures.
6. **"Merged" and "closed" are not "accepted".**

## Gaps and contradictions

This history does not fill gaps with guesses.

| Topic | What the records show |
|---|---|
| Reviews | Only 7 of 99 pull requests have a GitHub review (#17, [#110](https://github.com/Moayed8728/Platera/pull/110), [#112](https://github.com/Moayed8728/Platera/pull/112), [#113](https://github.com/Moayed8728/Platera/pull/113), [#116](https://github.com/Moayed8728/Platera/pull/116), [#117](https://github.com/Moayed8728/Platera/pull/117), [#123](https://github.com/Moayed8728/Platera/pull/123)), each made after the merge |
| Phase 4 state | The closure page says "blocked"; the lead's later instructions call it accepted; no tag exists |
| Phase 5 state | Issue [#42](https://github.com/Moayed8728/Platera/issues/42) is closed; the closure record says human records are missing |
| Issue dates | [#35](https://github.com/Moayed8728/Platera/issues/35), [#38](https://github.com/Moayed8728/Platera/issues/38), [#39](https://github.com/Moayed8728/Platera/issues/39) and [#40](https://github.com/Moayed8728/Platera/issues/40) were closed before most of their work was merged |
| Authorship of [`d317f0c`](https://github.com/Moayed8728/Platera/commit/d317f0c) | Omar Qaid's area and handover, but Garrah is the Git author |
| Early history | `main` was rewritten on 18 December to remove an AI credit, so old commit IDs differ |
| Lecturer approval | Reported by the project lead; the original message is not in the repository |
| Tablet crash | Reported; no log or cause |
| Private material | Test labels, photos and some models are outside Git on purpose. They were not opened for this history |

## Keeping this history up to date

For every phase, now and later:

1. **When it starts:** copy the [template](PHASE-TEMPLATE.md) to `phase-N-short-name.md` and add a row above.
2. **With each merged pull request:** update the record's features, problems, failures and evidence.
3. **When it ends:** fill in the results, limits and state, and update the growth table and the commit lists.
4. **Always:** link the source, keep failed attempts, and write "Not recorded" when nothing is known. Never copy private labels, photos or personal data.

If this history disagrees with the code, the [contracts](../API_CONTRACTS.md) or a [decision record](../decisions), those are right.

This rule applies where people read this page. Making it a rule for every contributor would need a change to AGENTS.md, which is the project lead's decision.

## How this was made

Built on 28 December 2026 from Git, GitHub and the reports in this repository. An AI assistant (Claude Code) read the sources and wrote the text for Omar Qaid, who is responsible for checking it and for the course's AI-use disclosure. No experiment was repeated and no application file was changed.
