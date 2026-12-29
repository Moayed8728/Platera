from uuid import UUID

import pytest

from app.snapshot import Ingredient
from app.understanding_v5 import understand_request as old
from app.understanding_v6 import VERSION, understand_request


def foods(*names):
    return [Ingredient(id=UUID(int=index), name=name, aliases=[]) for index, name in enumerate(names, 1)]


@pytest.mark.parametrize('food', ['chicken egg', 'chicken stock', 'chicken seasoning', 'chicken sausage'])
@pytest.mark.parametrize('generic', ['chicken', 'ayam'])
def test_generic_meat_never_selects_an_egg_or_processed_product(food, generic):
    result = understand_request(f'RM30 {generic} and broccoli for two', foods(food, 'broccoli'))
    assert result.outcome == 'NEEDS_CLARIFICATION'
    assert food not in result.preferred_ingredients
    assert result.parser_version == VERSION


def test_meat_and_eggs_in_same_catalog_resolve_to_the_single_meat():
    vocabulary = foods('chicken breast', 'chicken egg', 'chicken stock', 'broccoli')
    result = understand_request('RM30 chicken and broccoli for two', vocabulary)
    assert set(result.preferred_ingredients) == {'chicken breast', 'broccoli'}


def test_multiple_meat_cuts_still_need_clarification():
    result = understand_request('RM30 chicken and broccoli for two', foods('chicken breast', 'chicken thigh', 'broccoli'))
    assert result.outcome == 'NEEDS_CLARIFICATION'


def test_explicit_egg_name_is_preserved():
    result = understand_request('RM30 chicken egg and broccoli for two', foods('chicken egg', 'broccoli'))
    assert set(result.preferred_ingredients) == {'chicken egg', 'broccoli'}


def test_old_candidate_is_preserved_as_a_reproducible_control():
    result = old('RM30 chicken and broccoli for two', foods('chicken egg', 'broccoli'))
    assert 'chicken egg' in result.preferred_ingredients


def test_non_meat_alias_cannot_turn_a_meat_request_into_eggs():
    egg = Ingredient(id=UUID(int=1), name='chicken egg', aliases=['chicken', 'ayam'])
    result = understand_request('RM30 chicken and broccoli for two', [egg, *foods('broccoli')])
    assert result.outcome == 'NEEDS_CLARIFICATION'
    assert 'chicken egg' not in result.preferred_ingredients
