import json
from pathlib import Path

import pytest

from app.snapshot import Ingredient
from app.understanding import understand_request


CASES=json.loads((Path(__file__).parent/"fixtures/request_grammar_v1.json").read_text())["cases"]


@pytest.fixture
def ingredients():
    source=json.loads((Path(__file__).parent/"fixtures/phase2_snapshot.json").read_text())
    return [Ingredient.model_validate(item) for item in source["ingredients"]]


@pytest.mark.parametrize("text", ["2 servings; RM18", "serves two; RM18", "servings:2; RM18", "two people; RM18"])
def test_count_grammars(text,ingredients):
    result=understand_request(text,ingredients)
    assert result.servings==2 and result.budget=="18.00"
    assert result.outcome=="PARSED"


def test_hard_ingredients_are_separate_from_soft_preferences(ingredients):
    result=understand_request("RM18 for two; must include broccoli; prefer cauliflower",ingredients)
    assert result.required_ingredients==["broccoli"]
    assert result.preferred_ingredients==["cauliflower"]
    assert all(row.strength=="HARD" for row in result.evidence if row.field=="required_ingredients")
    conflict=understand_request("RM18 for two; must include broccoli; avoid broccoli",ingredients)
    assert conflict.outcome=="NEEDS_CLARIFICATION"


@pytest.mark.parametrize("phrase,quantity,unit",[("500 grams broccoli","500","G"),
    ("broccoli (500 g)","500","G"),("0.5 kilograms broccoli","500","G"),
    ("2 pieces broccoli","2","EACH"),("broccoli 250 millilitres","250","ML")])
def test_pantry_word_units_and_postfix_quantities(phrase,quantity,unit,ingredients):
    result=understand_request("RM18 for two; pantry contains "+phrase,ingredients)
    assert result.outcome=="PARSED"
    assert result.pantry[0].quantity==quantity and result.pantry[0].unit==unit
    for row in result.evidence:assert 0<=row.start<row.end<=len("RM18 for two; pantry contains "+phrase)


def test_meal_count_duration_and_hyphenated_time(ingredients):
    result=understand_request("RM18 for two; 2 meals; 3-day plan; 30-minute prep time",ingredients)
    assert result.outcome=="PARSED"
    assert result.meal_count==2 and result.planning_days==3 and result.preparation_minutes==30


def test_user_denial_is_distinct_from_missing_or_unresolved_allergy(ingredients):
    assert understand_request("RM18 for two",ingredients).allergy_statement=="UNPROVIDED"
    none=understand_request("RM18 for two; no known allergies",ingredients)
    assert none.allergy_statement=="USER_STATED_NONE" and none.outcome=="PARSED"
    unresolved=understand_request("RM18 for two; allergic to broccoli and peanuts",ingredients)
    assert unresolved.allergy_statement=="UNRESOLVED"
    assert any(item.field=="allergies" and "peanuts" in item.value for item in unresolved.unresolved_mentions)
    assert unresolved.outcome=="NEEDS_CLARIFICATION"
    contradiction=understand_request("RM18 for two; no allergies; allergic to broccoli",ingredients)
    assert contradiction.allergy_statement=="CONFLICT" and contradiction.outcome=="NEEDS_CLARIFICATION"


def test_unknown_mandatory_ingredient_is_retained_not_dropped(ingredients):
    result=understand_request("RM18 for two; must include broccoli and tempeh",ingredients)
    assert result.outcome=="NEEDS_CLARIFICATION"
    assert any(row.field=="required_ingredients" and "tempeh" in row.value for row in result.unresolved_mentions)


def test_specific_or_qualified_allergy_denial_is_not_global_none(ingredients):
    for text in ("RM18 for two; no allergies to peanuts", "RM18 for two; no allergies except broccoli"):
        result=understand_request(text,ingredients)
        assert result.allergy_statement!="USER_STATED_NONE"
        assert result.outcome=="NEEDS_CLARIFICATION"


@pytest.mark.parametrize("case",CASES,ids=lambda case:case["id"])
def test_annotated_development_grammar(case,ingredients):
    result=understand_request(case["text"],ingredients)
    actual=result.model_dump()
    for field,value in case["expected"].items():assert actual[field]==value
    assert result.outcome==case["outcome"]
