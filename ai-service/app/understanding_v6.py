"""Safety-scope grammar with standalone numeric zero exclusions."""
import re

from app.request_language import Normalized
from app.understanding import Clarification, Observation
from app.understanding_v3 import replace, understand_request as parse_v3

VERSION = "en-ms-grammar-v6-final1"
CHICKEN_MEAT = frozenset({"chicken", "chicken meat", "chicken breast", "chicken thigh",
                          "chicken drumstick", "chicken wing", "chicken leg"})
ALLERGY = re.compile(r"\b(?:allergic\b(?!\s+(?:to|kepada)\b)|alergi|alahan|alah|allergy|allergies)\b(?:\s+(?:to|kepada))?\s+(?=[^\W\d_])", re.I)
EXCLUSION = re.compile(r"(?<![.,])\b(?:(?:with|dengan)\s+)?(?:zero|sifar|0)\s+(?=[^\W\d_])|\b(?:bebas daripada|free of)\s+", re.I)
UNCERTAIN = re.compile(r"\b(?:alergic|allergik|alergy|alergk|alhan|intoleran\w*|allerg\w*|alahan|alah|alergi)\b", re.I)
UNCERTAIN_EXCLUSION = re.compile(r"\b(?:zreo|wihout|wihtout|tnapa|tampa)\b", re.I)
PREFIX_NEGATION = re.compile(r"\b(?:no|not|bukan|tidak|tak|tiada)\s*$", re.I)
FOOD_LIST = re.compile(
    r"^\s*(?:(?:i have|saya ada|budget|bajet)\s+)?(?:rm|myr)\s*\d+(?:\.\d{1,2})?\s+"
    r"(?:(?:for|untuk)\s+)?(?P<foods>[^;,.?!]+?)\s+(?:for|untuk)\s+"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|satu|dua|tiga|empat|lima|enam|tujuh|lapan|sembilan|sepuluh)"
    r"(?:\s+(?:people|persons|servings?|orang))?[.!?]?\s*$", re.I)


def _soft_chicken(mapped, ingredients):
    """Resolve a generic wish only inside a complete positive food list."""
    shape = FOOD_LIST.fullmatch(mapped.text)
    family = {i.name for i in ingredients if i.name.casefold() in CHICKEN_MEAT}
    if not shape or len(family) != 1:
        return mapped
    mentions = re.split(r"\s+(?:and|dan)\s+", shape["foods"], flags=re.I)
    known = {name.casefold() for i in ingredients for name in (i.name, *i.aliases)}
    known |= {"brokoli" for i in ingredients if i.name.casefold() == "broccoli"}
    known |= {"kubis bunga" for i in ingredients if i.name.casefold() == "cauliflower"}
    if any(part.casefold() not in known | {"chicken", "ayam"} for part in mentions):
        return mapped
    # Replace whole list items only. A specific multiword ingredient stays exact.
    items = re.compile(r"(?i)(?:^|\s+(?:and|dan)\s+)(?P<food>chicken|ayam)(?=\s+(?:and|dan)\s+|$)")
    canonical = next(iter(family))
    for match in reversed(list(items.finditer(shape["foods"]))):
        start = shape.start("foods") + match.start("food")
        end = shape.start("foods") + match.end("food")
        span = mapped.original_span(start, end)
        mapped = Normalized(mapped.text[:start] + canonical + mapped.text[end:],
                            mapped.spans[:start] + (span,) * len(canonical) + mapped.spans[end:], True)
    return mapped


def understand_request(text, ingredients):
    # A bare species alias on eggs/stock is not evidence of a meat preference.
    ingredients = [item.model_copy(update={'aliases': [alias for alias in item.aliases
                    if alias.casefold() not in {'chicken', 'ayam'}]})
                   if item.name.casefold() not in CHICKEN_MEAT else item for item in ingredients]
    if not isinstance(text, str) or not 0 < len(text) <= 500:
        result = parse_v3(text, ingredients)
        result.parser_version = VERSION
        return result
    mapped = Normalized(text, tuple((i, i + 1) for i in range(len(text))), False)
    mapped = _soft_chicken(mapped, ingredients)

    def allergy(match):
        if PREFIX_NEGATION.search(text[:match.start()]) or re.match(
                r"(?:information|info|details|warning|declaration|status)\b", text[match.end():], re.I):
            return [match.span()]
        return [("allergic to ", match.span())]

    mapped = replace(mapped, ALLERGY, allergy)
    mapped = replace(mapped, EXCLUSION, lambda match: [("without ", match.span())])
    names = sorted({ingredient.name for ingredient in ingredients}, key=len, reverse=True)
    if names:
        postfix = re.compile(r"(?<![\w-])(?P<food>" + "|".join(map(re.escape, names)) + r")(?:-|\s+)free\b", re.I)
        mapped = replace(mapped, postfix, lambda match: [("without ", match.span()), match.span("food")])
    result = parse_v3(mapped.text, ingredients)
    result.parser_version = VERSION
    for field in ("evidence", "unresolved_mentions"):
        observations = []
        for item in getattr(result, field):
            start, end = mapped.original_span(item.start, item.end)
            updates = {"start": start, "end": end}
            if field == "unresolved_mentions":
                updates["value"] = text[start:end]
            observations.append(item.model_copy(update=updates))
        setattr(result, field, observations)

    # Unknown safety spellings and unscoped markers must not turn nearby nouns
    # into likes. A clear, scoped restriction can still retain unrelated likes.
    marker = UNCERTAIN.search(text)
    allergy_unresolved = marker and result.allergy_statement != "USER_STATED_NONE" and (
            result.allergy_statement in {"UNRESOLVED", "CONFLICT"} or not result.allergies
            or any(c.reason in {"UNKNOWN", "UNSUPPORTED"} for c in result.clarifications))
    misspelled_exclusion = UNCERTAIN_EXCLUSION.search(text)
    if allergy_unresolved or misspelled_exclusion:
        marker = marker if allergy_unresolved else misspelled_exclusion
        field = "allergies" if allergy_unresolved else "excluded_ingredients"
        result.outcome = "NEEDS_CLARIFICATION"
        if allergy_unresolved and not result.allergies:
            result.allergy_statement = "UNRESOLVED"
        check = Clarification(field=field, reason="UNKNOWN")
        if check not in result.clarifications:
            result.clarifications.append(check)
        next_clause = re.search(r"[;.!?\n]", text[marker.end():])
        end = marker.end() + next_clause.start() if next_clause else len(text)
        result.unresolved_mentions.append(Observation(field=field, value=text[marker.start():end],
                                                     strength="HARD", start=marker.start(), end=end))
        result.preferred_ingredients = []
        result.evidence = [e for e in result.evidence if e.field != "preferred_ingredients"]
    return result
