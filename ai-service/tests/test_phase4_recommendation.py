"""Development checks for the Phase 4 private recommendation contract."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
import pytest
from referencing import Registry
from referencing.jsonschema import DRAFT202012
import yaml

from app.knowledge import ALLERGEN_CODES
from app.main import create_app
from app.recommendation import RecommendationSnapshot
from app.workflow import RecommendationCommand, run_workflow


CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"
FIXTURE = json.loads((CONTRACTS / "fixtures/phase4-recommendations.json").read_text(encoding="utf-8"))
REGISTRY = Registry().with_resources(
    (path.as_uri(), DRAFT202012.create_resource(yaml.safe_load(path.read_text(encoding="utf-8"))))
    for path in CONTRACTS.glob("*.yaml")
)
TOKEN = "synthetic-token-for-phase-four-fixtures"
PATH = "/internal/v1/recommendations"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", TOKEN)
    return TestClient(create_app(), headers={"X-Service-Token": TOKEN})


def validate(file, schema, payload):
    ref = (CONTRACTS / file).as_uri() + "#/components/schemas/" + schema
    Draft202012Validator({"$ref": ref}, registry=REGISTRY, format_checker=FormatChecker()).validate(payload)


@pytest.mark.parametrize("case", ["success", "infeasible", "ambiguous", "contradictory", "unknown"])
def test_v2_contract_and_deterministic_fixture(client, case):
    request = {**FIXTURE["snapshot"], "text": FIXTURE[case]["text"]}
    validate("reasoning-draft.openapi.yaml", "SnapshotV2", request)
    response = client.post(PATH, json=request)
    assert response.status_code == 200
    result = response.json()
    validate("business-draft.openapi.yaml", "RecommendationsV2", result)
    assert result["outcome"] == FIXTURE[case]["outcome"]
    if case == "success":
        # Preserve the original shared fixture; Phase 6 adds factual explanations.
        expected = json.loads(json.dumps(FIXTURE[case]["response"]))
        assert result["ruleVersion"] == "en-ms-grammar-v3-dev1+symbolic-search-mamdani-v2"
        expected["ruleVersion"] = result["ruleVersion"]
        for actual_row, expected_row in zip(result["results"], expected["results"], strict=True):
            assert 1 <= len(actual_row["explanation"]) <= 500
            assert "minutes of preparation" in actual_row["explanation"]
            expected_row["explanation"] = actual_row["explanation"]
        assert result == expected
    else:
        assert result["results"] == []


def test_authentication_body_rejection_and_legacy_compatibility(client):
    fixture = FIXTURE["snapshot"]
    assert client.post(PATH, json=fixture, headers={"X-Service-Token": "wrong"}).status_code == 401
    invalid = client.post(PATH, json={**fixture, "userId": fixture["snapshotId"]})
    assert invalid.status_code == 422
    assert invalid.json() == {"detail": "Invalid snapshot"}
    legacy = {key: fixture[key] for key in ("referenceTime", "text", "recipes", "listings", "ingredients", "substitutions")}
    validate("reasoning-draft.openapi.yaml", "Snapshot", legacy)
    result = client.post(PATH, json=legacy).json()
    validate("reasoning-draft.openapi.yaml", "Result", result)
    assert result["outcome"] == "RECOMMENDED"


def test_unknown_dietary_facts_do_not_authorize_purchase(client):
    response = client.post(PATH, json={**FIXTURE["snapshot"], "text": "RM20 for two; halal"})
    assert response.json()["outcome"] == "NEEDS_CLARIFICATION"
    assert response.json()["results"] == []


def test_legacy_incomplete_returns_legacy_clarification(client):
    fixture = FIXTURE["snapshot"]
    request = {key: fixture[key] for key in ("referenceTime", "text", "recipes", "listings", "ingredients", "substitutions")}
    response = client.post(PATH, json={**request, "text": "RM20 for two; plan for three days"})
    assert response.json()["outcome"] == "NEEDS_CLARIFICATION"


def test_shared_error_fixtures():
    for value in FIXTURE["problems"].values():
        validate("business-draft.openapi.yaml", "Problem", value)


def test_symbolic_allergen_vocabulary_matches_the_planning_contract():
    document = yaml.safe_load((CONTRACTS / "planning-adaptation-draft.openapi.yaml").read_text(encoding="utf-8"))
    assert ALLERGEN_CODES == set(document["components"]["schemas"]["AllergyCode"]["enum"])


def test_camera_gate_refuses_upload_before_reading_body(client):
    def unread_body():
        pytest.fail("Disabled recognition must not consume image bytes")
        yield b""

    camera = "/internal/v1/ingredient-recognitions"
    denied = client.post(camera, content=unread_body(), headers={"X-Service-Token": "wrong"})
    assert denied.status_code == 401
    response = client.post(camera, content=unread_body(), headers={"Content-Type": "image/jpeg"})
    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == FIXTURE["problems"]["cameraDisabled"]


def test_recommendation_wire_limit(client):
    response = client.post(PATH, content=b" " * (8 * 1024 * 1024 + 1))
    assert response.status_code == 413


def test_workflow_separates_clarification_from_recommendation():
    payload = FIXTURE["snapshot"]
    answered, path = run_workflow(RecommendationCommand(RecommendationSnapshot.model_validate(payload)))
    assert answered.outcome == "RECOMMENDED" and path == ("interpret", "recommend")
    clarification, path = run_workflow(RecommendationCommand(
        RecommendationSnapshot.model_validate(payload | {"text": "Dinner for two"})))
    assert clarification.outcome == "NEEDS_CLARIFICATION" and path == ("interpret", "clarify")
