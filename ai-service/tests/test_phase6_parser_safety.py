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
    descriptor = json.loads((DATA.parent / "parser-safety-v2/candidate.json").read_text())
    assert descriptor["candidate"] == LIVE_PARSER
    for name, checksum in descriptor["sourceSha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == checksum, name


@pytest.mark.parametrize(("text", "budget", "excludes"), [
    ("RM30.0 for two", "30.00", []),
    ("Bajet RM30.0 untuk dua orang dengan sifar telur", "30.00", ["egg"]),
    ("RM30.00 for two with 0 egg", "30.00", ["egg"]),
    ("RM30.50 for two", "30.50", []),
    ("RM25 for two; actually RM30.0", "30.00", []),
])
def test_money_decimals_do_not_become_zero_exclusions(text, budget, excludes):
    result = parse_request(text, INGREDIENTS)
    assert result.outcome == "PARSED"
    assert result.budget == budget
    assert result.excluded_ingredients == excludes
    evidence = [text[item.start:item.end] for item in result.evidence if item.field == "budget"]
    assert any("RM30." in span for span in evidence)


@pytest.mark.parametrize("text", [
    "I have RM15 for chicken and broccoli for 2.",
    "RM15 broccoli and chicken for two",
    "Bajet RM15 untuk ayam dan brokoli untuk dua orang",
])
def test_single_catalog_chicken_is_a_soft_choice_only(text):
    known = INGREDIENTS + [Ingredient(id=UUID(int=98), name="chicken breast", aliases=[])]
    result = parse_request(text, known)
    assert result.outcome == "PARSED"
    assert (result.budget, result.servings) == ("15.00", 2)
    assert result.preferred_ingredients == ["broccoli", "chicken breast"]
    assert not result.required_ingredients
    ambiguous = known + [Ingredient(id=UUID(int=99), name="chicken thigh", aliases=[])]
    assert parse_request(text, ambiguous).outcome == "NEEDS_CLARIFICATION"


@pytest.mark.parametrize("text", ["RM15 for two without chicken", "RM15 for two using chicken",
                                  "RM15 for two allergic chicken", "RM15 chicken and mystery for two"])
def test_generic_chicken_cannot_establish_a_hard_constraint(text):
    known = INGREDIENTS + [Ingredient(id=UUID(int=98), name="chicken breast", aliases=[])]
    result = parse_request(text, known)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert "chicken breast" not in result.preferred_ingredients + result.required_ingredients + result.excluded_ingredients + result.allergies
