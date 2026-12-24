"""Standalone component compatibility on explicit synthetic snapshots, not live API integration."""

import json
from pathlib import Path

import pytest

from app.knowledge import Constraints,KnowledgeGraph,SubstitutionConsent
from app.matching import NeuralMatcher
from app.ranking import RankCandidate,rank_baskets
from app.search import search_basket
from app.snapshot import Snapshot
from app.understanding import understand_request


def graph():
    source=json.loads((Path(__file__).parent/"fixtures/phase2_snapshot.json").read_text())
    source["listings"].append(dict(source["listings"][0],id="50000000-0000-4000-8000-000000000002",
        productId="40000000-0000-4000-8000-000000000002",ingredientId=source["ingredients"][1]["id"],
        packageQuantity="250.000",discountedPrice="4.50",name="Synthetic broccoli offer"))
    return KnowledgeGraph(Snapshot.model_validate(source))


def test_real_saved_model_and_canonical_rules_search_rank_are_compatible():
    knowledge=graph()
    parsed=understand_request("RM18 for two; must include broccoli; prefer chicken fillet",knowledge.snapshot.ingredients)
    assert parsed.outcome=="PARSED"
    required=frozenset(knowledge.resolve(name) for name in parsed.required_ingredients)
    constraints=Constraints(required=required)
    model_root=Path(__file__).parents[1]/"models/matching-v0.1/experiment"
    manifest=json.loads((model_root/"manifest.json").read_text())
    selected=manifest["models"][manifest["selected"]]
    model=NeuralMatcher.load(model_root/selected["json"],selected["sha256"])
    assert 0<=model.score("broccoli florets","broccoli")<=1
    offer=knowledge.snapshot.listings[1]
    assert knowledge.decision(knowledge.validate_candidate(knowledge.resolve("broccoli"),offer.id,constraints))=="PASS"
    assert knowledge.decision(knowledge.validate_candidate(knowledge.resolve("cauliflower"),offer.id,constraints))=="BLOCK"
    derived=knowledge.derive(next(iter(knowledge.recipes)),parsed.servings,constraints)
    basket=search_basket(knowledge,derived,1800,constraints)
    ranked=rank_baskets(knowledge,(RankCandidate("fixture",derived,basket),),1800,constraints,
                        preferred=frozenset({knowledge.resolve("chicken breast")}))
    assert basket.cost_cents==1350 and ranked.accepted
    assert knowledge.resolve("broccoli") in {item.ingredient for item in basket.allocations}


def test_hard_ingredient_is_not_a_soft_ranking_preference():
    knowledge=graph()
    recipe=next(iter(knowledge.recipes))
    constraints=Constraints(required=frozenset({knowledge.resolve("cauliflower")}))
    assert knowledge.derive(recipe,2,constraints).outcome=="BLOCKED"
    rule=knowledge.snapshot.substitutions[0]
    consent=SubstitutionConsent(recipe,rule.ingredientId,rule.replacementId,rule.condition,True,True)
    source=knowledge.snapshot.model_dump(mode="json")
    source["listings"].append(dict(source["listings"][1],id="50000000-0000-4000-8000-000000000003",
        productId="40000000-0000-4000-8000-000000000003",ingredientId=str(rule.replacementId),discountedPrice="5.00"))
    knowledge=KnowledgeGraph(Snapshot.model_validate(source))
    derived=knowledge.derive(recipe,2,constraints,(consent,))
    result=search_basket(knowledge,derived,2000,constraints,consents=(consent,))
    assert result.outcome=="FOUND"
    assert rule.replacementId in {item.ingredient for item in result.allocations}
    assert result.cost_cents==1400  # cheaper broccoli cannot satisfy a mandatory cauliflower request


def test_unknown_allergen_stops_before_any_recommendation_path():
    knowledge=graph()
    parsed=understand_request("RM18 for two; allergic to peanuts",knowledge.snapshot.ingredients)
    assert parsed.outcome=="NEEDS_CLARIFICATION" and parsed.allergy_statement=="UNRESOLVED"
    assert parsed.unresolved_mentions


def test_contradictory_product_identity_or_package_facts_are_rejected():
    knowledge=graph()
    source=knowledge.snapshot.model_dump(mode="json")
    duplicate=dict(source["listings"][0],id="50000000-0000-4000-8000-000000000099",packageQuantity="999.000")
    source["listings"].append(duplicate)
    with pytest.raises(ValueError,match="Contradictory"):
        KnowledgeGraph(Snapshot.model_validate(source))
