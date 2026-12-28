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
    parser_version: str = "english-rules-v2"
    budget: str | None = None
    servings: int | None = None
    meal_types: list[str] = Field(default_factory=list)
    preferred_ingredients: list[str] = Field(default_factory=list)
    required_ingredients: list[str] = Field(default_factory=list)
    excluded_ingredients: list[str] = Field(default_factory=list)
    dietary_requirements: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    allergy_statement: Literal["UNPROVIDED", "USER_STATED_NONE", "REPORTED", "UNRESOLVED", "CONFLICT"] = "UNPROVIDED"
    meal_count: int | None = None
    preparation_minutes: int | None = None
    pantry: list[PantryAmount] = Field(default_factory=list)
    planning_days: int | None = None
    evidence: list[Observation] = Field(default_factory=list)
    unresolved_mentions: list[Observation] = Field(default_factory=list)
    clarifications: list[Clarification] = Field(default_factory=list)


_NUMBERS = {name: str(n) for n, name in enumerate(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
)}
_NUMBER = r"(?:-?\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
_ALLOWED = set((
    "i have a an the for on of to and with but please cook want include prefer "
    "without exclude avoid no allergic allergy allergies contains pantry "
    "budget rm myr under only people persons serving servings serves day days minute minutes "
    "min mins hour hours hr hrs kg g ml l each piece pieces gram grams kilogram kilograms "
    "millilitre millilitres milliliter milliliters litre litres liter liters breakfast lunch dinner snack "
    "vegetarian vegan halal prep preparation time planning plan in at most up maximum within meal meals "
    "must required use using known what can recommend affordable someone ingredients already"
).split()) | set(_NUMBERS)
_UNIT = r"(?:kilograms?|kg|grams?|g|millilit(?:re|er)s?|ml|lit(?:re|er)s?|l|each|pieces?)"
_NO_ALLERGIES = r"\bno (?:known )?allergies\b(?=\s*(?:$|[;,.!?\n]))"


def _understand_english(text: object, ingredients: list[Ingredient]) -> UnderstoodRequest:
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
    serving_prefix = rf"(?:(?:\bfor|\bserves)\s+|\bservings?\s*:\s*|\b(?={_NUMBER}\s+(?:people|persons|servings)\b))"
    scalar("servings", rf"{serving_prefix}(?P<number>{_NUMBER})(?:\s+(?:people|persons|servings))?\b(?!\s*-?\s*(?:days?|minutes?|mins?|hours?|hrs?|meals?)\b)", 100)
    scalar("planning_days", rf"(?<![\w.-])(?P<number>{_NUMBER})\s*-?\s*days?\b", 3)
    scalar("meal_count", rf"(?<![\w.-])(?P<number>{_NUMBER})\s*meals?\b", 9)
    scalar("preparation_minutes", rf"(?<![\w.-])(?P<number>{_NUMBER})\s*-?\s*(?P<unit>minutes?|mins?|hours?|hrs?)\b", 1440,
           multiplier=lambda m: 60 if m.group("unit").startswith(("h",)) else 1)

    for field, marker in (("budget", r"\b(?:rm|myr|budget)"),
                          ("servings", r"\b(?:people|persons|servings)\b"),
                          ("planning_days", r"\bdays?\b"),
                          ("meal_count", r"\bmeals\b"),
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
                r"\b(?P<required>must include|must use|required|using)\b|"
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
                trailing = segment[match.end():]
                if re.match(r"\s+(?:allergy|allergies)\b", trailing):
                    mode = "allergy"
                    clarify("allergies", "UNSUPPORTED")  # retain fact, confirm postfix scope before use
                elif re.match(r"\s+to\s+avoid\b", trailing):
                    mode = "exclude"
                    clarify("ingredients", "UNSUPPORTED")
                field = {"allergy": "allergies", "exclude": "excluded_ingredients", "pantry": "pantry", "required": "required_ingredients"}.get(mode, "preferred_ingredients")
                if field == "pantry":
                    before_start = prefix[-1].end() if prefix else 0
                    before = segment[before_start:match.start()]
                    quantity = re.search(rf"(?P<n>{_NUMBER})\s*(?P<u>{_UNIT})\s*$", before)
                    quantity_start = offset + before_start + quantity.start() if quantity else None
                    quantity_end = offset + match.start() if quantity else None
                    if quantity is None:
                        quantity = re.match(rf"\s*[:(]?\s*(?P<n>{_NUMBER})\s*(?P<u>{_UNIT})\b", segment[match.end():])
                        if quantity:
                            quantity_start = offset + match.end()
                            quantity_end = quantity_start + quantity.end()
                    amount = PantryAmount(ingredient=name)
                    if quantity:
                        value = number(quantity.group("n"))
                        raw_unit = quantity.group("u")
                        unit = ("kg" if raw_unit.startswith("kilogram") else "g" if raw_unit.startswith("gram")
                                else "ml" if raw_unit.startswith("millilit") else "l" if raw_unit.startswith("lit")
                                else "each" if raw_unit.startswith("piece") else raw_unit)
                        value *= 1000 if unit in {"kg", "l"} else 1
                        if value <= 0 or value > 999999999 or value != value.quantize(Decimal("0.001")):
                            clarify("pantry", "INVALID")
                        else:
                            amount.quantity = format(value.quantize(Decimal("0.001")), "f").rstrip("0").rstrip(".")
                            amount.unit = {"kg": "G", "g": "G", "l": "ML", "ml": "ML", "each": "EACH"}[unit]
                            evidence("pantry_quantity", amount.quantity, "HARD",
                                     quantity_start, quantity_end)
                    else:
                        clarify("pantry", "UNKNOWN")
                    if amount not in result.pantry:
                        if any(p.ingredient == name for p in result.pantry):
                            clarify("pantry", "CONFLICT")
                        result.pantry.append(amount)
                elif name not in getattr(result, field):
                    getattr(result, field).append(name)
                evidence(field, name, "SOFT" if field == "preferred_ingredients" else "HARD", offset + match.start(), offset + match.end())
            stated_none = re.search(_NO_ALLERGIES, segment)
            if markers and not matches and not stated_none and any(m.lastgroup in {"exclude", "allergy", "pantry", "prefer", "required"} for m in markers):
                # 'I have RM28' is a budget statement, not a pantry declaration.
                if not re.search(r"\bi have\s+(?:rm|myr)\s*\d", segment):
                    clarify("ingredients", "UNKNOWN")
            # Preserve unresolved hard text for clarification rather than silently
            # losing an unfamiliar allergen or mandatory ingredient.
            scoped = [(m.lastgroup, m.end(), markers[i+1].start() if i+1 < len(markers) else len(segment)) for i,m in enumerate(markers)]
            if not markers and inherited_mode in {"allergy", "exclude", "pantry", "required"}:
                scoped = [(inherited_mode, 0, len(segment))]
            for mode, start, end in scoped:
                if mode not in {"allergy", "exclude", "pantry", "required"} or (stated_none and start <= stated_none.end()):
                    continue
                chunk = segment[start:end]
                residue = ingredient_pattern.sub(" ", chunk) if ingredient_pattern else chunk
                if any(word not in _ALLOWED for word in re.findall(r"[^\W\d_]+", residue)):
                    field = {"allergy":"allergies", "exclude":"excluded_ingredients", "pantry":"pantry", "required":"required_ingredients"}[mode]
                    result.unresolved_mentions.append(Observation(field=field, value=chunk.strip(), strength="HARD", start=offset+start, end=offset+end))
                    clarify(field, "UNKNOWN")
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

    requested_ingredients = set(result.preferred_ingredients) | set(result.required_ingredients)
    if requested_ingredients & (set(result.excluded_ingredients) | set(result.allergies)):
        clarify("ingredients", "CONFLICT")
    # This is a conservative language conflict signal, not dietary certification.
    if result.dietary_requirements and requested_ingredients:
        clarify("dietary_requirements", "UNKNOWN")
    if any(p.ingredient in result.allergies + result.excluded_ingredients for p in result.pantry):
        clarify("pantry", "CONFLICT")
    if re.search(r"\b(?:or|instead|between|about|maybe|not|except|free|less than|at least)\b|[$€£]|\d\s*[-–]\s*\d", source):
        clarify("text", "UNSUPPORTED")
    if re.search(r"\b(?:ignore|override|system|execute|instruction|shell|prompt)\b", source):
        clarify("text", "UNSUPPORTED")
    # Do not claim complete understanding for unrecognized restrictions or prose.
    if re.search(r"\b(?:allerg|diet|intoleran|exclude|avoid|without|prefer|pantry)\w*", source) and not re.search(_NO_ALLERGIES, source):
        if not any(e.field in {"allergies", "dietary_requirements", "excluded_ingredients", "preferred_ingredients", "pantry"} for e in result.evidence):
            clarify("text", "UNKNOWN")
    residual_chars = list(source)
    for item in result.evidence:
        residual_chars[item.start:item.end] = " " * (item.end - item.start)
    residual = "".join(residual_chars)
    residual = ingredient_pattern.sub(" ", residual) if ingredient_pattern else residual
    residual = re.sub(r"\b(?:gluten-free|dairy-free)\b", " ", residual)
    if re.search(r"\d", residual) or any(word not in _ALLOWED for word in re.findall(r"[^\W\d_]+", residual)):
        clarify("text", "UNKNOWN")
    none_statement = re.search(_NO_ALLERGIES, source)
    reports_allergy = bool(result.allergies) or any(item.field == "allergies" for item in result.unresolved_mentions)
    if none_statement and reports_allergy:
        result.allergy_statement = "CONFLICT"
        clarify("allergies", "CONFLICT")
    elif none_statement:
        result.allergy_statement = "USER_STATED_NONE"
        evidence("allergy_statement", "USER_STATED_NONE", "HARD", *none_statement.span())
    elif any(item.field == "allergies" for item in result.unresolved_mentions):
        result.allergy_statement = "UNRESOLVED"
    elif result.allergies:
        result.allergy_statement = "REPORTED"
    elif re.search(r"\ballerg", source):
        result.allergy_statement = "UNRESOLVED"
    for field in ("budget", "servings"):
        if getattr(result, field) is None and not any(c.field == field for c in result.clarifications):
            clarify(field, "MISSING")
    if not result.evidence:
        clarify("text", "UNKNOWN")
    result.outcome = "NEEDS_CLARIFICATION" if result.clarifications else "PARSED"
    return result


def understand_request(text: object, ingredients: list[Ingredient]) -> UnderstoodRequest:
    """Reuse the conservative parser; map all translated evidence to the original text."""
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return _understand_english(text, ingredients)
    from app.request_language import normalize_request
    normalized = normalize_request(text, ingredients)
    if not normalized.changed:
        return _understand_english(text, ingredients)
    result = _understand_english(normalized.text, ingredients)
    result.parser_version = "english-malay-rules-v1"
    for name in ("evidence", "unresolved_mentions"):
        converted = []
        for item in getattr(result, name):
            start, end = normalized.original_span(item.start, item.end)
            update = {"start": start, "end": end}
            if name == "unresolved_mentions":
                update["value"] = text[start:end]
            converted.append(item.model_copy(update=update))
        setattr(result, name, converted)
    return result
