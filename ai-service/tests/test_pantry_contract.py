"""Proposed wire-contract checks, not a pantry service or persistence test."""
import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
import yaml


CONTRACTS = Path(__file__).resolve().parents[2] / "docs/contracts"
SPEC_PATH = CONTRACTS / "pantry-draft.openapi.yaml"
SPEC = yaml.safe_load(SPEC_PATH.read_text())
FIXTURE = json.loads((CONTRACTS / "fixtures/pantry.json").read_text())
REGISTRY = Registry().with_resources(
    (path.as_uri(), Resource.from_contents(yaml.safe_load(path.read_text()),
                                         default_specification=DRAFT202012))
    for path in CONTRACTS.glob("*.yaml")
)


def validator(schema):
    return Draft202012Validator(
        {"$id": SPEC_PATH.as_uri(), "$ref": f"#/components/schemas/{schema}",
         "components": SPEC["components"]},
        registry=REGISTRY, format_checker=FormatChecker())


@pytest.mark.parametrize("name,schema", [
    ("manual", "PantryEntryInput"), ("camera", "PantryEntryInput"),
    ("entry", "PantryEntry"), ("correction", "PantryCorrection"),
    ("consumption", "PantryConsumption"), ("receipt", "PantryConsumptionReceipt"),
    ("exhaustedReceipt", "PantryConsumptionReceipt"), ("emptyPage", "PantryPage"),
])
def test_shared_pantry_examples(name, schema):
    validator(schema).validate(FIXTURE[name])


@pytest.mark.parametrize("change", [
    {"quantity": "0"}, {"quantity": "0.000"}, {"quantity": "-1"},
    {"quantity": "01"}, {"quantity": "0.0001"}, {"quantity": 1.5},
    {"unit": "KG"}, {"confirmed": False}, {"source": "CAMERA_CONFIRMED"},
    {"ingredientId": "not-a-uuid"}, {"expiresAt": "next week"},
    {"userId": "10000000-0000-4000-8000-000000000001"},
    {"recognitionId": "90000000-0000-4000-8000-000000000001"},
])
def test_invalid_or_unconfirmed_input_is_rejected(change):
    assert list(validator("PantryEntryInput").iter_errors({**FIXTURE["manual"], **change}))


def test_small_and_fractional_household_quantities_remain_supported():
    for quantity, unit in [("0.001", "G"), ("1.5", "EACH")]:
        validator("PantryEntryInput").validate({**FIXTURE["manual"], "quantity": quantity, "unit": unit})


def test_create_request_requires_owner_capability():
    assert not validator("PantryCreateRequest").is_valid(FIXTURE["manual"])
    validator("PantryCreateRequest").validate(
        {**FIXTURE["manual"], "createCapabilityId": "c0000000-0000-4000-8000-000000000001"})


def test_corrections_require_concurrency_token_and_reject_injected_ownership():
    payload = copy.deepcopy(FIXTURE["correction"])
    payload.pop("expectedVersion")
    assert list(validator("PantryCorrection").iter_errors(payload))
    assert list(validator("PantryCorrection").iter_errors({**FIXTURE["correction"], "expectedVersion": 0}))
    assert list(validator("PantryCorrection").iter_errors({**FIXTURE["correction"], "userId": FIXTURE["entry"]["id"]}))


@pytest.mark.parametrize("change", [{"confirmed": False}, {"expectedVersion": 0}, {"quantity": "0"}])
def test_consumption_requires_explicit_confirmation_positive_amount_and_version(change):
    assert list(validator("PantryConsumption").iter_errors({**FIXTURE["consumption"], **change}))


@pytest.mark.parametrize("change", [{"exhausted": True}, {"remainingQuantity": "0"}])
def test_receipt_cannot_claim_conflicting_remaining_state(change):
    assert list(validator("PantryConsumptionReceipt").iter_errors({**FIXTURE["receipt"], **change}))


def test_new_pantry_paths_do_not_replace_existing_operation_definitions():
    legacy = yaml.safe_load((CONTRACTS / "business-draft.openapi.yaml").read_text())
    assert not (SPEC["paths"].keys() & legacy["paths"].keys())
    assert SPEC["security"] == [{"Bearer": []}]
