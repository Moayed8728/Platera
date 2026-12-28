"""Private wire adapter for the existing planning workflow."""

from dataclasses import replace
from datetime import datetime
from fractions import Fraction
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from app.knowledge import Constraints, KnowledgeGraph, SubstitutionConsent
from app.planning import Meal, PantryLot, Plan, PlanningInput, SourceUse
from app.search import BasketResult
from app.snapshot import Quantity, Snapshot, WireModel
from app.workflow import PlanCommand, PlanningFacts, RepairCommand, WhatIfCommand, run_workflow

Budget = Annotated[int, Field(strict=True, gt=0, le=999999999999)]
Servings = Annotated[int, Field(strict=True, ge=1, le=20)]
Unit = Literal["G", "ML", "EACH"]


class Lot(WireModel):
    id: UUID
    ingredient: UUID
    unit: Unit
    quantity: Quantity
    expiresAt: AwareDatetime
    storageUntil: AwareDatetime | None = None


class Allocation(WireModel):
    day: Annotated[int, Field(ge=0, le=3)]
    kind: Literal["PANTRY", "LISTING"]
    sourceId: UUID
    ingredientId: UUID
    unit: Unit
    quantity: Quantity

    def source(self):
        return SourceUse(self.sourceId, self.kind, self.ingredientId, self.unit, Fraction(self.quantity))


class Line(WireModel):
    listingId: UUID
    packages: Annotated[int, Field(gt=0, le=1000000)]


class Previous(WireModel):
    recipes: list[UUID] = Field(min_length=2, max_length=3)
    allocations: list[Allocation] = Field(max_length=400)
    storeId: UUID | None = None
    items: list[Line] = Field(max_length=100)
    totalCents: Annotated[int, Field(ge=0, le=999999999999)]


class RecipeChoice(WireModel):
    day: Annotated[int, Field(strict=True, ge=1, le=3)]
    recipeId: UUID


class Consent(WireModel):
    """A curated rule the customer confirmed. Java verifies it against the same catalog first."""
    recipeId: UUID
    ingredientId: UUID
    replacementId: UUID
    condition: Annotated[str, Field(min_length=1, max_length=500)]
    confirmed: Literal[True]

    def consent(self, exclusive):
        return SubstitutionConsent(self.recipeId, self.ingredientId, self.replacementId, self.condition,
                                   True, True, exclusive)


class Change(WireModel):
    budgetCents: Budget | None = None
    servings: Servings | None = None
    includePantry: bool | None = None
    recipe: RecipeChoice | None = None
    substitution: Consent | None = None


class PlanRequest(WireModel):
    snapshotId: UUID
    operation: Literal["PLAN", "REPAIR", "ALTERNATIVES"]
    catalog: Snapshot
    times: list[AwareDatetime] = Field(min_length=2, max_length=3)
    servings: Servings
    budgetCents: Budget
    allergies: frozenset[str] = Field(max_length=14)
    diets: frozenset[str] = Field(max_length=5)
    pantry: list[Lot] = Field(max_length=100)
    offerStorage: dict[UUID, datetime] = Field(max_length=1000)
    previous: Previous | None = None
    change: Change | None = None
    consents: list[Consent] = Field(default_factory=list, max_length=30)


class PlanResponse(WireModel):
    snapshotId: UUID
    outcome: Literal["FEASIBLE", "NEEDS_CLARIFICATION", "INFEASIBLE", "INCOMPLETE"]
    draft: Previous | None = None
    problems: list[str] = Field(default_factory=list, max_length=20)
    minimumFeasibleCents: int | None = Field(default=None, ge=1, le=999999999999)


def _quantity(value):
    scaled = value * 1000
    if scaled.denominator != 1:
        raise ValueError("Unsupported quantity precision")
    whole, remainder = divmod(int(scaled), 1000)
    return f"{whole}.{remainder:03d}".rstrip("0").rstrip(".") if remainder else str(whole)


def propose(request: PlanRequest) -> PlanResponse:
    rule = Constraints(allergies=request.allergies, diets=request.diets)
    desired = PlanningInput(tuple(request.times), request.servings, request.budgetCents, rule)
    facts = PlanningFacts(KnowledgeGraph(request.catalog), tuple(
        PantryLot(lot.id, lot.ingredient, lot.unit, Fraction(lot.quantity), lot.expiresAt, lot.storageUntil)
        for lot in request.pantry), request.offerStorage, tuple(item.consent(True) for item in request.consents))
    problems = []
    if request.operation == "REPAIR":
        old = request.previous
        if old is None or len(old.recipes) != len(request.times):
            raise ValueError("Missing previous schedule")
        meals = tuple(Meal(recipe, at, (), tuple(row.source() for row in old.allocations if row.day == day))
                      for day, (recipe, at) in enumerate(zip(old.recipes, request.times, strict=True), 1))
        basket = BasketResult("FEASIBLE", "STORED", old.storeId,
                              tuple((line.listingId, line.packages) for line in old.items), old.totalCents,
                              (), (), 0, 0, 0., True, False)
        previous = Plan(desired, meals, basket, (), ())
        repaired, _ = run_workflow(RepairCommand(facts, previous))
        if repaired.proposed.plan is None and request.consents:
            # The replacement is gone. Offer the recipe's own ingredient again for the customer to review.
            both = replace(facts, consents=tuple(item.consent(False) for item in request.consents))
            repaired, _ = run_workflow(RepairCommand(both, previous))
        result, problems = repaired.proposed, list(repaired.problems)
    elif request.operation == "ALTERNATIVES":
        change = request.change
        if change is None:
            raise ValueError("Missing what-if change")
        choice = None if change.recipe is None else (change.recipe.day, change.recipe.recipeId)
        alternative, _ = run_workflow(WhatIfCommand(facts, desired, change.budgetCents, change.servings,
                                                    change.includePantry, recipe_choice=choice,
                                                    original_schedule=tuple(request.previous.recipes) if request.previous else None,
                                                    substitution=change.substitution and change.substitution.consent(True)))
        result = alternative.proposed
    else:
        result, _ = run_workflow(PlanCommand(facts, desired))
    if result.plan is None:
        return PlanResponse(snapshotId=request.snapshotId, outcome=result.outcome,
                            problems=sorted(set(problems + list(result.reasons))),
                            minimumFeasibleCents=result.minimum_feasible_cents)
    plan = result.plan

    def allocation(day, use):
        return Allocation(day=day, kind=use.kind, sourceId=use.source, ingredientId=use.ingredient,
                          unit=use.unit, quantity=_quantity(use.quantity))

    uses = [(day, use) for day, meal in enumerate(plan.meals, 1) for use in meal.sources]
    uses.extend((0, use) for use in plan.unused)
    if any((use.quantity * 1000).denominator != 1 or use.quantity >= 1_000_000_000 for _, use in uses):
        return PlanResponse(snapshotId=request.snapshotId, outcome="INCOMPLETE",
                            problems=["QUANTITY_PRECISION_REQUIRES_CLARIFICATION"])
    rows = [allocation(day, use) for day, use in uses]
    return PlanResponse(snapshotId=request.snapshotId, outcome="FEASIBLE", problems=problems,
                        draft=Previous(recipes=[meal.recipe for meal in plan.meals], allocations=rows,
                                       storeId=plan.basket.store, totalCents=plan.basket.cost_cents,
                                       items=[Line(listingId=key, packages=count) for key, count in plan.basket.lines]))
