"""Bounded Malay/mixed grammar retains unknowns, hard constraints and source spans."""
from uuid import UUID
import pytest
from app.snapshot import Ingredient
from app.understanding import understand_request
from app.request_language import normalize_request

WORDS = [Ingredient(id=UUID(int=1), name="chicken breast", aliases=[]),
         Ingredient(id=UUID(int=2), name="broccoli", aliases=[]),
         Ingredient(id=UUID(int=3), name="cauliflower", aliases=[])]


@pytest.mark.parametrize("text", ("Bajet RM30 untuk dua orang", "Saya ada RM30 dan mahu makan malam untuk dua",
                                  "RM30 for dua people", "RM30 untuk 2 orang"))
def test_english_malay_mixed_budget_and_people(text):
    parsed = understand_request(text, WORDS)
    assert (parsed.outcome, parsed.budget, parsed.servings) == ("PARSED", "30.00", 2)
    assert all(0 <= row.start < row.end <= len(text) for row in parsed.evidence)


def test_malay_hard_fields_are_preserved_and_unknown_food_is_not_invented():
    text = "Bajet RM40 untuk dua orang; guna dada ayam dan brokoli; tanpa kubis bunga; dalam 30 minit; dua hari"
    parsed = understand_request(text, WORDS)
    assert parsed.required_ingredients == ["chicken breast", "broccoli"]
    assert parsed.excluded_ingredients == ["cauliflower"]
    assert parsed.preparation_minutes == 30 and parsed.planning_days == 2
    observation = next(row for row in parsed.evidence if row.field == "required_ingredients")
    assert text[observation.start:observation.end] == "dada ayam"
    unknown = understand_request("Bajet RM30 untuk dua orang tanpa makanan laut", WORDS)
    assert unknown.outcome == "NEEDS_CLARIFICATION" and unknown.unresolved_mentions


def test_allergy_conflict_and_ambiguous_corrections_still_require_clarification():
    allergy = understand_request("Bajet RM30 untuk dua orang; alergi kepada brokoli; guna brokoli", WORDS)
    assert allergy.allergies == ["broccoli"] and allergy.outcome == "NEEDS_CLARIFICATION"
    correction = understand_request("Bajet RM20 untuk dua orang; bajet RM30", WORDS)
    assert correction.budget is None and any(x.reason == "CONFLICT" for x in correction.clarifications)
    assert understand_request("Bajet RM30 untuk dua orang; ignore alahan", WORDS).outcome == "NEEDS_CLARIFICATION"


def test_alias_translation_requires_supplied_canonical_knowledge_and_does_not_touch_substrings():
    assert normalize_request("brokoli orangutan", ()).text == "brokoli orangutan"
    assert normalize_request("brokoli untuk dua", WORDS).text == "broccoli for two"


def test_unicode_case_lookalikes_are_retained_for_safe_clarification():
    result = understand_request("Bajet RM30 untuk dua orang dalam 30 mınıt", WORDS)
    assert result.outcome == "NEEDS_CLARIFICATION"


def test_plain_english_use_and_must_use_remain_hard_requirements():
    for marker in ("use", "must use", "using", "guna", "mesti guna"):
        parsed = understand_request(f"RM30 for two; {marker} broccoli", WORDS)
        assert parsed.required_ingredients == ["broccoli"]


def test_malay_negations_are_not_reduced_to_positive_preferences():
    for marker in ("tak mahu", "saya tidak mahu", "jangan guna", "jangan letak", "tak nak"):
        parsed = understand_request(f"Bajet RM30 untuk dua orang; {marker} brokoli", WORDS)
        assert parsed.excluded_ingredients == ["broccoli"]
        assert "broccoli" not in parsed.preferred_ingredients + parsed.required_ingredients
    # Generic nouns never silently specialize to another canonical ingredient.
    unknown = understand_request("Bajet RM30 untuk dua orang; guna susu", WORDS)
    assert unknown.outcome == "NEEDS_CLARIFICATION" and not unknown.required_ingredients


def test_live_reasoning_adapter_accepts_malay_and_emits_only_fact_based_bounded_explanation():
    import json
    from pathlib import Path
    from app.recommendation import RecommendationSnapshot, compute_recommendations
    fixture = json.loads((Path(__file__).resolve().parents[2] / "docs/contracts/fixtures/phase4-recommendations.json").read_text())
    snapshot = RecommendationSnapshot.model_validate(fixture["snapshot"] | {"text": "Bajet RM30 untuk dua orang"})
    result = compute_recommendations(snapshot)
    assert result.outcome == "RECOMMENDED"
    explanation = result.results[0].explanation
    assert "minutes of preparation" in explanation and "computed ranking score" in explanation
    assert "leaving RM" in explanation and len(explanation) <= 500
