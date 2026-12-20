# Roadmap

V3 team schedule from the project lead's 20 December brief. These are internal phase windows, not revised official academic deadlines. The course brief gives design submission **21 December 2026** and prototype/report/presentation **21 January 2027**. Moayed confirmed lecturer approval of Flutter/Spring Boot/V3 and permitted AI assistance on 20 December; keep disclosures and follow official submission instructions. Earlier foundation phases 0–1 and merged Phase 2 history are preserved in the reports.

| Phase / internal dates | Work and ownership | Exit evidence |
|---|---|---|
| 2 · 20–21 Dec 2026 | Audit merged code/recovery, restore Garrah, reconcile V3 requirements/contracts/schema/evaluation, reference audit and shared Flutter specification; Moayed coordination with all owners | Reconciliation reviewed; current tests/CI; ownership and backlog; explicit unresolved gates in [Phase 2](PHASE_2.md). Do not declare complete while gates remain |
| 3 · 22–31 Dec | Moayed NLU/ANN/DNN/CNN, knowledge/rules/search/fuzzy; Garrah merchant writers/capacity; Qaid marketplace/checkout and shared-system-led redesign; Elnamla remaining admin/security and independent data/baselines | Small reviewed component PRs, saved reproducible models and unit/contract/provider evidence. Shared UI-002 merges before parallel screens |
| 4 · 1–7 Jan 2027 | Moayed cognitive orchestration, pantry/multi-day, repair, counterfactual and adaptation; Qaid customer cognitive flows; Garrah inventory/fulfillment integration; Elnamla consent/privacy | Java-only authoritative persistence, plan-to-basket-to-order E2E, stale/conflict/failure and concurrency tests |
| 5 · 8–12 Jan | EVAL-001 comparative experiments and ablations with independent labels/support | Fixed split/versioned artifacts, actual metrics/confusions/loss/latency/oracle comparisons and failure analysis |
| 6 · 13–16 Jan | QA-001 functional/security/performance/usability and model/UI refinements by owner | Regression/acceptance evidence, Android usability and responsible-AI limitations |
| 7 · 17–21 Jan | QA-002 release/report/methodology/results/slides/demo/Q&A and individual contributions | Reviewed immutable release, reproducible evidence, four speakers, permitted AI-use disclosures |

No V3 cognitive requirement is silently optional: bounded first implementations use 6–10 single-ingredient image classes, small trainable networks, two/three-day plans, bounded search and a lightweight learning policy. Freeze contracts and independent splits early. Training data/licences, model quality, UI references and limited calendar time are major risks. Escalate missed windows with a revised plan for human/lecturer decision rather than removing a requirement or inventing results.

Dependency/merge graph and readiness are authoritative in [PHASE_2.md](PHASE_2.md); exact tasks in [V3 backlog](tasks/V3.md). Four owners work simultaneously inside their boundaries. Backend/model unit work can proceed with approved doubles while schema/UI gates are pending; live consumers and screen redesign wait for their specific prerequisites.
