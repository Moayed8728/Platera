"""The rule checker passes on the real service and notices each kind of fault when one is planted."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_invariants as check  # noqa: E402
from app import knowledge, planning, search  # noqa: E402


def rules(worlds=60):
    return {item["rule"] for item in check.run(worlds)["examples"]}


def test_the_service_keeps_every_rule_and_all_outcomes_occur():
    report = check.run(150)
    assert report["examples"] == []
    for step in ("plan", "repair", "what-if", "what-if one meal"):
        assert report["outcomes"][step]["FEASIBLE"] >= 15
    assert report["outcomes"]["plan"]["INFEASIBLE"] >= 5 and report["outcomes"]["recommendation"]["RECOMMENDED"] >= 15


def test_a_safety_rule_that_always_passes_is_noticed(monkeypatch):
    monkeypatch.setattr(knowledge.KnowledgeGraph, "decision", staticmethod(lambda evidence: "PASS"))
    assert any("allergy" in rule for rule in rules())


def test_an_unconfirmed_swap_is_noticed(monkeypatch):
    original = knowledge.KnowledgeGraph.derive
    monkeypatch.setattr(knowledge.KnowledgeGraph, "derive", lambda self, recipe, servings, limits=knowledge.Constraints(), consents=():
                        original(self, recipe, servings, limits, tuple(dataclasses.replace(c, user_confirmed=True, condition_confirmed=True)
                                                                       for c in consents)))
    assert "wrong quantity or a swap nobody confirmed" in rules(150)


@pytest.mark.parametrize("fault, rule", [
    (lambda plan: {"basket": dataclasses.replace(plan.basket, cost_cents=plan.basket.cost_cents - 1)}, "wrong total"),
    (lambda plan: {"basket": dataclasses.replace(plan.basket, lines=tuple((key, count + 9) for key, count in plan.basket.lines))}, "more than the stock"),
    (lambda plan: {"unused": ()}, "opening + bought differs from used + left"),
    (lambda plan: {"meals": plan.meals[:-1]}, "other days than requested"),
])
def test_a_tampered_plan_is_noticed(monkeypatch, fault, rule):
    original = planning._assemble
    monkeypatch.setattr(planning, "_assemble", lambda *args: (lambda plan: dataclasses.replace(plan, **fault(plan)))(original(*args)))
    monkeypatch.setattr(check, "repair_plan", lambda graph, plan, *args, **options: planning.Repair(plan, planning.PlanResult("INCOMPLETE"), (), (), (), None))
    assert rule in rules()


def test_ignoring_the_budget_is_noticed(monkeypatch):
    original = planning.search_schedule
    monkeypatch.setattr(planning, "search_schedule", lambda graph, days, budget, *args: original(graph, days, 10 ** 9, *args))
    assert "over budget" in rules()


def test_ignoring_storage_and_expiry_is_noticed(monkeypatch):
    original = planning._plan_sources

    def everything(graph, request, lots, storage):
        far = check.NOW + check.timedelta(days=30)
        return original(graph, request, lots, {key: far for key in graph.offers})
    monkeypatch.setattr(planning, "_plan_sources", everything)
    assert "listing that breaks expiry, storage, allergy, diet or exclusion" in rules(150)


def test_a_search_that_gives_up_is_noticed(monkeypatch):
    original = planning.search_schedule
    monkeypatch.setattr(planning, "search_schedule", lambda *args: dataclasses.replace(original(*args), cost_cents=None, complete=True, outcome="INFEASIBLE"))
    assert "says impossible although a plan exists" in rules(150)
    assert search.search_schedule is original


def test_a_changed_day_that_nobody_asked_about_is_noticed(monkeypatch):
    original = planning.plan_meals
    monkeypatch.setattr(planning, "plan_meals", lambda *args, fixed_recipes=None, **options: original(*args, **options))
    assert "changed a day nobody asked about" in rules(150)


@pytest.mark.parametrize("fault, rule", [
    (lambda result: {"minimum_feasible_cents": result.minimum_feasible_cents and result.minimum_feasible_cents + 1}, "names a wrong lowest cost"),
    (lambda result: {"reasons": ("NO_VALIDATED_SCHEDULE",)}, "hides that the budget is too small"),
    (lambda result: {"reasons": ("NO_VALIDATED_SCHEDULE", "MINIMUM_UNPROVEN"), "minimum_feasible_cents": 100}, "names a lowest cost that it calls unproven"),
    (lambda result: {"reasons": ("BUDGET_EXCEEDED",)}, "blames the budget although no budget is enough"),
])
def test_a_false_reason_for_no_plan_is_noticed(monkeypatch, fault, rule):
    original = check.plan_meals
    monkeypatch.setattr(check, "plan_meals", lambda *args, **options: (
        lambda result: result if result.plan else dataclasses.replace(result, **fault(result)))(original(*args, **options)))
    assert rule in rules(150)


def test_the_large_kitchens_count_plans_that_exist_but_were_not_found(monkeypatch):
    monkeypatch.setattr(check, "plan_meals", lambda *args, **options: planning.PlanResult("INCOMPLETE", complete=False))
    for row in check.run_large(5).values():
        assert row["planFound"] == 0 and row["existsButNotFound"] == row["planExists"] > 0
