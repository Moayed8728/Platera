"""Real reasoning/workflow adapters using synthetic snapshots and explicit controls."""
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.recommendation import RecommendationSnapshot, compute_recommendations

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads((ROOT / "docs/contracts/fixtures/phase4-recommendations.json").read_text())


def test_previously_frozen_candidate_sources_are_unchanged():
    declaration = json.loads((ROOT / "docs/evaluation/phase6/candidate-submission-v1.json").read_text())
    for name, expected in declaration["sourceSha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == expected, name


def test_actual_workflow_returns_original_text_spans_and_all_current_constraints(monkeypatch):
    token = "synthetic-token-for-refined-language"
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", token)
    client = TestClient(create_app(), headers={"X-Service-Token": token})
    text = "Bajet RM20 untuk dua orang; guna dada ayam; tanpa kubis bunga; dalam 30 minit; sebenarnya RM30"
    request = FIXTURE["snapshot"] | {"text": text}
    response = client.post("/internal/v1/recommendations", json=request)
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "RECOMMENDED" and body["parsed"]["budget"] == "30.00"
    for observation in body["parsed"]["observations"]:
        start, end = observation["span"]
        assert 0 <= start < end <= len(text)
    assert body["results"][0]["requiresConfirmation"] is True
    assert all(len(r["explanation"]) <= 500 for r in body["results"])


def test_explicit_feedback_snapshot_is_used_without_claiming_a_trained_model():
    base = FIXTURE["snapshot"] | {"text": "RM30 for two"}
    neutral = compute_recommendations(RecommendationSnapshot.model_validate(base))
    assert "neutral defaults" in neutral.results[0].explanation
    ingredient = base["ingredients"][0]["id"]
    learned = compute_recommendations(RecommendationSnapshot.model_validate(base | {"preferences": {ingredient: 4}}))
    assert "saved ingredient feedback" in learned.results[0].explanation
    explicit = compute_recommendations(RecommendationSnapshot.model_validate(base | {"text": "RM30 for two with broccoli"}))
    assert "request preferences" in explicit.results[0].explanation
    assert explicit.parsed.preferredIngredientIds
    combined = compute_recommendations(RecommendationSnapshot.model_validate(base | {
        "text": "RM30 for two with broccoli", "preferences": {ingredient: 4}}))
    assert "request preferences and saved feedback" in combined.results[0].explanation
    # No process-global preference/memory state survives the next request.
    again = compute_recommendations(RecommendationSnapshot.model_validate(base))
    assert again.model_dump() == neutral.model_dump()
    assert all(len(row.explanation) <= 500 for row in (*neutral.results, *learned.results, *explicit.results, *combined.results))


def test_feedback_cannot_override_an_exclusion_and_text_cannot_fabricate_pantry():
    base = FIXTURE["snapshot"]
    broccoli = next(i["id"] for i in base["ingredients"] if i["name"] == "broccoli")
    rejected = compute_recommendations(RecommendationSnapshot.model_validate(base | {
        "text": "RM30 for two without broccoli", "preferences": {broccoli: 5}}))
    assert not rejected.results
    pantry = compute_recommendations(RecommendationSnapshot.model_validate(base | {
        "text": "RM30 for two; pantry contains 250 g broccoli"}))
    assert pantry.outcome == "NEEDS_CLARIFICATION" and "CONFIRM_PANTRY_QUANTITIES" in pantry.clarifications
