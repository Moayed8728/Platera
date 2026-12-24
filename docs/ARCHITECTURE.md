# Architecture

```mermaid
flowchart LR
    C["Flutter Android and iOS"] -->|"Public JSON API"| J["Spring Boot MVC"]
    subgraph B["Java modular monolith"]
        J --> A["Administration and identity"]
        J --> M["Marketplace and orders"]
        J --> S["Merchant and inventory"]
        J --> K["Cognitive integration"]
        M -->|"Transactional inventory interface"| S
        K -->|"Available catalog snapshot"| S
    end
    B -->|"JPA, transactions and Flyway"| D[("PostgreSQL")]
    K -->|"Private JSON and service authentication"| P["Python FastAPI"]
```

Java owns validated inputs, access control, reference data, prices, inventory and purchases. Business modules expose narrow services or projections. Flutter uses the shared API client and session-aware routes. Python consumes typed snapshots and returns evidence Java can check. Local Java calls Python via a separate internal network and token. Both services read configuration from the environment.

```mermaid
sequenceDiagram
    participant U as Flutter
    participant J as Java
    participant D as PostgreSQL
    participant P as Python
    U->>J: GET /api/v1/health/ready
    J->>D: Validate connection
    J->>P: GET /internal/v1/health with service token
    P-->>J: Health status
    J-->>U: 200 up or 503 down
```

Planned cognitive flow: extract fields and flag ambiguity, retrieve candidate recipes from the knowledge layer, match exact aliases before fuzzy scoring, evaluate curated substitutions, convert compatible units, optimise whole-package quantities within a single store, filter by budget and inventory, rank feasible results, and emit explanations and evidence. Compare against an exact-match baseline. Java independently revalidates basket references, price, expiry and stock at conversion to cart and at checkout. Recommendations never reserve stock. A user confirms the basket before checkout.

Use FastAPI health only inside Compose. Production design requires private networking and HTTPS with secret rotation. Treat ingredient and allergy uncertainty as a reason to withhold a recommendation or ask for clarification. Keep raw requests out of logs by default. [Evaluation plan](EVALUATION_PLAN.md)


## V3 direction

The existing modular monolith/private Python architecture remains authoritative. [V3 cognitive specification](AI_ARCHITECTURE_V3.md) extends the earlier exact/fuzzy baseline flow with custom ANN/DNN/CNN, explicit symbolic rules, constrained search, fuzzy ranking, repair, counterfactuals, two/three-day planning and adaptive feedback. LangGraph is proposed orchestration, not a substitute for those algorithms. No new reasoning implementation or dependency is introduced by reconciliation.

Java will also own persistent pantry, plans, feedback and consent/reset state; Python receives validated snapshots/state only. Pantry and plan entry points use the Java Cognitive boundary, customer UI is Marketplace-owned, and stock/order writers retain Merchant/Marketplace ownership. Model/rule versions and evidence accompany proposed results. Java rejects stale purchases and never silently edits confirmed orders. New schema/API names remain proposals in DATABASE.md/API_CONTRACTS.md until affected-owner approval.

The [accepted commerce boundary](contracts/COMMERCE.md) uses one Marketplace-owned Java transaction. The Merchant port participates in it, and the durable consumed-intent link prevents repeat orders after checkout receipt cleanup. Production activation follows the provider and PostgreSQL integration checks.
