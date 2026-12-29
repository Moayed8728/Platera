from uuid import UUID

import pytest

from app.snapshot import Ingredient
from app.understanding_v7_2 import understand_request

FOODS = [
    Ingredient(id=UUID(int=1), name="egg", aliases=["telur"]),
    Ingredient(id=UUID(int=2), name="milk", aliases=["susu"]),
]


@pytest.mark.parametrize("text", [
    "Could you recommend lunch? RM29 for two adults; allergic to milk.",
    "Tolong cadangkan hidangan: bajet saya RM29 untuk kami berdua; alergi kepada susu.",
    "Please suggest lunch; bajet saya RM29 for 2 diners; allergic to susu.",
])
def test_regional_framing_preserves_allergy_and_source_spans(text):
    result = understand_request(text, FOODS)
    assert (result.outcome, result.budget, result.servings) == ("PARSED", "29.00", 2)
    assert result.allergies == ["milk"]
    assert all(0 <= observation.start < observation.end <= len(text) for observation in result.evidence)


@pytest.mark.parametrize("text", [
    "I need a meal, my budget is RM29 or RM37 for two adults; allergic to egg.",
    "Bajet saya RM29 untuk kami berdua atau bertiga; alergi kepada telur.",
    "Please suggest dinner, RM29 for two adults and a child; allergic to egg.",
])
def test_framing_does_not_clear_uncertainty_or_confirmed_allergy(text):
    result = understand_request(text, FOODS)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert result.allergies == ["egg"]


def test_framing_does_not_change_invalid_input_status():
    result = understand_request("Please recommend dinner,\x00 RM25 for two", FOODS)
    assert result.outcome == "INVALID_INPUT"
