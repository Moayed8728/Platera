# Roadmap

Foundation phases below describe implementation work. Assessed stages and dates follow [the course brief](references/README.md).

| Phase | Tasks and exit evidence |
|---|---|
| 0 — Collaboration foundation | CORE-001 first pass, requirements trace, ownership, AI handover and issue templates |
| 1 — Technical foundation | CORE-001 stack starts, health integration, schema/seed, OpenAPI, CI and Flutter shell |
| 2 — Identity and catalog | CORE-002, ADM-001, MER-001, COG-004, MKT-001 and INT-002. Agree auth roles and catalog fields before live integration. |
| 3 — Module features | ADM-002, MER-002, COG-001, COG-002 and MKT-002. Ports and DTOs reviewed through contract-change issues |
| 4 — Cross-module integration | COG-003, INT-001. Connect recommendation to cart, checkout to reservations and fulfillment to customer order view |
| 5 — Cognitive evaluation | EVAL-001. Freeze test set, compare baseline and candidate, document failures and reruns |
| 6 — Testing and usability | QA-001. Permission and order tests, Android usability, performance and regression checks |
| 7 — Release and assessment | QA-002. Tagged release, final report, evidence package, presentation and live rehearsal |

Moayed owns both MER and COG through the remaining phases. Prioritize Merchant backend dependencies and keep optional dashboards and analytics behind the working cognitive prototype. See [Phase 2 coordination](PHASE_2.md).

The demo critical path is CORE-001 → MER-001 and ADM-001 → COG-002 and MKT-002 → COG-003 and INT-001 → EVAL-001/QA-001 → QA-002. Complete the design review before the 21 December 2026 submission. The brief dates the prototype, final report and live presentation on 21 January 2027. The design proof of concept can show foundation connectivity and must describe the gap to working cognitive reasoning.
