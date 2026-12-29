from dataclasses import replace
from datetime import timedelta
from fractions import Fraction
import json
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError
import pytest

from app.adaptation import PreferenceState, learn
from app.knowledge import Constraints, KnowledgeGraph, SafetyFact, SubstitutionConsent
from app.plan_api import PlanRequest, propose
from app.planning import PantryLot, PlanningInput, plan_meals, repair_plan, what_if
from app.ranking import RankCandidate, rank_baskets
from app.search import Limits, search_basket
from app.snapshot import Snapshot
from app.workflow import FeedbackCommand, PlanCommand, PlanningFacts, RepairCommand, WhatIfCommand, run_workflow


FIXTURE = json.loads((Path(__file__).resolve().parents[2] /
                      "docs/contracts/fixtures/phase4-recommendations.json").read_text(encoding="utf-8"))


@pytest.fixture
def scenario():
    data = dict(FIXTURE["snapshot"])
    for field in ("contractVersion", "snapshotId", "safetyFacts"):
        del data[field]
    graph = KnowledgeGraph(Snapshot.model_validate(data))
    start = graph.snapshot.referenceTime + timedelta(hours=4)
    request = PlanningInput((start, start + timedelta(days=1)), 2, 3000)
    storage = {key: start + timedelta(days=4) for key in graph.offers}
    return graph, request, storage


def changed(graph, index, **update):
    raw = graph.snapshot.model_dump(mode="json")
    if update:
        raw["listings"][index].update(update)
    else:
        raw["listings"].pop(index)
    return KnowledgeGraph(Snapshot.model_validate(raw))


def eligible(graph, storage):
    return {key: until for key, until in storage.items() if key in graph.offers}


def test_workflow_routes_plan_repair_and_what_if_through_existing_algorithms(scenario):
    graph, request, storage = scenario
    facts = PlanningFacts(graph, (), storage)
    result, trace = run_workflow(PlanCommand(facts, request))
    assert trace == ("plan",)
    assert result.plan.basket.cost_cents == 2700
    repaired, trace = run_workflow(RepairCommand(facts, result.plan, budget_cents=100))
    assert trace == ("repair",)
    assert repaired.proposed.plan is None
    alternative, trace = run_workflow(WhatIfCommand(facts, request, servings=1))
    assert trace == ("what_if",)
    assert alternative.proposed.plan.basket.cost_cents == 1350
    assert result.plan.request.servings == 2


def test_workflow_refuses_multiple_simultaneous_what_if_changes(scenario):
    graph, request, storage = scenario
    with pytest.raises(ValueError, match="exactly one"):
        run_workflow(WhatIfCommand(PlanningFacts(graph, (), storage), request, budget_cents=2500, servings=1))


def test_feedback_workflow_requires_consent_and_reuses_the_bounded_policy(scenario):
    graph, _, _ = scenario
    known = frozenset(graph.ingredients)
    selected = frozenset({next(iter(known))})
    command = FeedbackCommand(PreferenceState(), "ACCEPT", selected, known, True)
    learned, trace = run_workflow(command)
    assert trace == ("feedback",)
    assert learned == learn(command.state, "ACCEPT", selected, known, consent=True)
    with pytest.raises(ValueError, match="Explicit consent"):
        run_workflow(replace(command, consent=False))


@pytest.mark.parametrize("days, total, broccoli_count", [(2, 2700, 2), (3, 4050, 3)])
def test_single_basket_conserves_lots_packages_and_leftovers(scenario, days, total, broccoli_count):
    graph, request, storage = scenario
    request = replace(request, times=tuple(request.times[0] + timedelta(days=n) for n in range(days)),
                      budget_cents=total)
    result = plan_meals(graph, request, (), storage)
    assert result.outcome == "FEASIBLE" and result.minimum_cost_proven
    plan = result.plan
    assert len(plan.meals) == days and all(len(meal.requirements) == 2 for meal in plan.meals)
    assert plan.basket.cost_cents == total
    broccoli = graph.snapshot.listings[1]
    assert dict(plan.basket.lines)[broccoli.id] == broccoli_count
    for listing, count in plan.basket.lines:
        consumed = sum(use.quantity for meal in plan.meals for use in meal.sources if use.source == listing)
        unused = sum(use.quantity for use in plan.unused if use.source == listing)
        assert consumed + unused == Fraction(graph.offers[listing].packageQuantity) * count


def test_partial_pantry_used_once_and_unknown_expiry_excluded(scenario):
    graph, request, storage = scenario
    offer = graph.snapshot.listings[0]
    expiration = request.times[-1] + timedelta(days=1)
    lot = PantryLot(UUID(int=99), offer.ingredientId, "G", Fraction(250), expiration, expiration)
    result = plan_meals(graph, request, (lot,), storage)
    assert result.plan.basket.cost_cents == 1800
    uses = [use.quantity for meal in result.plan.meals for use in meal.sources if use.source == lot.id]
    assert sum(uses) == 250
    unknown = plan_meals(graph, request, (replace(lot, expires_at=None),), storage)
    assert unknown.plan.basket.cost_cents == 2700
    assert not any(use.kind == "PANTRY" for meal in unknown.plan.meals for use in meal.sources)
    comparison = what_if(graph, request, (lot,), storage, include_pantry=True)
    assert comparison.original.plan.basket.cost_cents == 2700
    assert comparison.proposed.plan.basket.cost_cents == 1800


def test_plan_distinguishes_infeasible_unknown_and_search_cap(scenario):
    graph, request, storage = scenario
    assert plan_meals(graph, replace(request, budget_cents=1), (), storage).outcome == "INFEASIBLE"
    assert plan_meals(graph, request, (), {}).outcome == "NEEDS_CLARIFICATION"
    assert plan_meals(graph, request, (), storage, limits=Limits(maximum_states=1)).outcome == "INCOMPLETE"


def test_exhausted_diagnostic_does_not_erase_affordable_infeasibility(scenario, monkeypatch):
    import app.planning as planning
    graph, request, storage = scenario
    real = planning.search_schedule

    def capped_diagnostic(graph, schedule, budget, *args):
        result = real(graph, schedule, budget, *args)
        if budget == 999999999999:
            return replace(result, complete=False, optimal=False, cost_cents=None)
        return result

    monkeypatch.setattr(planning, 'search_schedule', capped_diagnostic)
    result = plan_meals(graph, replace(request, budget_cents=1), (), storage)
    assert result.outcome == 'INFEASIBLE' and result.complete
    assert result.minimum_feasible_cents is None
    assert 'MINIMUM_UNPROVEN' in result.reasons


def test_schedule_search_uses_remaining_resources_after_64_schedules(scenario):
    graph, request, storage = scenario
    raw = graph.snapshot.model_dump(mode="json")
    recipe = raw["recipes"][0]
    # Duplicate recipes create 120 three-day schedules with the same small basket.
    raw["recipes"] = [dict(recipe, id=str(UUID(int=900 + index))) for index in range(8)]
    graph = KnowledgeGraph(Snapshot.model_validate(raw))
    request = replace(request, times=(*request.times, request.times[0] + timedelta(days=2)),
                      budget_cents=10000)
    answer = plan_meals(graph, request, (), storage, limits=Limits(maximum_seconds=10))
    assert answer.outcome == "FEASIBLE"
    assert answer.complete and answer.minimum_cost_proven
    capped = plan_meals(graph, request, (), storage, limits=Limits(maximum_states=1))
    assert capped.outcome == "INCOMPLETE"
    assert not capped.complete and not capped.minimum_cost_proven
    assert capped.reasons == ("SEARCH_LIMIT",)
    assert capped.minimum_feasible_cents is None


def test_budget_is_proven_despite_unrelated_unverified_pantry(scenario):
    graph, request, storage = scenario
    chicken = graph.snapshot.listings[0]
    unverified = PantryLot(UUID(int=99), chicken.ingredientId, "ML", Fraction(250), None, None)
    result = plan_meals(graph, replace(request, budget_cents=100), (unverified,), storage)
    assert (result.outcome, result.reasons, result.minimum_feasible_cents) == (
        "INFEASIBLE", ("BUDGET_EXCEEDED",), 2700)
    saved = plan_meals(graph, request, (), storage).plan
    assert repair_plan(graph, saved, (), storage, budget_cents=100).proposed.minimum_feasible_cents == 2700
    assert what_if(graph, request, (), storage, budget_cents=100).proposed.minimum_feasible_cents == 2700


def test_causal_storage_missing_ingredient_and_combined_stock(scenario):
    graph, request, storage = scenario
    broccoli = graph.snapshot.listings[1]
    missing = changed(graph, 1)
    result = plan_meals(missing, request, (), eligible(missing, storage))
    assert result.reasons == ("INGREDIENT_UNAVAILABLE",)
    short = changed(graph, 1, availablePackages=1)
    result = plan_meals(short, request, (), storage)
    assert result.reasons == ("INSUFFICIENT_STOCK",)
    del storage[broccoli.id]
    first = graph.snapshot.listings[0]
    combined = changed(graph, 0, availablePackages=1)
    result = plan_meals(combined, replace(request, budget_cents=100), (), storage)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert result.reasons == ("INSUFFICIENT_STOCK", "STORAGE_UNVERIFIED")
    assert result.minimum_feasible_cents is None and first.id in storage


def test_unknown_allergen_and_diet_are_not_budget_claims(scenario):
    graph, request, storage = scenario
    restricted = replace(request, budget_cents=100, constraints=Constraints(
        allergies=frozenset({"egg"}), diets=frozenset({"halal"})))
    result = plan_meals(graph, restricted, (), storage)
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert set(result.reasons) == {"ALLERGEN_UNVERIFIED", "DIET_UNVERIFIED"}
    assert result.minimum_feasible_cents is None


def test_budget_diagnostics_do_not_spend_the_affordable_search_allowance(scenario, monkeypatch):
    from app import planning

    graph, request, storage = scenario
    raw = graph.snapshot.model_dump(mode="json")
    original = raw["recipes"][0]
    raw["recipes"].append(dict(original, id=str(UUID(int=2**128 - 1)), name="Broccoli only",
                               ingredients=original["ingredients"][1:]))
    graph = KnowledgeGraph(Snapshot.model_validate(raw))
    calls = []
    search = planning.search_schedule

    def record(graph, schedule, budget_cents, *args):
        calls.append(budget_cents)
        return search(graph, schedule, budget_cents, *args)

    monkeypatch.setattr(planning, "search_schedule", record)
    result = plan_meals(graph, replace(request, budget_cents=900), (), storage)
    assert result.plan.basket.cost_cents == 900
    assert len(calls) == 3
    assert set(calls) == {900}


def test_unverified_product_that_could_close_same_store_gap_is_explained(scenario):
    graph, request, storage = scenario
    raw = graph.snapshot.model_dump(mode="json")
    chicken, broccoli = raw["listings"]
    broccoli["storeId"] = str(UUID(int=42))
    unknown_id = UUID(int=43)
    raw["listings"].append(dict(chicken, id=str(unknown_id), productId=str(UUID(int=44)), storeId=broccoli["storeId"]))
    facts = [SafetyFact("ingredient", ingredient, "Reviewed fixture", complete_allergens=frozenset())
             for ingredient in graph.ingredients]
    facts += [SafetyFact("product", offer.productId, "Reviewed fixture", complete_allergens=frozenset())
              for offer in graph.offers.values()]
    graph = KnowledgeGraph(Snapshot.model_validate(raw), facts)
    restricted = replace(request, constraints=Constraints(allergies=frozenset({"egg"})))
    result = plan_meals(graph, restricted, (), storage | {unknown_id: storage[next(iter(storage))]})
    assert result.outcome == "NEEDS_CLARIFICATION"
    assert result.reasons == ("ALLERGEN_UNVERIFIED",)
    assert result.plan is None and result.minimum_feasible_cents is None


def test_combined_quantity_can_share_a_package_between_meals(scenario):
    graph, request, storage = scenario
    graph = changed(graph, 1, packageQuantity="450.000", availablePackages=1)
    result = plan_meals(graph, request, (), storage)
    offer = graph.snapshot.listings[1]
    assert dict(result.plan.basket.lines)[offer.id] == 1
    assert sum(any(use.source == offer.id for use in meal.sources) for meal in result.plan.meals) == 2


def test_plan_search_combines_distinct_recipes_when_stock_cannot_support_repeats(scenario):
    graph, request, storage = scenario
    raw = graph.snapshot.model_dump(mode="json")
    recipe = raw["recipes"][0]
    chicken, broccoli = recipe["ingredients"]
    raw["recipes"] = [dict(recipe, ingredients=[chicken]), dict(
        recipe, id=str(UUID(int=42)), name="Synthetic alternate", ingredients=[broccoli])]
    for offer in raw["listings"]:
        offer["availablePackages"] = 1
    graph = KnowledgeGraph(Snapshot.model_validate(raw))
    result = plan_meals(graph, request, (), storage)
    assert result.outcome == "FEASIBLE"
    assert {meal.recipe for meal in result.plan.meals} == graph.recipes.keys()
    assert result.plan.basket.cost_cents == 1350


def test_repair_tracks_price_stock_expiry_and_budget_without_mutating_original(scenario):
    graph, request, storage = scenario
    original = plan_meals(graph, request, (), storage).plan
    graph = changed(graph, 0, discountedPrice="10.00")
    repair = repair_plan(graph, original, (), storage)
    assert repair.problems == ("PRICE_CHANGED",)
    assert repair.cost_delta_cents == 200 and not repair.package_changes
    reduced = repair_plan(graph, original, (), storage, budget_cents=100)
    assert reduced.proposed.plan is None and "BUDGET_EXCEEDED" in reduced.problems
    depleted = changed(graph, 0, availablePackages=1)
    unavailable = repair_plan(depleted, original, (), storage)
    assert unavailable.proposed.plan is None and "OFFER_OR_STOCK_CHANGED" in unavailable.problems
    expiring = changed(graph, 0, expiresAt=(request.times[0] + timedelta(hours=1)).isoformat())
    stale = repair_plan(expiring, original, (), storage)
    assert stale.proposed.plan is None and "EXPIRY_OR_STORAGE_CHANGED" in stale.problems
    assert original.basket.cost_cents == 2700


def test_repair_replaces_unavailable_listing_and_preserves_unchanged_line(scenario):
    graph, request, storage = scenario
    original = plan_meals(graph, request, (), storage).plan
    raw = graph.snapshot.model_dump(mode="json")
    unavailable = raw["listings"].pop(0)
    replacement = UUID(int=44)
    raw["listings"].append(dict(unavailable, id=str(replacement), discountedPrice="10.00"))
    updated = KnowledgeGraph(Snapshot.model_validate(raw))
    storage = eligible(updated, storage) | {replacement: storage[UUID(unavailable["id"])]}
    repair = repair_plan(updated, original, (), storage)
    assert repair.problems == ("OFFER_UNAVAILABLE",)
    assert set(repair.package_changes) == {(UUID(unavailable["id"]), 2, 0), (replacement, 0, 2)}
    assert repair.changed_days == () and repair.cost_delta_cents == 200


def test_repair_changes_only_quantities_needed_after_pantry_loss(scenario):
    graph, request, storage = scenario
    offer = graph.snapshot.listings[0]
    expiry = request.times[-1] + timedelta(days=1)
    lot = PantryLot(UUID(int=99), offer.ingredientId, "G", Fraction(250), expiry, expiry)
    original = plan_meals(graph, request, (lot,), storage).plan
    repaired = repair_plan(graph, original, (), storage)
    assert repaired.problems == ("PANTRY_ALLOCATION_CHANGED",)
    assert repaired.package_changes == ((offer.id, 1, 2),)
    assert repaired.changed_days == () and repaired.cost_delta_cents == 900


def test_budget_and_servings_what_ifs_and_proven_small_minimum(scenario):
    graph, request, storage = scenario
    request = replace(request, budget_cents=2000)
    alternative = what_if(graph, request, (), storage, minimum_budget=True)
    assert alternative.original.outcome == "INFEASIBLE"
    assert alternative.proposed.plan.request.budget_cents == 2700
    assert alternative.extra_cost_cents == 700 and alternative.minimum_extra_proven
    assert what_if(graph, request, (), storage, budget_cents=2800).proposed.plan.basket.cost_cents == 2700
    assert what_if(graph, request, (), storage, servings=1).proposed.plan.basket.cost_cents == 1350
    hard = replace(request, constraints=Constraints(allergies=frozenset({"peanut"})))
    assert what_if(graph, hard, (), storage, minimum_budget=True).proposed.plan is None


def test_what_if_only_uses_confirmed_curated_substitution(scenario):
    graph, request, storage = scenario
    rule = graph.snapshot.substitutions[0]
    raw = graph.snapshot.model_dump(mode="json")
    raw["listings"][1].update(ingredientId=str(rule.replacementId))
    graph = KnowledgeGraph(Snapshot.model_validate(raw))
    request = replace(request, constraints=Constraints(required=frozenset({rule.replacementId})))
    consent = SubstitutionConsent(next(iter(graph.recipes)), rule.ingredientId, rule.replacementId,
                                  rule.condition, True, True)
    alternative = what_if(graph, request, (), storage, requested_substitution=consent)
    assert alternative.original.plan is None
    assert alternative.proposed.plan is not None
    assert any(item.method == "SUBSTITUTION" for item in alternative.proposed.plan.meals[0].requirements)
    with pytest.raises(ValueError, match="confirmation"):
        what_if(graph, request, (), storage, requested_substitution=replace(consent, user_confirmed=False))


def test_adaptation_is_bounded_and_used_only_after_feasibility(scenario):
    graph, _, _ = scenario
    recipe = next(iter(graph.recipes))
    derivation = graph.derive(recipe, 2)
    basket = search_basket(graph, derivation, 2000)
    candidate = (RankCandidate("fixture", derivation, basket),)
    ingredients = frozenset(row.ingredient for row in basket.allocations)
    known = frozenset(graph.ingredients)
    neutral = PreferenceState()
    with pytest.raises(ValueError, match="consent"):
        learn(neutral, "ACCEPT", ingredients, known, consent=False)
    positive = neutral
    for _ in range(10):
        positive = learn(positive, "ACCEPT", ingredients, known, consent=True)
    negative = learn(neutral, "REJECT", ingredients, known, consent=True)
    assert positive.fit(ingredients) == 1 and neutral.fit(ingredients) == 0.5 and negative.fit(ingredients) == 0.4
    scored = rank_baskets(graph, candidate, 2000, preferences=positive)
    assert dict(scored.accepted[0].features)["preferences"] == 1
    assert not rank_baskets(graph, candidate, 1, preferences=positive).accepted
    assert not rank_baskets(graph, candidate, 2000, Constraints(excluded=ingredients), preferences=positive).accepted


def swap_request(graph, request, storage, operation, **update):
    rule = graph.snapshot.substitutions[0]
    consent = {"recipeId": str(next(iter(graph.recipes))), "ingredientId": str(rule.ingredientId),
               "replacementId": str(rule.replacementId), "condition": rule.condition, "confirmed": True}
    return consent, {
        "snapshotId": "00000000-0000-4000-8000-000000000001", "operation": operation,
        "catalog": graph.snapshot.model_dump(mode="json"), "times": [at.isoformat() for at in request.times],
        "servings": request.servings, "budgetCents": request.budget_cents, "allergies": [], "diets": [], "pantry": [],
        "offerStorage": {str(key): at.isoformat() for key, at in storage.items()}, **update}


def with_replacement_offer(graph):
    """The second offer sells the replacement, in addition to the original ingredient's offer."""
    rule = graph.snapshot.substitutions[0]
    raw = graph.snapshot.model_dump(mode="json")
    original = next(row for row in raw["listings"] if row["ingredientId"] == str(rule.ingredientId))
    raw["listings"].append({**original, "id": "50000000-0000-4000-8000-0000000000ff",
                            "productId": "40000000-0000-4000-8000-0000000000ff",
                            "ingredientId": str(rule.replacementId), "discountedPrice": "5.50"})
    return KnowledgeGraph(Snapshot.model_validate(raw))


def test_confirmed_swap_travels_the_wire_and_repair_prefers_it(scenario):
    graph, request, _ = scenario
    graph = with_replacement_offer(graph)
    storage = {key: request.times[-1] + timedelta(days=1) for key in graph.offers}
    rule = graph.snapshot.substitutions[0]

    def used(answer):
        return {row.ingredientId for row in answer.draft.allocations if row.day}

    consent, wire = swap_request(graph, request, storage, "ALTERNATIVES")
    asked = propose(PlanRequest.model_validate({**wire, "change": {"substitution": consent}}))
    assert asked.outcome == "FEASIBLE"
    # The dearer replacement is used because the customer asked for it.
    assert rule.replacementId in used(asked) and rule.ingredientId not in used(asked)

    _, wire = swap_request(graph, request, storage, "REPAIR", consents=[consent],
                           previous=asked.draft.model_dump(mode="json"))
    assert rule.replacementId in used(propose(PlanRequest.model_validate(wire)))
    # Without the replacement on sale the original is proposed again; without consent it is the only choice.
    gone = {**wire, "catalog": {**wire["catalog"], "listings": wire["catalog"]["listings"][:-1]},
            "offerStorage": {key: at for key, at in wire["offerStorage"].items() if not key.endswith("ff")}}
    assert rule.ingredientId in used(propose(PlanRequest.model_validate(gone)))
    assert rule.ingredientId in used(propose(PlanRequest.model_validate({**wire, "consents": []})))


@pytest.mark.parametrize("change", [{"confirmed": False}, {"condition": ""}, {"extra": 1}])
def test_unconfirmed_swap_is_not_a_valid_request(scenario, change):
    graph, request, storage = scenario
    consent, wire = swap_request(graph, request, storage, "ALTERNATIVES")
    with pytest.raises(ValidationError):
        PlanRequest.model_validate({**wire, "change": {"substitution": {**consent, **change}}})


def test_swap_with_another_condition_is_never_applied(scenario):
    graph, request, _ = scenario
    graph = with_replacement_offer(graph)
    storage = {key: request.times[-1] + timedelta(days=1) for key in graph.offers}
    consent, wire = swap_request(graph, request, storage, "ALTERNATIVES")
    answer = propose(PlanRequest.model_validate(
        {**wire, "change": {"substitution": {**consent, "condition": "Something else"}}}))
    assert answer.draft is None
