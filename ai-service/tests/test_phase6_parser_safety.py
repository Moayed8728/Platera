import hashlib
import json
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.parser_selection import LIVE_PARSER, parse_request
from app.snapshot import Ingredient

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs/evaluation/phase6/parser-safety-v1"
FIXTURE = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
INGREDIENTS = [Ingredient(id=UUID(int=i), name=name, aliases=[])
               for i, name in enumerate(FIXTURE["ingredients"], 1)]
FIELDS = ("budget", "servings", "preferred_ingredients", "required_ingredients", "excluded_ingredients",
          "dietary_requirements", "allergies", "preparation_minutes", "planning_days", "pantry")


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=[case["id"] for case in FIXTURE["cases"]])
def test_exposed_and_synthetic_safety_controls(case):
    result = parse_request(case["text"], INGREDIENTS, candidate=LIVE_PARSER)
    assert not set(case["neverPrefer"]).intersection(result.preferred_ingredients)
    actual = result.model_dump()
    expected = case["expected"]
    assert actual["outcome"] == expected["outcome"]
    for field in FIELDS:
        assert (actual[field] or None) == (expected.get(field) or None), field
    for observation in result.evidence + result.unresolved_mentions:
        assert 0 <= observation.start < observation.end <= len(case["text"])


def test_disclosed_allergy_reaches_live_python_as_a_hard_fact(monkeypatch):
    secret = "synthetic-token-only-for-parser-safety-test"
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", secret)
    fixture = json.loads((ROOT / "docs/contracts/fixtures/phase4-recommendations.json").read_text())
    body = fixture["snapshot"] | {"text": "RM30 for two; allergic broccoli"}
    response = TestClient(create_app()).post("/internal/v1/recommendations", json=body,
                                            headers={"X-Service-Token": secret})
    assert response.status_code == 200
    result = response.json()
    assert result["ruleVersion"].startswith(LIVE_PARSER + "+")
    assert result["parsed"]["allergyStatement"] == "REPORTED"
    assert result["parsed"]["preferredIngredientIds"] == []
    assert result["results"] == []


def test_candidate_descriptor_matches_runtime_and_frozen_sources():
    descriptor = json.loads((DATA / "candidate.json").read_text())
    assert descriptor["candidate"] == LIVE_PARSER
    for name, checksum in descriptor["sourceSha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == checksum, name
