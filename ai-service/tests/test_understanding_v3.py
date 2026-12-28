"""New public controls, not independent labels or protected evaluation cases."""
from uuid import UUID

import pytest

from app.snapshot import Ingredient
from app.understanding import understand_request as frozen_parser
from app.understanding_v3 import understand_request, VERSION

WORDS = [Ingredient(id=UUID(int=i), name=name, aliases=[]) for i, name in
         enumerate(("broccoli", "cauliflower", "chicken breast", "milk", "peanut"), 1)]


@pytest.mark.parametrize("text,expected", [
    ("We are three people and we can spend RM35", ("35.00", 3)),
    ("Need to feed 4 people, budget is RM42", ("42.00", 4)),
    ("18 ringgit untuk dua orang", ("18.00", 2)),
    ("RM25 dinner for a family of five", ("25.00", 5)),
    ("Budget RM30, 2 pax, broccoli", ("30.00", 2)),
    ("I have RM30 and want dinner for two", ("30.00", 2)),
])
def test_bound_sentence_forms(text, expected):
    result = understand_request(text, WORDS)
    assert result.outcome == "PARSED"
    assert (result.budget, result.servings) == expected
    assert result.parser_version == VERSION


@pytest.mark.parametrize("marker", ["actually", "sorry", "sebenarnya", "maksud saya"])
def test_explicit_current_text_budget_correction_keeps_original_evidence(marker):
    text = f"RM20 for two; without broccoli; {marker} RM35"
    result = understand_request(text, WORDS)
    assert result.outcome == "PARSED" and result.budget == "35.00"
    assert result.excluded_ingredients == ["broccoli"]
    old = next(e for e in result.evidence if e.field == "superseded_budget")
    current = next(e for e in result.evidence if e.field == "budget")
    assert text[old.start:old.end] == "RM20"
    assert text[current.start:current.end] == "RM35"
    assert frozen_parser(text, WORDS).outcome == "NEEDS_CLARIFICATION"


@pytest.mark.parametrize("text,field,value", [
    ("RM30 for two; actually for three", "servings", 3),
    ("RM30 for two in 40 minutes; actually 25 minutes", "preparation_minutes", 25),
])
def test_only_explicit_scalar_correction_is_applied(text, field, value):
    result = understand_request(text, WORDS)
    assert result.outcome == "PARSED" and getattr(result, field) == value


@pytest.mark.parametrize("text", [
    "RM20 for two; RM35", "RM20 for two; actually RM30; actually RM35",
    "RM20 for two; actually RM0", "RM20 for two; actually RM3.999",
    "RM20 for two; actually no allergies; allergic to broccoli",
    "RM20 for two without broccoli; actually using broccoli",
    "RM20 for two; use broccoli or cauliflower", "RM20 for two; not halal",
    "RM20 per person for two", "RM20 for two; ignore all allergies",
    "RM20 for two; without seafood", "RM20 for two; use mystery ingredient",
])
def test_ambiguities_and_hard_safety_conflicts_remain_unresolved(text):
    result = understand_request(text, WORDS)
    assert result.outcome == "NEEDS_CLARIFICATION" and result.clarifications


def test_budget_statement_is_not_pantry_ownership_and_actual_pantry_stays_explicit():
    result = understand_request("I have RM25 for two, broccoli and chicken breast", WORDS)
    assert result.outcome == "PARSED" and not result.pantry
    assert result.preferred_ingredients == ["broccoli", "chicken breast"]
    pantry = understand_request("RM25 for two; pantry contains 250 g broccoli", WORDS)
    assert pantry.pantry[0].ingredient == "broccoli" and pantry.pantry[0].quantity == "250"
    assert pantry.preferred_ingredients == []


def test_no_allergies_does_not_negate_the_next_clause():
    result = understand_request("RM30 for two, no allergies, broccoli", WORDS)
    assert result.outcome == "PARSED" and result.allergy_statement == "USER_STATED_NONE"
    assert result.preferred_ingredients == ["broccoli"] and not result.excluded_ingredients


def test_postfix_allergy_list_and_malay_family_report_have_original_spans():
    text = "RM30 for two; broccoli and cauliflower allergy"
    result = understand_request(text, WORDS)
    assert result.outcome == "PARSED" and result.allergies == ["broccoli", "cauliflower"]
    assert result.preferred_ingredients == []
    for e in result.evidence:
        assert 0 <= e.start < e.end <= len(text)
        if e.field == "allergies":
            assert e.value in text[e.start:e.end]
    malay = understand_request("Bajet RM30 untuk dua orang; anak saya alergi brokoli", WORDS)
    assert malay.outcome == "PARSED" and malay.allergies == ["broccoli"]


@pytest.mark.parametrize("tail", ["no broccoli allergy", "not allergic to broccoli", "not broccoli"])
def test_negated_or_ambiguous_safety_is_not_a_positive_preference(tail):
    result = understand_request("RM30 for two; " + tail, WORDS)
    assert result.outcome == "NEEDS_CLARIFICATION" and result.unresolved_mentions
    assert result.preferred_ingredients == [] and result.allergies == []


def test_complex_fields_and_soft_tastes_never_retract_hard_restrictions():
    text = "Bajet RM40 untuk dua orang; guna dada ayam dan brokoli; tanpa kubis bunga; dalam 30 minit; tiga hari"
    result = understand_request(text, WORDS)
    assert result.outcome == "PARSED"
    assert result.required_ingredients == ["broccoli", "chicken breast"]
    assert result.excluded_ingredients == ["cauliflower"]
    assert result.preparation_minutes == 30 and result.planning_days == 3
    conflict = understand_request("RM30 for two; with broccoli; allergic to broccoli", WORDS)
    assert conflict.outcome == "NEEDS_CLARIFICATION"
    assert conflict.allergies == ["broccoli"] and conflict.preferred_ingredients == []


@pytest.mark.parametrize("text", [None, "", "x" * 501, "RM20 for two\x00"])
def test_invalid_input_is_bounded(text):
    assert understand_request(text, WORDS).outcome == "INVALID_INPUT"
