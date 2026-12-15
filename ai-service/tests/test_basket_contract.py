"""Shared transport fixture only; Python neither owns carts nor accesses their database."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator
import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "docs/contracts/business-draft.openapi.yaml").read_text())
FIXTURE = json.loads((ROOT / "docs/contracts/fixtures/basket-candidate.json").read_text())
VALIDATOR = Draft202012Validator({"$ref": "#/components/schemas/BasketCandidate", "components": SPEC["components"]})


def test_shared_basket_candidate_matches_contract():
    VALIDATOR.validate(FIXTURE)


@pytest.mark.parametrize("change", [{"items": []}, {"total": "NaN"}, {"storeId": None},
    {"items": [{"listingId": FIXTURE["items"][0]["listingId"], "packages": 0}]}])
def test_invalid_candidate_is_rejected(change):
    assert list(VALIDATOR.iter_errors({**FIXTURE, **change}))
