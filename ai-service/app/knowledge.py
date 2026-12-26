"""Relational knowledge and symbolic rules over a validated Java snapshot.

Supplementary safety/condition facts below are internal algorithm inputs, not new
wire contracts. No source text is executed and missing evidence never means safe.
"""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal
from uuid import UUID

from app.snapshot import Snapshot


# Shared codes from the planning/adaptation contract. Legacy development data uses
# both "peanut" and "peanuts"; disagreement about the spelling requires confirmation.
ALLERGEN_CODES = frozenset({
    "celery", "cereals-containing-gluten", "crustaceans", "eggs", "fish", "lupin", "milk",
    "molluscs", "mustard", "peanuts", "sesame", "soy", "sulphites", "tree-nuts",
})


def _allergen_code(value: str) -> str | None:
    if value == "peanut":
        return "peanuts"
    return value if value in ALLERGEN_CODES else None


@dataclass(frozen=True)
class Evidence:
    rule: str
    subject: str
    decision: Literal["PASS", "BLOCK", "UNKNOWN"]
    detail: str


@dataclass(frozen=True)
class Constraints:
    excluded: frozenset[UUID] = frozenset()
    required: frozenset[UUID] = frozenset()
    diets: frozenset[str] = frozenset()
    allergies: frozenset[str] = frozenset()
    maximum_minutes: int | None = None

    def __post_init__(self):
        if self.maximum_minutes is not None and (type(self.maximum_minutes) is not int or self.maximum_minutes < 1):
            raise ValueError("Preparation limit must be positive integral minutes")
        for tag in self.diets | self.allergies:
            if not isinstance(tag, str) or not tag or len(tag) > 80 or tag != tag.strip().casefold():
                raise ValueError("Safety tags require canonical bounded identifiers")


@dataclass(frozen=True)
class SafetyFact:
    kind: Literal["ingredient", "product"]
    subject: UUID
    source: str
    diets_supported: frozenset[str] = frozenset()
    diets_blocked: frozenset[str] = frozenset()
    # None = incomplete/unknown; empty set = explicitly reviewed complete list.
    complete_allergens: frozenset[str] | None = None
    category: str | None = None

    def __post_init__(self):
        if self.kind not in {"ingredient", "product"} or not self.source.strip() or len(self.source) > 500:
            raise ValueError("Reviewed safety fact requires kind and provenance")
        for tag in self.diets_supported | self.diets_blocked | (self.complete_allergens or frozenset()):
            if not isinstance(tag, str) or not tag or len(tag) > 80 or tag != tag.strip().casefold():
                raise ValueError("Safety tags must be canonical")
        if self.category is not None and (not self.category or len(self.category) > 80 or self.category != self.category.strip().casefold()):
            raise ValueError("Category must be a canonical reviewed identifier")


@dataclass(frozen=True)
class SubstitutionConsent:
    recipe: UUID
    ingredient: UUID
    replacement: UUID
    condition: str
    condition_confirmed: bool
    user_confirmed: bool
    # The customer asked for the replacement, so the original is no longer an option.
    exclusive: bool = False


@dataclass(frozen=True)
class RequirementOption:
    ingredient: UUID
    quantity: Fraction
    unit: str
    method: Literal["EXACT", "SUBSTITUTION"] = "EXACT"


@dataclass(frozen=True)
class DerivedRequirement:
    original_ingredient: UUID
    options: tuple[RequirementOption, ...]


@dataclass(frozen=True)
class Derivation:
    recipe: UUID
    servings: int
    outcome: Literal["KNOWLEDGE_READY", "BLOCKED", "NEEDS_CLARIFICATION"]
    requirements: tuple[DerivedRequirement, ...]
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class Edge:
    source: UUID
    relation: str
    target: UUID
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Discovery:
    recipe: UUID
    covered: tuple[UUID, ...]
    missing: tuple[UUID, ...]


def convert_quantity(quantity: Fraction, source: str, target: str) -> Fraction:
    """Only exact declared factors within mass/volume/count families."""
    units = {"KG": ("mass", 1000), "G": ("mass", 1), "L": ("volume", 1000), "ML": ("volume", 1), "EACH": ("count", 1)}
    if source not in units or target not in units or units[source][0] != units[target][0] or quantity < 0:
        raise ValueError("Unsupported quantity conversion")
    return quantity * Fraction(units[source][1], units[target][1])


class KnowledgeGraph:
    def __init__(self, snapshot: Snapshot, safety_facts: tuple[SafetyFact, ...] = ()):
        # Revalidate a deep copy, including callers' model_copy(update=...) objects.
        self.snapshot = Snapshot.model_validate(snapshot.model_dump(mode="json"))
        self.ingredients = {item.id: item for item in self.snapshot.ingredients}
        self.recipes = {item.id: item for item in self.snapshot.recipes}
        self.offers = {item.id: item for item in self.snapshot.listings}
        product_facts = {}
        for offer in self.snapshot.listings:
            facts = offer.ingredientId, Fraction(offer.packageQuantity), offer.packageUnit
            if offer.productId in product_facts and product_facts[offer.productId] != facts:
                raise ValueError("Contradictory authoritative product mapping/package facts")
            product_facts[offer.productId] = facts
        self.aliases = {name.casefold(): item.id for item in self.snapshot.ingredients for name in (item.name, *item.aliases)}
        products = {item.productId for item in self.snapshot.listings}
        self.safety = {}
        for fact in safety_facts:
            known = self.ingredients if fact.kind == "ingredient" else products
            if fact.subject not in known or (fact.kind, fact.subject) in self.safety:
                raise ValueError("Unknown or duplicated safety fact subject")
            self.safety[fact.kind, fact.subject] = fact
        edges = []
        for recipe in self.snapshot.recipes:
            for amount in recipe.ingredients:
                edges.append(Edge(recipe.id, "REQUIRES", amount.ingredientId, (("quantity", amount.quantity), ("unit", amount.unit))))
        for offer in self.snapshot.listings:
            edges.append(Edge(offer.id, "OFFER_OF", offer.productId))
            if offer.ingredientId is not None:
                edges.append(Edge(offer.productId, "MAPS_TO", offer.ingredientId))
        for substitution in self.snapshot.substitutions:
            edges.append(Edge(substitution.ingredientId, "SUBSTITUTES_WITH", substitution.replacementId,
                (("unit", substitution.unit), ("ratio", substitution.ratio), ("condition", substitution.condition))))
        self.edges = tuple(sorted(set(edges), key=lambda edge: (str(edge.source), edge.relation, str(edge.target), edge.attributes)))

    def resolve(self, name: str) -> UUID | None:
        if not isinstance(name, str) or len(name) > 160:
            raise ValueError("Invalid ingredient name")
        return self.aliases.get(name.strip().casefold())

    def neighbours(self, subject: UUID, relation: str | None = None) -> tuple[Edge, ...]:
        return tuple(edge for edge in self.edges if edge.source == subject and (relation is None or relation == edge.relation))

    def safety_evidence(self, kind: str, subject: UUID, constraints: Constraints) -> tuple[Evidence, ...]:
        evidence = []
        if kind == "ingredient" and subject in constraints.excluded:
            evidence.append(Evidence("K-EXCLUSION", str(subject), "BLOCK", "Explicit ingredient exclusion"))
        fact = self.safety.get((kind, subject))
        for diet in sorted(constraints.diets):
            if fact and diet in fact.diets_supported & fact.diets_blocked:
                decision, detail = "BLOCK", "Contradictory dietary facts"
            elif fact and diet in fact.diets_blocked:
                decision, detail = "BLOCK", "Reviewed incompatibility"
            elif fact and diet in fact.diets_supported:
                decision, detail = "PASS", "Reviewed dietary support"
            else:
                decision, detail = "UNKNOWN", "Dietary evidence missing"
            evidence.append(Evidence("K-DIET", f"{kind}:{subject}:{diet}", decision, detail + (f"; {fact.source}" if fact else "")))
        for allergy in sorted(constraints.allergies):
            declarations = fact.complete_allergens if fact else None
            if declarations is None:
                decision, detail = "UNKNOWN", "Complete allergen declaration missing"
            elif allergy in declarations:
                decision, detail = "BLOCK", "Reviewed declaration reports the allergen"
            else:
                requested = _allergen_code(allergy)
                declared = {_allergen_code(item) for item in declarations}
                if requested is None or None in declared or requested in declared:
                    decision, detail = "UNKNOWN", "Allergen codes need reviewed alignment"
                else:
                    decision, detail = "PASS", "Reviewed complete allergen declaration; " + fact.source
            evidence.append(Evidence("K-ALLERGY", f"{kind}:{subject}:{allergy}", decision, detail))
        return tuple(evidence)

    @staticmethod
    def decision(evidence: tuple[Evidence, ...] | list[Evidence]) -> str:
        if any(item.decision == "BLOCK" for item in evidence):
            return "BLOCK"
        return "UNKNOWN" if any(item.decision == "UNKNOWN" for item in evidence) else "PASS"

    def validate_candidate(self, ingredient: UUID, listing: UUID, constraints: Constraints) -> tuple[Evidence, ...]:
        offer = self.offers.get(listing)
        if ingredient not in self.ingredients or offer is None:
            return (Evidence("K-REFERENCE", str(listing), "BLOCK", "Candidate reference is outside the Java snapshot"),)
        if offer.ingredientId is None:
            return (Evidence("K-MAPPING", str(listing), "UNKNOWN", "Authoritative product ingredient mapping missing"),)
        if offer.ingredientId != ingredient:
            return (Evidence("K-MAPPING", str(listing), "BLOCK", "Neural/name proposal contradicts authoritative mapping"),)
        evidence = [Evidence("K-MAPPING", str(listing), "PASS", "Candidate agrees with authoritative ingredient identifier")]
        evidence.append(Evidence("K-SNAPSHOT-ELIGIBILITY", str(listing), "PASS", "Validated Java snapshot: positive available stock/package/price and expiry after reference time"))
        ingredient_fact = self.safety.get(("ingredient", ingredient))
        product_fact = self.safety.get(("product", offer.productId))
        if ingredient_fact and product_fact and ingredient_fact.category and product_fact.category:
            decision = "PASS" if ingredient_fact.category == product_fact.category else "BLOCK"
            evidence.append(Evidence("K-CATEGORY", str(listing), decision, "Compare explicitly reviewed category identifiers"))
        evidence.extend(self.safety_evidence("ingredient", ingredient, constraints))
        evidence.extend(self.safety_evidence("product", offer.productId, constraints))
        return tuple(evidence)

    def derive(self, recipe_id: UUID, servings: int, constraints: Constraints = Constraints(),
               consents: tuple[SubstitutionConsent, ...] = ()) -> Derivation:
        if recipe_id not in self.recipes or type(servings) is not int or not 1 <= servings <= 100:
            raise ValueError("Unknown recipe or unsupported serving count")
        if not (constraints.excluded | constraints.required) <= self.ingredients.keys():
            raise ValueError("Unknown required/excluded ingredient")
        recipe = self.recipes[recipe_id]
        evidence = [Evidence("K-RECIPE", str(recipe_id), "PASS", recipe.provenance)]
        blocked, unknown = False, False
        if constraints.maximum_minutes is not None and recipe.preparationMinutes > constraints.maximum_minutes:
            evidence.append(Evidence("K-TIME", str(recipe_id), "BLOCK", "Recipe exceeds preparation limit"))
            blocked = True
        requirements = []
        for amount in recipe.ingredients:
            quantity = Fraction(amount.quantity) * Fraction(servings, recipe.baseServings)
            evidence.append(Evidence("K-SCALE", str(amount.ingredientId), "PASS", f"{quantity} {amount.unit} for {servings} servings"))
            options = []
            direct = self.safety_evidence("ingredient", amount.ingredientId, constraints)
            evidence.extend(direct)
            if self.decision(direct) == "PASS":
                options.append(RequirementOption(amount.ingredientId, quantity, amount.unit))
            unresolved_option = self.decision(direct) == "UNKNOWN"
            for rule in self.snapshot.substitutions:
                if rule.ingredientId != amount.ingredientId:
                    continue
                consent = next((item for item in consents if item.recipe == recipe_id and item.ingredient == rule.ingredientId
                                and item.replacement == rule.replacementId and item.condition == rule.condition
                                and item.condition_confirmed is True and item.user_confirmed is True), None)
                if not consent:
                    evidence.append(Evidence("K-SUB-CONSENT", str(rule.replacementId), "UNKNOWN", "Curated condition and user consent require explicit confirmation"))
                    continue
                if rule.unit != amount.unit:
                    evidence.append(Evidence("K-SUB-UNIT", str(rule.replacementId), "BLOCK", "Directed substitution unit is incompatible"))
                    continue
                safety = self.safety_evidence("ingredient", rule.replacementId, constraints)
                evidence.extend(safety)
                decision = self.decision(safety)
                unresolved_option |= decision == "UNKNOWN"
                if decision == "PASS":
                    replacement_quantity = quantity * Fraction(rule.ratio)
                    options.append(RequirementOption(rule.replacementId, replacement_quantity, rule.unit, "SUBSTITUTION"))
                    evidence.append(Evidence("K-SUB-DIRECTED", str(rule.replacementId), "PASS", rule.rationale))
            chosen = {item.replacement for item in consents
                      if item.exclusive and item.recipe == recipe_id and item.ingredient == amount.ingredientId}
            if chosen:
                options = [option for option in options
                           if option.method == "SUBSTITUTION" and option.ingredient in chosen]
            if not options:
                unknown |= unresolved_option
                blocked |= not unresolved_option
            requirements.append(DerivedRequirement(amount.ingredientId, tuple(options)))
        possible = {option.ingredient for requirement in requirements for option in requirement.options}
        if not constraints.required <= possible:
            evidence.append(Evidence("K-REQUIRED", str(recipe_id), "BLOCK", "Mandatory ingredient is absent from all validated options"))
            blocked = True
        outcome = "BLOCKED" if blocked else "NEEDS_CLARIFICATION" if unknown else "KNOWLEDGE_READY"
        return Derivation(recipe_id, servings, outcome, tuple(requirements), tuple(evidence))

    def reverse_discover(self, confirmed_ingredients: frozenset[UUID]) -> tuple[Discovery, ...]:
        if not confirmed_ingredients <= self.ingredients.keys():
            raise ValueError("Unknown confirmed ingredient")
        found = []
        for recipe in self.snapshot.recipes:
            needed = {amount.ingredientId for amount in recipe.ingredients}
            found.append(Discovery(recipe.id, tuple(sorted(needed & confirmed_ingredients, key=str)),
                                   tuple(sorted(needed - confirmed_ingredients, key=str))))
        # Coverage-only traversal; not quantity/budget/safety feasibility.
        return tuple(sorted(found, key=lambda item: (len(item.missing), -len(item.covered), str(item.recipe))))
