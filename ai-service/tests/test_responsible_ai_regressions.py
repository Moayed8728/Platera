from uuid import UUID

import pytest

from app.snapshot import Ingredient
from app.understanding import understand_request


@pytest.mark.parametrize("phrase,field", [("peanut allergy","allergies"),("egg allergy","allergies"),
    ("prawn allergies","allergies"),("eggs to avoid","excluded_ingredients")])
def test_postfix_restrictions_are_hard_and_never_preferences(phrase,field):
    vocabulary=[Ingredient(id=UUID(int=number),name=name,aliases=[name+"s"]) for number,name in enumerate(("peanut","egg","prawn"),1)]
    result=understand_request("RM20 for two, "+phrase,vocabulary)
    assert result.outcome=="NEEDS_CLARIFICATION"
    assert not result.preferred_ingredients
    assert getattr(result,field)
    assert all(row.strength=="HARD" for row in result.evidence if row.field==field)
