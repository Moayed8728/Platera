"""Validate the proposed Merchant picker page."""
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

SPEC = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "docs/contracts/business-draft.openapi.yaml").read_text(encoding="utf-8")
)
OPERATION = SPEC["paths"]["/api/v1/merchant/ingredients"]["get"]
SCHEMA = OPERATION["responses"]["200"]["content"]["application/json"]["schema"]
VALIDATOR = Draft202012Validator({**SCHEMA, "components": SPEC["components"]}, format_checker=FormatChecker())
OPTION = {"id": "00000000-0000-4000-8000-000000000010", "name": "broccoli"}
PAGE = {"items": [OPTION], "page": 0, "size": 20, "total": 1}


def test_picker_contract_is_merchant_only_and_provider_pending():
    assert OPERATION["x-required-role"] == "approved merchant"
    assert OPERATION["x-implementation-status"] == "proposed-contract-pending-owner-review"
    assert OPERATION["security"] == [{"Bearer": []}]
    assert set(OPERATION["responses"]) == {"200", "400", "401", "403"}
    assert OPERATION["parameters"] == [{"$ref": "#/components/parameters/Page"},
                                      {"$ref": "#/components/parameters/PageSize"}]


def test_picker_validates_results_and_empty_pages():
    VALIDATOR.validate(PAGE)
    VALIDATOR.validate({**PAGE, "items": [], "page": 5})


@pytest.mark.parametrize("page", [
    {**PAGE, "items": [{"id": "broccoli", "name": "broccoli"}]},
    {**PAGE, "items": [{**OPTION, "allergySafe": True}]},
    {**PAGE, "page": -1},
    {**PAGE, "size": 101},
])
def test_picker_rejects_noncanonical_or_invalid_results(page):
    assert not VALIDATOR.is_valid(page)
