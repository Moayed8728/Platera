# Requirements and academic traceability

The [course brief](references/README.md) governs academic claims. [prompt.md](../prompt.md) gives the team's technical direction. The approved proposal, charter, lecturer comments and course-specific AI-use policy were unavailable. Compare them before freezing the assessed design.

| ID | Confirmed course requirement | Evidence and planned tasks |
|---|---|---|
| AC-01 | Working end-to-end prototype with a usable interface and meaningful cognitive output (§4, §7 prototype 4.0) | COG-001 to COG-003, INT-001, QA-001 |
| AC-02 | At least one course cognitive topic with justified method, documented data/knowledge and provenance (§2–4, §7 design 2.5) | COG-001, COG-002, EVAL-001 |
| AC-03 | Architecture, interfaces, data flow and reproducible deployment (§4–5, §7 design 3.0 and prototype engineering 2.0) | CORE-001, ADM-001, MER-001, setup and CI |
| AC-04 | Baseline or target, explicit metrics, test data, actual results and failure analysis (§4–5, §7 evaluation 2.0) | EVAL-001, QA-001 |
| AC-05 | Safety, security, explainability, privacy, fairness, human oversight and limitations (§8, §7 design 2.0 and prototype responsible AI 2.0) | ADM-001, COG-003, INT-001, EVAL-001, QA-001 |
| AC-06 | Team charter, role and contribution evidence, accessible PDF design, tagged prototype and live demo with four speakers (§3, §5–9) | CORE-001, QA-001 and team contribution log |

**Team scope.** Flutter Android-first with iOS scaffolding, Java and Python services, simulated Johor Bahru stores, three user roles, product discovery, natural-language and reverse recipe discovery, fuzzy matching, substitutions, package and budget reasoning, explanation, cart and single-store pickup, merchant inventory and fulfillment, admin oversight and evaluation.

**Proposed enhancements.** Merchant statistics, sustainability reporting and a demo backup recording. The roadmap prioritises the cognitive and pickup workflow. Numerical evaluation targets are proposals recorded in [EVALUATION_PLAN.md](EVALUATION_PLAN.md).

**Assumptions.** MYR only, synthetic development data, deterministic reasoning before ML, one storefront per basket and no live commerce dependencies. The course brief explicitly allows a mobile UI. The team prompt mentions a possible earlier web proposal. A conflict with an approved proposal remains unverified. If the approved proposal requires web, ask Dr. Sim whether the Flutter change needs approval and record it before representing the design as approved.

**Pending.** Obtain the approved proposal and charter, confirm permitted AI use and disclosure, get owner review of candidate business contracts, decide merchant onboarding and moderation rules, verify approved evaluation targets and establish the deployment and release plan.

**Excluded from initial MVP.** Live payments, delivery, real merchant onboarding, supermarket integrations, mandatory paid AI/cloud services, blockchain and Kubernetes.
