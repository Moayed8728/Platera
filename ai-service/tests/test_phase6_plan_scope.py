"""A scoped recipe alternative must preserve the customer's other saved days."""
from datetime import timedelta
from pathlib import Path
import json

import pytest
from app.plan_api import PlanRequest, propose


@pytest.mark.parametrize("days", (2, 3))
def test_recipe_choice_keeps_all_other_saved_days_even_when_new_recipe_is_cheaper(days):
    fixture = json.loads((Path(__file__).resolve().parents[2] / "docs/contracts/fixtures/phase4-recommendations.json").read_text())
    catalog = {key: value for key, value in fixture["snapshot"].items() if key not in ("contractVersion", "snapshotId", "safetyFacts")}
    from datetime import datetime
    start = datetime.fromisoformat(catalog["referenceTime"].replace("Z", "+00:00")) + timedelta(hours=4)
    wire = {"snapshotId": "00000000-0000-4000-8000-000000000001", "operation": "PLAN", "catalog": catalog,
            "times": [(start + timedelta(days=i)).isoformat() for i in range(days)], "servings": 2, "budgetCents": 10000,
            "allergies": [], "diets": [], "pantry": [],
            "offerStorage": {row["id"]: (start + timedelta(days=5)).isoformat() for row in catalog["listings"]}}
    original = propose(PlanRequest.model_validate(wire))
    assert original.outcome == "FEASIBLE"
    saved = original.draft.model_dump(mode="json")
    cheap_id = "60000000-0000-4000-8000-000000000099"
    cheap = {**catalog["recipes"][0], "id": cheap_id,
             "ingredients": [{**catalog["recipes"][0]["ingredients"][1], "quantity": "1"}]}
    fresh = {**catalog, "recipes": [*catalog["recipes"], cheap]}
    changed = propose(PlanRequest.model_validate({**wire, "operation": "ALTERNATIVES", "catalog": fresh,
                      "previous": saved, "change": {"recipe": {"day": 2, "recipeId": cheap_id}}}))
    assert changed.outcome == "FEASIBLE"
    assert str(changed.draft.recipes[1]) == cheap_id
    for day in range(days):
        if day != 1:
            assert changed.draft.recipes[day] == original.draft.recipes[day]
    assert original.draft.model_dump(mode="json") == saved
