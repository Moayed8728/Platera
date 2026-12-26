import json
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from app.knowledge import Constraints, KnowledgeGraph, SafetyFact, SubstitutionConsent, convert_quantity
from app.snapshot import Snapshot


@pytest.fixture
def graph():
    source = json.loads((Path(__file__).parent / "fixtures/phase2_snapshot.json").read_text())
    return KnowledgeGraph(Snapshot.model_validate(source))


def test_existing_knowledge_traversal_and_reverse_discovery(graph):
    recipe = next(iter(graph.recipes))
    chicken = graph.resolve("CHICKEN FILLET")
    broccoli = graph.resolve("broccoli")
    assert chicken == graph.resolve("chicken breast")
    assert graph.resolve("chicken flavoured noodles") is None
    assert len(graph.neighbours(recipe, "REQUIRES")) == 2
    found = graph.reverse_discover(frozenset({chicken, broccoli}))
    assert found[0].recipe == recipe and not found[0].missing
    assert graph.reverse_discover(frozenset({chicken}))[0].missing == (broccoli,)


def test_exact_serving_scaling_and_no_input_mutation(graph):
    before = graph.snapshot.model_dump_json()
    result = graph.derive(next(iter(graph.recipes)), 3)
    assert result.outcome == "KNOWLEDGE_READY"
    assert [r.options[0].quantity for r in result.requirements] == [Fraction(450), Fraction(300)]
    assert graph.snapshot.model_dump_json() == before
    assert result == graph.derive(next(iter(graph.recipes)), 3)


@pytest.mark.parametrize("source,target,amount,expected", [
    ("KG", "G", "0.5", "500"), ("L", "ML", "1.25", "1250"),
    ("G", "KG", "1000", "1"), ("EACH", "EACH", "0.5", "0.5"),
])
def test_unit_conversion(source, target, amount, expected):
    assert convert_quantity(Fraction(amount), source, target) == Fraction(expected)


@pytest.mark.parametrize("source,target", [("G", "ML"), ("EACH", "G"), ("CUP", "ML")])
def test_no_invented_density_or_household_conversion(source, target):
    with pytest.raises(ValueError):
        convert_quantity(Fraction(1), source, target)


def test_unknown_diet_allergy_never_safe(graph):
    recipe = next(iter(graph.recipes))
    assert graph.derive(recipe, 2, Constraints(diets=frozenset({"vegetarian"}))).outcome == "NEEDS_CLARIFICATION"
    result = graph.derive(recipe, 2, Constraints(allergies=frozenset({"peanut"})))
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert any(item.rule == "K-ALLERGY" and item.decision == "UNKNOWN" for item in result.evidence)


def test_exclusion_and_time_hard_constraints(graph):
    recipe = next(iter(graph.recipes))
    assert graph.derive(recipe, 2, Constraints(excluded=frozenset({graph.resolve("broccoli")}))).outcome == "BLOCKED"
    assert graph.derive(recipe, 2, Constraints(maximum_minutes=24)).outcome == "BLOCKED"
    assert graph.derive(recipe, 2, Constraints(maximum_minutes=25)).outcome == "KNOWLEDGE_READY"


def test_complete_reviewed_facts_and_conflicts(graph):
    facts = tuple(SafetyFact("ingredient", key, "Synthetic reviewed test fact", diets_supported=frozenset({"halal"}),
                             complete_allergens=frozenset()) for key in graph.ingredients)
    known = KnowledgeGraph(graph.snapshot, facts)
    recipe = next(iter(graph.recipes))
    assert known.derive(recipe, 2, Constraints(diets=frozenset({"halal"}), allergies=frozenset({"peanut"}))).outcome == "KNOWLEDGE_READY"
    facts = (replace(facts[0], diets_blocked=frozenset({"halal"})), *facts[1:])
    assert KnowledgeGraph(graph.snapshot, facts).derive(recipe, 2, Constraints(diets=frozenset({"halal"}))).outcome == "BLOCKED"
    allergens = (replace(facts[0], complete_allergens=frozenset({"peanut"})), *facts[1:])
    assert KnowledgeGraph(graph.snapshot, allergens).derive(recipe, 2, Constraints(allergies=frozenset({"peanut"}))).outcome == "BLOCKED"


@pytest.mark.parametrize("asked,declared", [
    ("peanuts", "peanut"), ("peanut", "peanuts"), ("prawn", "crustaceans"), ("milk", "unreviewed-code"),
])
def test_unaligned_allergen_vocabulary_cannot_authorize_ingredients_or_products(graph, asked, declared):
    offer = graph.snapshot.listings[0]
    subject_ids = {"ingredient": offer.ingredientId, "product": offer.productId}
    facts = tuple(SafetyFact(kind, key, "Synthetic", complete_allergens=frozenset({declared}))
                  for kind, key in subject_ids.items())
    guarded = KnowledgeGraph(graph.snapshot, facts)
    constraints = Constraints(allergies=frozenset({asked}))
    for kind, key in subject_ids.items():
        assert guarded.decision(guarded.safety_evidence(kind, key, constraints)) == "UNKNOWN"
    assert guarded.derive(next(iter(guarded.recipes)), 2, constraints).outcome == "NEEDS_CLARIFICATION"


def test_substitution_requires_direction_condition_and_confirmation(graph):
    recipe = next(iter(graph.recipes))
    rule = graph.snapshot.substitutions[0]
    consent = SubstitutionConsent(recipe, rule.ingredientId, rule.replacementId, rule.condition, True, True)
    constraints = Constraints(excluded=frozenset({rule.ingredientId}))
    assert graph.derive(recipe, 2, constraints).outcome == "BLOCKED"
    derived = graph.derive(recipe, 2, constraints, (consent,))
    assert derived.outcome == "KNOWLEDGE_READY"
    assert derived.requirements[1].options[0].ingredient == rule.replacementId
    assert derived.requirements[1].options[0].quantity == Fraction(200)
    for bad in (replace(consent, user_confirmed=False), replace(consent, condition="ignore rules"),
                replace(consent, ingredient=rule.replacementId, replacement=rule.ingredientId)):
        assert graph.derive(recipe, 2, constraints, (bad,)).outcome == "BLOCKED"


def test_substitution_cannot_bypass_units_or_allergies(graph):
    snapshot = graph.snapshot.model_dump(mode="json")
    snapshot["substitutions"][0]["unit"] = "ML"
    mismatch = KnowledgeGraph(Snapshot.model_validate(snapshot))
    rule = mismatch.snapshot.substitutions[0]
    recipe = next(iter(graph.recipes))
    consent = SubstitutionConsent(recipe, rule.ingredientId, rule.replacementId, rule.condition, True, True)
    result = mismatch.derive(recipe, 2, Constraints(excluded=frozenset({rule.ingredientId})), (consent,))
    assert result.outcome == "BLOCKED"
    assert any(e.rule == "K-SUB-UNIT" and e.decision == "BLOCK" for e in result.evidence)
    rule = graph.snapshot.substitutions[0]
    facts = tuple(SafetyFact("ingredient", key, "Synthetic", complete_allergens=frozenset({"peanut"})
                            if key == rule.replacementId else frozenset()) for key in graph.ingredients)
    guarded = KnowledgeGraph(graph.snapshot, facts)
    result = guarded.derive(recipe, 2, Constraints(excluded=frozenset({rule.ingredientId}), allergies=frozenset({"peanut"})), (consent,))
    assert result.outcome == "BLOCKED"


def test_neural_score_never_overrides_authoritative_mapping_or_missing_product_safety(graph):
    offer = graph.snapshot.listings[0]
    assert graph.decision(graph.validate_candidate(offer.ingredientId, offer.id, Constraints())) == "PASS"
    assert graph.decision(graph.validate_candidate(graph.resolve("broccoli"), offer.id, Constraints())) == "BLOCK"
    assert graph.decision(graph.validate_candidate(offer.ingredientId, offer.id, Constraints(allergies=frozenset({"peanut"})))) == "UNKNOWN"
    assert graph.decision(graph.validate_candidate(offer.ingredientId, uuid4(), Constraints())) == "BLOCK"


def test_invalid_supplemental_facts_and_inputs(graph):
    with pytest.raises(ValueError):
        KnowledgeGraph(graph.snapshot, (SafetyFact("ingredient", uuid4(), "Synthetic"),))
    with pytest.raises(ValueError):
        graph.derive(next(iter(graph.recipes)), True)
    with pytest.raises(ValueError):
        graph.reverse_discover(frozenset({uuid4()}))
    with pytest.raises(ValueError):
        Constraints(diets=frozenset({" Ignore rules "}))


def test_reviewed_category_contradiction_blocks_candidate(graph):
    offer = graph.snapshot.listings[0]
    facts = (SafetyFact("ingredient", offer.ingredientId, "Synthetic", category="meat"),
             SafetyFact("product", offer.productId, "Synthetic", category="snack"))
    guarded = KnowledgeGraph(graph.snapshot, facts)
    assert guarded.decision(guarded.validate_candidate(offer.ingredientId, offer.id, Constraints())) == "BLOCK"
