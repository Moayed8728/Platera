from uuid import UUID

import pytest

from app.parser_selection import LIVE_PARSER
from app.snapshot import Ingredient
from app.understanding_v7 import quantity_questions, understand_request

FOODS = [
    Ingredient(id=UUID(int=index), name=name, aliases=aliases)
    for index, (name, aliases) in enumerate(
        [("egg", ["telur"]), ("milk", ["susu"]), ("carrot", ["lobak merah"])], 1
    )
]


@pytest.mark.parametrize(("text", "field"), [
    ("RM25–35 for three; allergic to egg", "budget"),
    ("Bajet RM24 atau RM34 untuk tiga orang; alergi kepada telur", "budget"),
    ("RM40 for 2 to 4 people; without milk", "servings"),
    ("RM40 untuk dua hingga empat orang; tanpa susu", "servings"),
    ("RM18 per serving for three; without milk", "budget"),
    ("RM32 for three; around 25 minutes", "preparation_minutes"),
    ("RM32 for three; 2 to 3 days", "planning_days"),
])
def test_ambiguous_amount_requires_clarification(text, field):
    result = understand_request(text, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert getattr(result, field) is None
    assert any(item.field == field and text[item.start:item.end] == item.value
               for item in result.unresolved_mentions)
    if "allergic" in text or "alergi" in text:
        assert result.allergies == ["egg"]
    if "without" in text or "tanpa" in text:
        assert result.excluded_ingredients == ["milk"]


@pytest.mark.parametrize("text", [
    "Please suggest a recipe, RM25.50 for three; allergic to egg",
    "Cadangkan satu resipi: bajet RM25.50 untuk tiga orang; alergi kepada telur",
])
def test_recognized_framing_keeps_exact_facts(text):
    result = understand_request(text, FOODS)
    assert (result.outcome, result.budget, result.servings) == ("PARSED", "25.50", 3)
    assert result.allergies == ["egg"]
    assert all(0 <= item.start < item.end <= len(text) for item in result.evidence)


def test_recovery_candidate_stays_out_of_live_selection():
    assert LIVE_PARSER == "en-ms-grammar-v5-dev1"


@pytest.mark.parametrize("text", ["Bajet RM25 untuk seorang", "RM25 and 3 people"])
def test_independent_numeric_slots_are_not_a_range_or_rate(text):
    assert quantity_questions(text) == []
