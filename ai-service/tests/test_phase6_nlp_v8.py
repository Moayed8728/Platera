"""Safety and downstream compatibility for the isolated V8 candidate."""

import json
from pathlib import Path
from uuid import UUID

import pytest

from app.parser_selection import LIVE_PARSER, PARSERS
from app.recommendation import RecommendationSnapshot, compute_recommendations
from app.snapshot import Ingredient
from app.understanding_v8 import VERSION, understand_request


FOODS = [Ingredient(id=UUID(int=i), name=name, aliases=aliases) for i, (name, aliases) in enumerate((
    ("egg", ["telur"]), ("milk", ["susu"]), ("rice", ["beras"]), ("carrot", ["lobak merah"]),
    ("broccoli", ["brokoli"]), ("tofu", ["tauhu"]), ("peanut", ["kacang tanah"]),
), 1)]
CONTRACTS = Path(__file__).resolve().parents[2] / "docs/contracts/fixtures"


def test_numbers_stay_in_their_own_slots_and_preserve_offsets():
    text = "Can you plan dinner? MYR44,20 for a party of 3; prep 1 jam dan dua puluh minit."
    result = understand_request(text, FOODS)
    assert (result.outcome, result.budget, result.servings) == ("PARSED", "44.20", 3)
    assert result.meal_types == ["dinner"] and result.preparation_minutes == 80
    assert {item.field: text[item.start:item.end] for item in result.evidence} == {
        "budget": "MYR44,20", "servings": "for a party of 3", "meal_types": "dinner",
        "preparation_minutes": "1 jam dan dua puluh minit",
    }


def test_adjacent_person_and_time_counts_are_not_a_range():
    result = understand_request("RM39 for 2 and 25 minutes; vegan", FOODS)
    assert (result.outcome, result.servings, result.preparation_minutes) == ("PARSED", 2, 25)
    assert result.dietary_requirements == ["vegan"]


@pytest.mark.parametrize(("suffix", "field"), (
    ("RM20 each for four; without milk", "budget"),
    ("RM20 for about three adults; without milk", "servings"),
    ("RM20 for two; prep more than 12 minutes; without milk", "preparation_minutes"),
    ("RM20 for two; 2 hingga 3 hari; without milk", "planning_days"),
    ("RM20 for two; 2 meals each day; without milk", "meal_count"),
    ("RM20 for 75 g carrot; without milk", "servings"),
    ("RM20 for 3 tofu; without milk", "servings"),
))
def test_ambiguous_quantities_leave_other_hard_constraints(suffix, field):
    result = understand_request(suffix, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION" and getattr(result, field) is None
    assert result.excluded_ingredients == ["milk"]
    assert any(item.field == field and suffix[item.start:item.end] == item.value for item in result.unresolved_mentions)


def test_pantry_range_leaves_an_unresolved_item_and_separate_exact_lots():
    text = "RM45 untuk tiga orang; pantri: tauhu sekitar 170 g, setengah kg beras dan 2 biji telur."
    result = understand_request(text, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert [(item.ingredient, item.quantity, item.unit) for item in result.pantry] == [
        ("tofu", None, None), ("rice", "500", "G"), ("egg", "2", "EACH"),
    ]
    assert any(item.field == "pantry" and item.value == "sekitar 170 g" for item in result.unresolved_mentions)


def test_mandatory_postfix_stays_hard_and_can_conflict():
    text = "RM36 for two; brokoli wajib; avoid broccoli."
    result = understand_request(text, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert result.required_ingredients == result.excluded_ingredients == ["broccoli"]
    assert result.preferred_ingredients == []
    assert any(text[item.start:item.end] == "brokoli wajib" and item.strength == "HARD" for item in result.evidence)


def test_uncertain_allergy_preserves_other_confirmed_ingredients():
    text = "RM33 for two; allergic to milk; mungkin alergi kepada telur; prefer carrot."
    result = understand_request(text, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION" and result.allergy_statement == "UNRESOLVED"
    assert result.allergies == ["milk"] and result.preferred_ingredients == ["carrot"]
    assert any(item.value == "mungkin alergi kepada telur" for item in result.unresolved_mentions)


def test_ambiguous_exclusion_and_optional_diet_do_not_soften_to_preferences():
    result = understand_request("RM47 for three; skip rice or egg; halal; vegan if possible", FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert result.preferred_ingredients == result.excluded_ingredients == []
    assert result.dietary_requirements == ["halal"]
    assert {item.field for item in result.unresolved_mentions} == {"excluded_ingredients", "dietary_requirements"}


@pytest.mark.parametrize("text", (
    "Tolong tulis emel dalam 5 minit", "Can you set an alarm for three?", "Please solve this math problem in 20 minutes",
))
def test_explicit_non_meal_commands_are_declined_without_extraction(text):
    result = understand_request(text, FOODS)
    assert result.outcome == "INVALID_INPUT" and result.evidence == []
    assert result.budget is result.servings is result.preparation_minutes is None


def test_unknown_intent_keeps_a_non_recommending_outcome():
    result = understand_request("Can you check traffic nearby?", FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"


@pytest.mark.parametrize(("text", "reason"), (
    ("Can you plan lunch? RM45 for two; 2 days.", "USE_MEAL_PLAN_WORKFLOW"),
    ("RM37 for two; pantry: 210 g broccoli.", "CONFIRM_PANTRY_QUANTITIES"),
    ("RM37 for two; prep limit is 1 hour; must be halal.", None),
    ("RM37 for two; perhaps allergic to broccoli.", None),
))
def test_existing_recommendation_boundary_validates_offline_v8_output(text, reason):
    fixture = json.loads((CONTRACTS / "phase4-recommendations.json").read_bytes())["snapshot"]
    snapshot = RecommendationSnapshot.model_validate(fixture | {"text": text})
    candidate = understand_request(text, snapshot.ingredients)
    result = compute_recommendations(snapshot, candidate)
    assert result.outcome == "NEEDS_CLARIFICATION" and result.results == []
    if reason:
        assert candidate.outcome == "PARSED"
        assert reason in result.clarifications


def test_the_live_dispatch_remains_pinned_to_v5():
    assert LIVE_PARSER == "en-ms-grammar-v5-dev1"
    assert VERSION not in PARSERS
