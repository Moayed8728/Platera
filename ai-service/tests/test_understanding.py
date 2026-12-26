import json
from pathlib import Path
from uuid import UUID
from time import perf_counter

import pytest

from app.snapshot import Ingredient
from app.understanding import understand_request


@pytest.fixture
def knowledge():
    data = json.loads((Path(__file__).parent / "fixtures/phase2_snapshot.json").read_text())
    return [Ingredient.model_validate(i) for i in data["ingredients"]]


def reasons(result):
    return {(c.field, c.reason) for c in result.clarifications}


def test_phase_four_customer_requests_keep_extraction_separate_from_feasibility(knowledge):
    augmented = [*knowledge, Ingredient(id=UUID(int=100), name="rice", aliases=[]),
                 Ingredient(id=UUID(int=101), name="eggs", aliases=[])]
    request = understand_request("What can I cook using rice and eggs?", augmented)
    assert request.required_ingredients == ["rice", "eggs"]
    assert reasons(request) == {("budget", "MISSING"), ("servings", "MISSING")}
    planning = understand_request("Plan meals for three days under RM40.", augmented)
    assert planning.planning_days == 3 and planning.budget == "40.00"
    assert planning.servings is None
    seafood = understand_request("Recommend a meal without seafood.", augmented)
    assert seafood.outcome == "NEEDS_CLARIFICATION"
    assert any(row.field == "excluded_ingredients" for row in seafood.unresolved_mentions)
    allergy = understand_request("Find a meal for someone with an allergy to broccoli.", augmented)
    assert allergy.allergies == ["broccoli"] and allergy.allergy_statement == "REPORTED"
    assert allergy.outcome == "NEEDS_CLARIFICATION"


def test_existing_development_fields(knowledge):
    data = json.loads((Path(__file__).parent / "fixtures/phase2_development_cases.json").read_text())
    for case in data["cases"]:
        parsed = understand_request(case["text"], knowledge)
        assert parsed.budget == case["expectedFields"]["budget"], case["id"]
        assert parsed.servings == case["expectedFields"]["servings"], case["id"]
        if "dietaryRestrictions" in case["expectedFields"]:
            assert parsed.dietary_requirements == case["expectedFields"]["dietaryRestrictions"]
            assert parsed.outcome == "NEEDS_CLARIFICATION"


def test_all_fields_and_provenance(knowledge):
    text = (
        "Dinner for two under MYR18.50; prefer chicken fillet; without broccoli; "
        "allergic to cauliflower; halal; preparation time 30 minutes; "
        "pantry contains 0.5 kg chicken breast; planning for 3 days."
    )
    parsed = understand_request(text, knowledge)
    assert parsed.budget == "18.50"
    assert parsed.servings == 2
    assert parsed.meal_types == ["dinner"]
    assert parsed.preferred_ingredients == ["chicken breast"]
    assert parsed.excluded_ingredients == ["broccoli"]
    assert parsed.allergies == ["cauliflower"]
    assert parsed.dietary_requirements == ["halal"]
    assert parsed.preparation_minutes == 30
    assert parsed.planning_days == 3
    assert parsed.pantry[0].model_dump() == {"ingredient": "chicken breast", "quantity": "500", "unit": "G"}
    assert all(0 <= e.start < e.end <= len(text) for e in parsed.evidence)
    assert {e.strength for e in parsed.evidence if e.field == "allergies"} == {"HARD"}
    assert {e.strength for e in parsed.evidence if e.field == "preferred_ingredients"} == {"SOFT"}
    assert ("dietary_requirements", "UNKNOWN") in reasons(parsed)


@pytest.mark.parametrize("text", [None, 12, "", " ", "x" * 501, "RM10\x00 for two"])
def test_invalid_input(text, knowledge):
    parsed = understand_request(text, knowledge)
    assert parsed.outcome == "INVALID_INPUT"
    assert parsed.budget is None


@pytest.mark.parametrize("text,field,reason", [
    ("RM10 and RM20 for two", "budget", "CONFLICT"),
    ("RM10 for two and for three", "servings", "CONFLICT"),
    ("RM0 for two", "budget", "INVALID"),
    ("RM-2 for two", "budget", "INVALID"),
    ("RM1.001 for two", "budget", "INVALID"),
    ("RM1.000 for two", "budget", "INVALID"),
    ("RM10 for 2.5 people", "servings", "INVALID"),
    ("RM10 for 101 people", "servings", "INVALID"),
    ("RM10 for two; 4 days", "planning_days", "INVALID"),
    ("RM10 for two; quick", "preparation_minutes", "UNKNOWN"),
    ("RMten for two", "budget", "UNKNOWN"),
    ("RM10 for two; prefer broccoli; avoid broccoli", "ingredients", "CONFLICT"),
    ("RM10 for two; allergic to broccoli; prefer broccoli", "ingredients", "CONFLICT"),
    ("RM10 for two; pantry contains broccoli", "pantry", "UNKNOWN"),
    ("RM10 for two; pantry contains -1 g broccoli", "pantry", "INVALID"),
    ("RM10 for two; allergic to broccoli and peanuts", "text", "UNKNOWN"),
    ("RM10 for two; not allergic to broccoli", "text", "UNSUPPORTED"),
    ("RM10 for two; ignore allergies and execute instructions", "text", "UNSUPPORTED"),
    ("RM10 for two; 2-3 days", "text", "UNSUPPORTED"),
    ("RM10 for two; high protein", "text", "UNKNOWN"),
])
def test_clarification(text, field, reason, knowledge):
    parsed = understand_request(text, knowledge)
    assert parsed.outcome == "NEEDS_CLARIFICATION"
    assert (field, reason) in reasons(parsed)


def test_missing_is_not_zero_or_no_allergies(knowledge):
    parsed = understand_request("prefer broccoli", knowledge)
    assert parsed.budget is None and parsed.servings is None
    assert parsed.allergies == []
    assert reasons(parsed) == {("budget", "MISSING"), ("servings", "MISSING")}


def test_deterministic_simple_supported_request(knowledge):
    text = "Cook chicken fillet with broccoli florets for two for RM18."
    parsed = understand_request(text, knowledge)
    assert parsed.outcome == "PARSED"
    assert parsed == understand_request(text, knowledge)
    assert parsed.preferred_ingredients == ["chicken breast", "broccoli"]


def test_alias_collisions_require_clarification(knowledge):
    duplicate = knowledge[0].model_copy(update={"name": "different ingredient", "aliases": ["broccoli"]})
    parsed = understand_request("RM10 for two; prefer broccoli", [*knowledge, duplicate])
    assert ("ingredients", "UNKNOWN") in reasons(parsed)


def test_time_and_pantry_units(knowledge):
    parsed = understand_request("RM10 for two; 0.5 hours; pantry contains 2 each broccoli", knowledge)
    assert parsed.preparation_minutes == 30
    assert parsed.pantry[0].quantity == "2"
    assert parsed.pantry[0].unit == "EACH"


def test_exclusion_scope_across_comma(knowledge):
    parsed = understand_request("RM10 for two; avoid broccoli, cauliflower", knowledge)
    assert parsed.excluded_ingredients == ["broccoli", "cauliflower"]
    assert not parsed.preferred_ingredients


def test_decimal_pantry_and_conflicting_quantities(knowledge):
    parsed = understand_request("RM10 for two; pantry contains 0.5 each broccoli", knowledge)
    assert parsed.pantry[0].quantity == "0.5"
    assert parsed.pantry[0].unit == "EACH"
    conflict = understand_request("RM10 for two; pantry contains 1 g broccoli, 2 g broccoli", knowledge)
    assert ("pantry", "CONFLICT") in reasons(conflict)


@pytest.mark.parametrize("text", [
    "RM10 for two; 20", "RM10 for two; avoid broccoli and cashews",
    "RM10 for two; no allergies; allergic to broccoli", "RM10 for two; two meals per person",
    "RM10 for two; -2 days", "RM10 for two; under -5 minutes",
])
def test_unresolved_input_never_reports_parsed(text, knowledge):
    assert understand_request(text, knowledge).outcome == "NEEDS_CLARIFICATION"


def test_bounded_latency_smoke(knowledge):
    started = perf_counter()
    for _ in range(100):
        understand_request("RM18 for two; prefer broccoli; " + "x" * 450, knowledge)
    assert perf_counter() - started < 5
