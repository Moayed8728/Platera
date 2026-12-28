"""Typed, request-local orchestration over the existing Cognitive algorithms."""

from dataclasses import dataclass
from datetime import datetime
from typing import NotRequired, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.adaptation import PreferenceState, learn
from app.knowledge import KnowledgeGraph, SubstitutionConsent
from app.planning import (
    Alternative, PantryLot, Plan, PlanningInput, PlanResult, Repair, plan_meals, repair_plan, what_if,
)
from app.recommendation import LegacyResult, RecommendationResult, RecommendationSnapshot, compute_recommendations
from app.snapshot import Snapshot
from app.understanding import UnderstoodRequest
from app.understanding_v3 import understand_request


@dataclass(frozen=True)
class RecommendationCommand:
    snapshot: RecommendationSnapshot | Snapshot


@dataclass(frozen=True)
class PlanningFacts:
    graph: KnowledgeGraph
    pantry: tuple[PantryLot, ...]
    offer_storage: dict[UUID, datetime]
    consents: tuple[SubstitutionConsent, ...] = ()


@dataclass(frozen=True)
class PlanCommand:
    facts: PlanningFacts
    request: PlanningInput


@dataclass(frozen=True)
class RepairCommand:
    facts: PlanningFacts
    original: Plan
    budget_cents: int | None = None


@dataclass(frozen=True)
class WhatIfCommand:
    facts: PlanningFacts
    request: PlanningInput
    budget_cents: int | None = None
    servings: int | None = None
    include_pantry: bool | None = None
    substitution: SubstitutionConsent | None = None
    minimum_budget: bool = False
    recipe_choice: tuple[int, UUID] | None = None
    original_schedule: tuple[UUID, ...] | None = None


@dataclass(frozen=True)
class FeedbackCommand:
    state: PreferenceState
    event: str
    selected: frozenset[UUID]
    known: frozenset[UUID]
    consent: bool
    correction: UUID | None = None


Command = RecommendationCommand | PlanCommand | RepairCommand | WhatIfCommand | FeedbackCommand
Result = RecommendationResult | LegacyResult | PlanResult | Repair | Alternative | PreferenceState


class WorkflowState(TypedDict):
    command: Command
    interpretation: NotRequired[UnderstoodRequest]
    result: NotRequired[Result]
    path: NotRequired[tuple[str, ...]]


def _dispatch(state: WorkflowState) -> str:
    match state["command"]:
        case RecommendationCommand():
            return "interpret"
        case PlanCommand():
            return "plan"
        case RepairCommand():
            return "repair"
        case WhatIfCommand():
            return "what_if"
        case FeedbackCommand():
            return "feedback"
    raise ValueError("Unsupported cognitive operation")


def _interpret(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, RecommendationCommand)
    return {"interpretation": understand_request(command.snapshot.text, command.snapshot.ingredients),
            "path": ("interpret",)}


def _after_interpretation(state: WorkflowState) -> str:
    return "recommend" if state["interpretation"].outcome == "PARSED" else "clarify"


def _recommendation(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, RecommendationCommand)
    result = compute_recommendations(command.snapshot, state["interpretation"])
    return {"result": result, "path": (*state["path"], _after_interpretation(state))}


def _plan(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, PlanCommand)
    facts = command.facts
    return {"result": plan_meals(facts.graph, command.request, facts.pantry, facts.offer_storage, facts.consents),
            "path": ("plan",)}


def _repair(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, RepairCommand)
    facts = command.facts
    return {"result": repair_plan(facts.graph, command.original, facts.pantry, facts.offer_storage,
                                  budget_cents=command.budget_cents, consents=facts.consents),
            "path": ("repair",)}


def _what_if(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, WhatIfCommand)
    facts = command.facts
    return {"result": what_if(facts.graph, command.request, facts.pantry, facts.offer_storage,
                              budget_cents=command.budget_cents, servings=command.servings,
                              include_pantry=command.include_pantry, consents=facts.consents,
                              requested_substitution=command.substitution, minimum_budget=command.minimum_budget,
                              recipe_choice=command.recipe_choice, original_schedule=command.original_schedule),
            "path": ("what_if",)}


def _feedback(state: WorkflowState) -> dict:
    command = state["command"]
    assert isinstance(command, FeedbackCommand)
    return {"result": learn(command.state, command.event, command.selected, command.known,
                            consent=command.consent, correction=command.correction), "path": ("feedback",)}


_builder = StateGraph(WorkflowState)
_builder.add_node("interpret", _interpret)
_builder.add_conditional_edges(START, _dispatch, ["interpret", "plan", "repair", "what_if", "feedback"])
_builder.add_conditional_edges("interpret", _after_interpretation, ["recommend", "clarify"])
for name, node in (("recommend", _recommendation), ("clarify", _recommendation),
                   ("plan", _plan), ("repair", _repair), ("what_if", _what_if), ("feedback", _feedback)):
    _builder.add_node(name, node)
    _builder.add_edge(name, END)
_workflow = _builder.compile()


def run_workflow(command: Command) -> tuple[Result, tuple[str, ...]]:
    # The workflow holds private input in memory for this invocation only.
    with tracing_context(enabled=False):
        state = _workflow.invoke({"command": command}, {"recursion_limit": 6})
    return state["result"], state["path"]


def recommend(snapshot: RecommendationSnapshot | Snapshot) -> RecommendationResult | LegacyResult:
    result, _ = run_workflow(RecommendationCommand(snapshot))
    if not isinstance(result, (RecommendationResult, LegacyResult)):
        raise RuntimeError("Unexpected recommendation workflow result")
    return result
