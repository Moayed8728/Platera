# COG-001 bounded grammar and hard-requirement refinements

Moayed Mohamed, 25 December 2026. Branch `feature/cognitive-COG-001-refinements`, stacked
on CNN pipeline `85824ff` and latest main `5f94a4c`. Related #23, plus cross-component
hard-constraint correctness for #26/#27. No live endpoint or Phase 4 workflow is introduced.

Parser version `english-rules-v2` adds serving-count noun/serves/colon forms, meal counts,
hyphenated time/duration, word units, prefix/postfix pantry quantities and explicit mandatory
ingredients separate from soft preferences. Source spans, exact decimals, invalid/bounded counts,
missing/unknown/conflict outcomes and all existing development fields remain intact.

Unresolved hard mentions (including unfamiliar allergens and required foods) are retained with
raw normalized text/field/span/HARD provenance for clarification; they are not discarded or
assigned an invented canonical ID. Allergy statement status distinguishes UNPROVIDED,
USER_STATED_NONE, REPORTED, UNRESOLVED and CONFLICT. A partial/qualified denial such as
"no allergies to peanuts" or "except broccoli" is never interpreted as a global denial. User-stated
none is a customer statement, not proof of biological safety or complete product declarations.

Mandatory canonical ingredients now propagate through symbolic derivation, goal conditions and
independent basket validation. A cheaper substitute cannot silently replace a required ingredient.
Known substitutions still require explicit curated-condition and user confirmation. Contradictory
product IDs with incompatible authoritative ingredient/package facts are rejected rather than
choosing whichever listing came last. Synthetic search fixtures now use distinct product IDs for
different package sizes; [search comparison v0.2](../../ai-service/experiments/search-v0.2.json) reruns
the same independent oracle after that stricter consistency check. v0.1 remains original evidence
for its earlier code hash rather than being silently rewritten.

New [original grammar annotations](../../ai-service/tests/fixtures/request_grammar_v1.json): 40
synthetic supported English development cases, 144 exactly normalized labelled fields, all
recovered. These repeat ten deliberate grammar patterns across counts; they are **not independent
or held-out accuracy estimates**, and no assessment target is claimed. Measured local 400-call
development latency: median .271 ms / p95 .455 ms. Exact evidence is in
`ai-service/experiments/request-grammar-v1.json`. Unknown aliases, complex alternatives, unsupported
language and missing safety declarations still clarify; no unrestricted-language claim is made.

Full Python suite after refinements and new consistency checks: **234 passed in 7.25 s**. Three
standalone component compatibility tests connect parsed fields, the actual saved neural export,
authoritative mapping validation, derivation, basket search and fuzzy ranking on an explicit
synthetic snapshot. A further test rejects contradictory product/package facts. This is standalone
algorithm compatibility, **not live Flutter/Java recommendation integration** or LangGraph execution.
No held-out outcomes, external LLM, dependency/runtime contract/schema or teammate implementation
was changed. Final aggregate checks and synchronized pushed heads are recorded in delivery.

Human next action: review the increment after its prerequisite branches; coordinate the CORE-005
request/evidence wire packet, Qaid's customer confirmation/clarification UI and Elnamla's independent
language/input evaluation. #23 remains partial for those acceptance/review dependencies. Normal
four-job CI and independent review still gate human merge; no issue closure or self-approval.
Rollback is a code/test/docs revert without SQL. Codex assistance disclosed; Moayed owns the human
contribution and assessed AI-use declaration.
