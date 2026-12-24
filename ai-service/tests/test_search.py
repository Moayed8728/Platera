import itertools
import json
import random
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from uuid import UUID

import pytest

from app.knowledge import Constraints, KnowledgeGraph, SubstitutionConsent
from app.search import Limits, search_basket, validate_basket
from app.snapshot import Snapshot


def fixture():
    return json.loads((Path(__file__).parent / "fixtures/phase2_snapshot.json").read_text())


def graph_with_broccoli():
    source = fixture()
    offer = dict(source["listings"][0])
    offer.update(id="50000000-0000-4000-8000-000000000002", ingredientId=source["ingredients"][1]["id"],
                 productId="40000000-0000-4000-8000-000000000002", name="Broccoli", packageQuantity="250.000", discountedPrice="4.50")
    source["listings"].append(offer)
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    return graph, graph.derive(next(iter(graph.recipes)), 2)


@pytest.mark.parametrize("method", ["exhaustive", "greedy", "astar", "branch_and_bound"])
def test_fixture_exact_packages_price_and_balances(method):
    graph, derived = graph_with_broccoli()
    result = search_basket(graph, derived, 1350, method=method)
    assert result.outcome == "FOUND"
    assert result.cost_cents == 1350
    assert all(amount == 1 for _, amount in result.lines)
    assert [balance.leftover for balance in result.balances] == [Fraction(100), Fraction(50)]
    assert result.optimal is (method != "greedy")
    assert validate_basket(graph, derived, result, 1350)


def test_budget_and_servings_enforce_whole_packages():
    graph, derived = graph_with_broccoli()
    failed = search_basket(graph, derived, 1349)
    assert failed.outcome == "NO_FEASIBLE_BASKET"
    assert failed.budget_shortfall_cents == 1 and not failed.lines and failed.cost_cents is None
    four = graph.derive(derived.recipe, 4)
    result = search_basket(graph, four, 2700)
    assert result.cost_cents == 2700
    assert [amount for _, amount in result.lines] == [2, 2]


def test_pantry_is_used_once_and_zero_purchase_is_explicit():
    graph, derived = graph_with_broccoli()
    pantry = {(graph.resolve("chicken breast"), "G"): Fraction(300), (graph.resolve("broccoli"), "G"): Fraction(200)}
    before = dict(pantry)
    result = search_basket(graph, derived, 0, pantry=pantry)
    assert result.cost_cents == 0 and result.store is None and not result.lines
    assert all(balance.leftover == 0 for balance in result.balances)
    assert pantry == before


def test_never_combines_stores():
    graph, _ = graph_with_broccoli()
    source = graph.snapshot.model_dump(mode="json")
    source["listings"][1]["storeId"] = "20000000-0000-4000-8000-000000000002"
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    result = search_basket(graph, graph.derive(next(iter(graph.recipes)), 2), 10000)
    assert result.outcome == "NO_FEASIBLE_BASKET"


def test_greedy_can_be_more_expensive_without_false_optimality():
    source = fixture()
    source["recipes"][0]["ingredients"] = [dict(source["recipes"][0]["ingredients"][0], quantity="1.000")]
    source["listings"][0].update(packageQuantity="1000.000", discountedPrice="3.00")
    source["listings"].append(dict(source["listings"][0], id="50000000-0000-4000-8000-000000000002",
                                    productId="40000000-0000-4000-8000-000000000002",packageQuantity="2.000", discountedPrice="1.00"))
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    derived = graph.derive(next(iter(graph.recipes)), 2)
    assert search_basket(graph, derived, 1000, method="greedy").cost_cents == 300
    for method in ("exhaustive", "astar", "branch_and_bound"):
        result = search_basket(graph, derived, 1000, method=method)
        assert result.cost_cents == 100 and result.optimal


def test_limits_never_claim_infeasibility_or_optimality():
    graph, derived = graph_with_broccoli()
    result = search_basket(graph, derived, 2000, limits=Limits(maximum_states=1))
    assert result.outcome == "INCOMPLETE" and not result.complete and not result.optimal


def test_unknown_allergy_blocks_even_if_ingredient_is_known():
    graph, derived = graph_with_broccoli()
    constraints = Constraints(allergies=frozenset({"peanut"}))
    unknown = graph.derive(derived.recipe, 2, constraints)
    assert search_basket(graph, unknown, 2000, constraints).outcome == "NEEDS_CLARIFICATION"
    with pytest.raises(ValueError):
        search_basket(graph, derived, 2000, constraints)


def test_substitution_reuses_a_package_across_distinct_requirements():
    source = fixture()
    recipe = source["recipes"][0]
    recipe["ingredients"][0] = {"ingredientId": source["ingredients"][2]["id"], "quantity": "100.000", "unit": "G"}
    offer = source["listings"][0]
    offer.update(ingredientId=source["ingredients"][2]["id"], packageQuantity="400.000", availablePackages=1, discountedPrice="2.00")
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    rule = graph.snapshot.substitutions[0]
    consent = SubstitutionConsent(UUID(recipe["id"]), rule.ingredientId, rule.replacementId, rule.condition, True, True)
    constraints = Constraints(excluded=frozenset({rule.ingredientId}))
    derived = graph.derive(consent.recipe, 2, constraints, (consent,))
    result = search_basket(graph, derived, 200, constraints, consents=(consent,))
    assert result.cost_cents == 200 and result.lines[0][1] == 1
    assert result.balances[0].consumed == Fraction(300)
    assert result.balances[0].leftover == Fraction(100)
    with pytest.raises(ValueError):
        search_basket(graph, derived, 200, constraints)  # missing condition/consent cannot be forged by a result


def test_independent_audit_rejects_tampered_price_stock_and_balance():
    graph, derived = graph_with_broccoli()
    result = search_basket(graph, derived, 2000)
    for bad in (replace(result, cost_cents=1), replace(result, lines=((result.lines[0][0], 999),)),
                replace(result, balances=()), replace(result, balances=(replace(result.balances[0], purchased=Fraction(999)), *result.balances[1:]))):
        with pytest.raises(ValueError):
            validate_basket(graph, derived, bad, 2000)


def test_small_random_oracle_uses_independent_integer_enumeration():
    rng = random.Random(20261225)
    for _ in range(20):
        source = fixture()
        need = rng.randint(1, 8)
        source["recipes"][0]["ingredients"] = [dict(source["recipes"][0]["ingredients"][0], quantity=str(need))]
        offers = []
        quantities, prices, stocks = [], [], []
        for index in range(3):
            quantity, price, stock = rng.randint(1, 6), rng.randint(1, 10), rng.randint(1, 4)
            quantities.append(quantity)
            prices.append(price)
            stocks.append(stock)
            offers.append(dict(source["listings"][0], id=f"50000000-0000-4000-8000-{index + 1:012d}",
                               productId=f"40000000-0000-4000-8000-{index + 1:012d}",
                               packageQuantity=str(quantity), discountedPrice=f"{price}.00", availablePackages=stock))
        source["listings"] = offers
        graph = KnowledgeGraph(Snapshot.model_validate(source))
        derived = graph.derive(next(iter(graph.recipes)), 2)
        costs = [sum(n * p * 100 for n, p in zip(counts, prices))
                 for counts in itertools.product(*(range(stock + 1) for stock in stocks))
                 if sum(n * q for n, q in zip(counts, quantities)) >= need]
        oracle = min(costs) if costs else None
        for method in ("exhaustive", "astar", "branch_and_bound"):
            result = search_basket(graph, derived, 10000, method=method)
            assert result.cost_cents == oracle
            assert result.complete


def test_insufficient_stock_and_incompatible_units_cannot_be_bought():
    graph, _ = graph_with_broccoli()
    source = graph.snapshot.model_dump(mode="json")
    source["listings"][0]["availablePackages"] = 1
    stock_limited = KnowledgeGraph(Snapshot.model_validate(source))
    assert search_basket(stock_limited, stock_limited.derive(next(iter(graph.recipes)), 4), 10000).outcome == "NO_FEASIBLE_BASKET"
    source["listings"][0]["packageUnit"] = "ML"
    incompatible = KnowledgeGraph(Snapshot.model_validate(source))
    assert search_basket(incompatible, incompatible.derive(next(iter(graph.recipes)), 2), 10000).outcome == "NO_FEASIBLE_BASKET"


def test_unknown_mapping_does_not_become_false_infeasibility():
    source = fixture()
    source["listings"][0]["ingredientId"] = None
    graph = KnowledgeGraph(Snapshot.model_validate(source))
    assert search_basket(graph, graph.derive(next(iter(graph.recipes)), 2), 10000).outcome == "NEEDS_CLARIFICATION"
