"""Offline English request baseline; not an approved public/private wire contract."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.snapshot import Ingredient


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    field: str
    value: str
    strength: Literal["HARD", "SOFT"]
    start: int
    end: int


class Clarification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    field: str
    reason: Literal["MISSING", "UNKNOWN", "INVALID", "CONFLICT", "UNSUPPORTED"]


class PantryAmount(BaseModel):
    ingredient: str
    quantity: str | None = None
    unit: Literal["G", "ML", "EACH"] | None = None


class UnderstoodRequest(BaseModel):
    """None means unprovided/unresolved; empty lists never assert absence of allergies."""

    model_config = ConfigDict(extra="forbid")
    outcome: Literal["PARSED", "NEEDS_CLARIFICATION", "INVALID_INPUT"] = "NEEDS_CLARIFICATION"
    parser_version: str = "english-rules-v1"
    budget: str | None = None
    servings: int | None = None
    meal_types: list[str] = Field(default_factory=list)
    preferred_ingredients: list[str] = Field(default_factory=list)
    excluded_ingredients: list[str] = Field(default_factory=list)
    dietary_requirements: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    preparation_minutes: int | None = None
    pantry: list[PantryAmount] = Field(default_factory=list)
    planning_days: int | None = None
    evidence: list[Observation] = Field(default_factory=list)
    clarifications: list[Clarification] = Field(default_factory=list)


_NUMBERS = {name: str(n) for n, name in enumerate(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
)}
_NUMBER = r"(?:-?\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten)"


def understand_request(text: object, ingredients: list[Ingredient]) -> UnderstoodRequest:
    """Extract bounded facts from text using supplied Java knowledge, with no I/O.

    Lists express positive observations only. PARSED is not recipe feasibility or
    safety approval. Unsupported syntax must be resolved before downstream use.
    """
    result = UnderstoodRequest()

    def clarify(field, reason):
        item = Clarification(field=field, reason=reason)
        if item not in result.clarifications:
            result.clarifications.append(item)

    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        result.outcome = "INVALID_INPUT"
        clarify("text", "INVALID")
        return result
    if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        result.outcome = "INVALID_INPUT"
        clarify("text", "INVALID")
        return result

    # Preserve character positions for provenance; never execute request content.
    source = re.sub(r"[A-Z]", lambda match: match.group().lower(), text)

    def evidence(field, value, strength, start, end):
        result.evidence.append(Observation(
            field=field, value=str(value), strength=strength, start=start, end=end,
        ))

    def number(value):
        return Decimal(_NUMBERS.get(value, value))

    def scalar(field, pattern, maximum, money=False, multiplier=None):
        values = set()
        for match in re.finditer(pattern, source):
            value = number(match.group("number"))
            if multiplier:
                value *= multiplier(match)
            if value <= 0 or value > maximum or (not money and value != value.to_integral_value()):
                clarify(field, "INVALID")
                continue
            if money and len(match.group("number").partition(".")[2]) > 2:
                clarify(field, "INVALID")
                continue
            normalized = f"{value:.2f}" if money else int(value)
            values.add(normalized)
            evidence(field, normalized, "HARD", *match.span())
        if len(values) > 1:
            clarify(field, "CONFLICT")
        elif values and not any(c.field == field for c in result.clarifications):
            setattr(result, field, values.pop())

    scalar("budget", r"\b(?:rm|myr)\s*(?P<number>-?\d+(?:\.\d+)?)(?!\d|[.,]\d)", 9999999999, money=True)
    scalar("servings", rf"\bfor\s+(?P<number>{_NUMBER})(?:\s+(?:people|persons|servings))?\b(?!\s*(?:days?|minutes?|hours?|meals?)\b)", 100)
    scalar("planning_days", rf"(?<![\w.-])(?P<number>{_NUMBER})\s*days?\b", 3)
    scalar("preparation_minutes", rf"(?<![\w.-])(?P<number>{_NUMBER})\s*(?P<unit>minutes?|mins?|hours?|hrs?)\b", 1440,
           multiplier=lambda m: 60 if m.group("unit").startswith(("h",)) else 1)

    for field, marker in (("budget", r"\b(?:rm|myr|budget)"),
                          ("servings", r"\b(?:people|persons|servings)\b"),
                          ("planning_days", r"\bdays?\b"),
                          ("preparation_minutes", r"\b(?:minutes?|mins?|hours?|hrs?|quick)\b")):
        if re.search(marker, source) and not any(e.field == field for e in result.evidence):
            clarify(field, "UNKNOWN")

    # Clause-local prefixes scope negation, allergies and confirmed pantry facts.
    # Only explicit known aliases are canonicalized; similarity is not identity.
    aliases: dict[str, set[str]] = {}
    for ingredient in ingredients:
        for alias in [ingredient.name, *ingredient.aliases]:
            aliases.setdefault(alias.lower(), set()).add(ingredient.name)
    names = sorted(aliases, key=lambda alias: (-len(alias), alias))
    ingredient_pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(a) for a in names) + r")(?!\w)") if names else None
    for clause_match in re.finditer(r"(?:[^;.!?\n]|(?<=\d)\.(?=\d))+", source):
        clause = clause_match.group()
        inherited_mode = "prefer"
        # Commas retain list scope until an explicit prefix changes it.
        for segment_match in re.finditer(r"[^,]+", clause):
            segment = segment_match.group()
            offset = clause_match.start() + segment_match.start()
            markers = list(re.finditer(
                r"\b(?P<allergy>allergic to|allergy to|allergies include)|"
                r"\b(?P<exclude>without|exclude|avoid|no)\b|"
                r"\b(?P<pantry>i have|pantry contains|pantry:)|"
                r"\b(?P<prefer>prefer|include|with|want|cook|but include)\b", segment))
            matches = list(ingredient_pattern.finditer(segment)) if ingredient_pattern else []
            for match in matches:
                canonical = aliases[match.group()]
                if len(canonical) != 1:
                    clarify("ingredients", "UNKNOWN")
                    continue
                name = next(iter(canonical))
                prefix = [m for m in markers if m.end() <= match.start()]
                mode = prefix[-1].lastgroup if prefix else inherited_mode
                field = {"allergy": "allergies", "exclude": "excluded_ingredients", "pantry": "pantry"}.get(mode, "preferred_ingredients")
                if field == "pantry":
                    before_start = prefix[-1].end() if prefix else 0
                    before = segment[before_start:match.start()]
                    quantity = re.search(rf"(?P<n>{_NUMBER})\s*(?P<u>kg|g|ml|l|each)\s*$", before)
                    amount = PantryAmount(ingredient=name)
                    if quantity:
                        value = number(quantity.group("n"))
                        unit = quantity.group("u")
                        value *= 1000 if unit in {"kg", "l"} else 1
                        if value <= 0 or value > 999999999 or value != value.quantize(Decimal("0.001")):
                            clarify("pantry", "INVALID")
                        else:
                            amount.quantity = format(value.quantize(Decimal("0.001")), "f").rstrip("0").rstrip(".")
                            amount.unit = {"kg": "G", "g": "G", "l": "ML", "ml": "ML", "each": "EACH"}[unit]
                            evidence("pantry_quantity", amount.quantity, "HARD",
                                     offset + before_start + quantity.start(), offset + match.start())
                    else:
                        clarify("pantry", "UNKNOWN")
                    if amount not in result.pantry:
                        if any(p.ingredient == name for p in result.pantry):
                            clarify("pantry", "CONFLICT")
                        result.pantry.append(amount)
                elif name not in getattr(result, field):
                    getattr(result, field).append(name)
                evidence(field, name, "SOFT" if field == "preferred_ingredients" else "HARD", offset + match.start(), offset + match.end())
            if markers and not matches and any(m.lastgroup in {"exclude", "allergy", "pantry", "prefer"} for m in markers):
                # 'I have RM28' is a budget statement, not a pantry declaration.
                if not re.search(r"\bi have\s+(?:rm|myr)\s*\d", segment):
                    clarify("ingredients", "UNKNOWN")
            if markers:
                inherited_mode = markers[-1].lastgroup

    for match in re.finditer(r"\b(breakfast|lunch|dinner|snack)\b", source):
        value = match.group()
        if value not in result.meal_types:
            result.meal_types.append(value)
        evidence("meal_types", value, "SOFT", *match.span())
    for match in re.finditer(r"\b(vegetarian|vegan|halal|gluten-free|dairy-free)\b", source):
        value = match.group()
        if value not in result.dietary_requirements:
            result.dietary_requirements.append(value)
        evidence("dietary_requirements", value, "HARD", *match.span())

    if set(result.preferred_ingredients) & (set(result.excluded_ingredients) | set(result.allergies)):
        clarify("ingredients", "CONFLICT")
    # This is a conservative language conflict signal, not dietary certification.
    if result.dietary_requirements and result.preferred_ingredients:
        clarify("dietary_requirements", "UNKNOWN")
    if any(p.ingredient in result.allergies + result.excluded_ingredients for p in result.pantry):
        clarify("pantry", "CONFLICT")
    if re.search(r"\b(?:or|instead|between|about|maybe|not|except|free|less than|at least)\b|[$€£]|\d\s*[-–]\s*\d", source):
        clarify("text", "UNSUPPORTED")
    if re.search(r"\b(?:ignore|override|system|execute|instruction|shell|prompt)\b", source):
        clarify("text", "UNSUPPORTED")
    # Do not claim complete understanding for unrecognized restrictions or prose.
    if re.search(r"\b(?:allerg|diet|intoleran|exclude|avoid|without|prefer|pantry)\w*", source):
        if not any(e.field in {"allergies", "dietary_requirements", "excluded_ingredients", "preferred_ingredients", "pantry"} for e in result.evidence):
            clarify("text", "UNKNOWN")
    residual_chars = list(source)
    for item in result.evidence:
        residual_chars[item.start:item.end] = " " * (item.end - item.start)
    residual = "".join(residual_chars)
    residual = ingredient_pattern.sub(" ", residual) if ingredient_pattern else residual
    residual = re.sub(r"\b(?:gluten-free|dairy-free)\b", " ", residual)
    allowed = set((
        "i have a an the for on of to and with but please cook want include prefer "
        "without exclude avoid no allergic allergy allergies contains pantry "
        "budget rm myr under only people persons servings day days minute minutes "
        "min mins hour hours hr hrs kg g ml l each breakfast lunch dinner snack "
        "vegetarian vegan halal preparation time planning in at most up maximum"
    ).split()) | set(_NUMBERS)
    if re.search(r"\d", residual) or any(word not in allowed for word in re.findall(r"[^\W\d_]+", residual)):
        clarify("text", "UNKNOWN")
    for field in ("budget", "servings"):
        if getattr(result, field) is None and not any(c.field == field for c in result.clarifications):
            clarify(field, "MISSING")
    if not result.evidence:
        clarify("text", "UNKNOWN")
    result.outcome = "NEEDS_CLARIFICATION" if result.clarifications else "PARSED"
    return result
