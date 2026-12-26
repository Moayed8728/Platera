import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from app.knowledge import Constraints, KnowledgeGraph
from app.ranking import INPUTS, RankCandidate, fuzzy_evaluate, membership, rank_baskets
from app.search import search_basket
from app.snapshot import Snapshot


@pytest.mark.parametrize("value,label,expected", [(0,"low",1),(0.2,"low",1),(0.5,"low",0),
    (0.2,"medium",0),(0.5,"medium",1),(0.8,"medium",0),(0.5,"high",0),(0.8,"high",1),(1,"high",1)])
def test_membership_boundaries(value, label, expected):
    assert membership(value,label) == pytest.approx(expected)


def test_overlap_rule_firing_aggregation_and_centroid():
    assert membership(0.35,"low") > 0 and membership(0.35,"medium") > 0
    low = fuzzy_evaluate(dict.fromkeys(INPUTS,0.0))
    neutral = fuzzy_evaluate(dict.fromkeys(INPUTS,0.5))
    high = fuzzy_evaluate(dict.fromkeys(INPUTS,1.0))
    assert low.score < neutral.score < high.score
    assert neutral.score == pytest.approx(50)
    assert high.fired_rules and high.memberships
    assert high.weighted_score == pytest.approx(100)
    conflict = fuzzy_evaluate(dict.fromkeys(INPUTS,1.0) | {"affordability":0.0})
    assert 0 < conflict.score < high.score
    assert conflict == fuzzy_evaluate(dict.fromkeys(INPUTS,1.0) | {"affordability":0.0})


@pytest.mark.parametrize("value", [-1,2,float("nan"),float("inf"),True])
def test_invalid_inputs_rejected(value):
    with pytest.raises(ValueError): fuzzy_evaluate(dict.fromkeys(INPUTS,value))


def test_every_membership_grid_combination_has_finite_defuzzification():
    import itertools
    for values in itertools.product((0.0,0.5,1.0), repeat=6):
        result = fuzzy_evaluate(dict(zip(INPUTS, values, strict=True)))
        assert 0 <= result.score <= 100


def candidate():
    source = json.loads((Path(__file__).parent / "fixtures/phase2_snapshot.json").read_text())
    source["recipes"][0]["ingredients"] = source["recipes"][0]["ingredients"][:1]
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    derived = graph.derive(next(iter(graph.recipes)),2)
    basket = search_basket(graph,derived,2000)
    return graph,RankCandidate("one",derived,basket)


def test_hard_validation_precedes_fuzzy_scoring_and_ties_are_stable():
    graph, item = candidate()
    ranked = rank_baskets(graph,(replace(item,identifier="z"),replace(item,identifier="a")),2000)
    assert [row.identifier for row in ranked.accepted] == ["a","z"]
    assert all(0 <= row.evaluation.score <= 100 for row in ranked.accepted)
    assert rank_baskets(graph,(item,),800).accepted == ()  # budget cannot be ranked away
    assert rank_baskets(graph,(item,),2000,Constraints(allergies=frozenset({"peanut"}))).accepted == ()
    assert rank_baskets(graph,(item,),2000,Constraints(excluded=frozenset({graph.resolve("chicken breast")}))).accepted == ()
    assert rank_baskets(graph,(item,),2000,Constraints(maximum_minutes=1)).accepted == ()


def test_affordability_breaks_fuzzy_tie_without_pantry():
    graph, candidate_item = candidate()
    source = graph.snapshot.model_dump(mode="json")
    original = source["listings"][0] | {"discountedPrice": "29.50"}
    cheaper = original | {"id": str(uuid4()), "storeId": str(uuid4()), "discountedPrice": "13.50"}
    higher_graph = KnowledgeGraph(Snapshot.model_validate(source | {"listings": [original]}))
    lower_graph = KnowledgeGraph(Snapshot.model_validate(source | {"listings": [cheaper]}))
    combined = KnowledgeGraph(Snapshot.model_validate(source | {"listings": [original, cheaper]}))
    derived = candidate_item.derivation
    expensive = RankCandidate("a-expensive", derived, search_basket(higher_graph, derived, 4000))
    affordable = RankCandidate("z-affordable", derived, search_basket(lower_graph, derived, 4000))

    ranked = rank_baskets(combined, (expensive, affordable), 4000)

    assert [row.identifier for row in ranked.accepted] == ["z-affordable", "a-expensive"]
    assert ranked.accepted[0].evaluation.score == ranked.accepted[1].evaluation.score


def test_tampered_basket_never_enters_ranker():
    graph,item=candidate()
    invalid=replace(item,basket=replace(item.basket,cost_cents=1))
    result=rank_baskets(graph,(invalid,),2000)
    assert not result.accepted and result.rejected


def test_missing_preference_is_neutral_not_fabricated():
    graph,item=candidate()
    result=rank_baskets(graph,(item,),2000)
    assert dict(result.accepted[0].features)["preferences"] == 0.5
