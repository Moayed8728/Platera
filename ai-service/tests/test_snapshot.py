import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from app.main import create_app


TOKEN = "test-token-only-for-snapshot-checks"
ENDPOINT = "/internal/v1/snapshots/validate"
HEADERS = {"X-Service-Token": TOKEN}
FIXTURE = Path(__file__).parent / "fixtures" / "phase2_snapshot.json"
SCHEMA = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "snapshot-validation.schema.yaml"


@pytest.fixture
def snapshot():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", TOKEN)
    with TestClient(create_app()) as test_client:
        yield test_client


def test_fixture_matches_contract_and_returns_receipt(client, snapshot):
    validator = Draft202012Validator(yaml.safe_load(SCHEMA.read_text(encoding="utf-8")),
                                     format_checker=FormatChecker())
    validator.validate(snapshot)
    response = client.post(ENDPOINT, json=snapshot, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {
        "status": "validated", "recipes": 1, "listings": 1, "ingredients": 3, "substitutions": 1,
    }


def test_internal_snapshot_requires_token(client, snapshot):
    assert client.post(ENDPOINT, json=snapshot).status_code == 401


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("availablePackages", 0),
        ("availablePackages", "4"),
        ("discountedPrice", 9.0),
        ("packageQuantity", "0.000"),
        ("expiresAt", "2027-01-10T00:00:00Z"),
        ("expiresAt", "2030-01-20T12:00:00"),
        ("ingredientId", "10000000-0000-4000-8000-000000000001"),
    ],
)
def test_rejects_ineligible_listings_without_echoing_request(client, snapshot, key, value):
    snapshot["listings"][0][key] = value
    response = client.post(ENDPOINT, json=snapshot, headers=HEADERS)
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid snapshot"}


def test_unmapped_product_is_explicit_and_permitted(client, snapshot):
    snapshot["listings"][0]["ingredientId"] = None
    assert client.post(ENDPOINT, json=snapshot, headers=HEADERS).status_code == 200


def test_rejects_unknown_recipe_ingredient(client, snapshot):
    snapshot["recipes"][0]["ingredients"][0]["ingredientId"] = "10000000-0000-4000-8000-000000000001"
    assert client.post(ENDPOINT, json=snapshot, headers=HEADERS).status_code == 422
