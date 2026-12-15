# Cognitive AI and recommendation

Moayed Mohamed owns recipe and ingredient knowledge, Java recommendation APIs and validation, Python reasoning, and the Flutter assistant. [COG-004](https://github.com/Moayed8728/Platera/issues/4) establishes the Phase 2 boundary. COG-001 and COG-002 cover extraction and reasoning in Phase 3.

Java loads recipe ingredients, serving counts and preparation times from PostgreSQL. V3 adds canonical aliases and curated, directed substitution knowledge. Apply V3 after Merchant V2 in shared environments. The one synthetic substitution has a recipe-specific condition and quantity ratio. It conveys no verified dietary or allergy compatibility. Those remain unknown unless supported by source data, and hard constraints must be checked before suggesting a substitute.

The private snapshot validation service exercises the same authenticated timeout-bound transport used for health. A successful response returns counts and a validation status. It performs schema, identifier, expiry, package and amount checks and never mutates data. Missing product ingredient mapping is explicit with a null ID. An HTTP 422 is a rejected snapshot, an unexpected receipt is an invalid response, and transport failures are unavailable. Requests and secrets are not echoed in error bodies.

The authored [snapshot fixture](../../ai-service/tests/fixtures/phase2_snapshot.json) supports integration development independently of the [held-out benchmark plan](../EVALUATION_PLAN.md). No benchmark outcomes are recorded here. The public recommendation contract remains under review. Flutter DTOs share the existing client and session boundary when the public endpoint is approved.
