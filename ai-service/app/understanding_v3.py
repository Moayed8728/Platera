"""Separately versioned, stateless EN/MS grammar refinement.

Frozen understanding.py/request_language.py stay unchanged for independent tests.
Corrections apply only within this supplied text, never to stored state or safety
constraints. PARSED is language extraction, not feasibility or food-safety approval.
"""
import re

from app.request_language import Normalized, normalize_request
from app.understanding import UnderstoodRequest, Observation, Clarification, _understand_english

VERSION = "en-ms-grammar-v3-dev1"
NUMBER = r"(?:-?\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)"
PHRASES = {
    "one of us can't have": "without", "one of us cannot eat": "without",
    "i can't have": "without", "i cannot eat": "without", "can't have": "without",
    "cannot eat": "without", "i don't like": "without", "don't like": "without",
    "anything except": "without", "hold the": "without",
    "my son is allergic to": "allergic to", "my daughter is allergic to": "allergic to",
    "anak saya alergi kepada": "allergic to", "anak saya alergi": "allergic to",
    "anak saya allergic": "allergic to",
    "tak boleh makan": "without", "tidak boleh makan": "without", "alah to": "allergic to",
    "alergi to": "allergic to", "nak masak": "cook", "nak": "want", "masak": "cook",
    "masakan": "cook", "siap dalam": "within", "siap": "", "tapi": "but",
    "we can spend": "budget", "we are": "", "need to feed": "for", "budget is": "budget",
    "for a family of": "for", "for the family of": "for", "something": "", "ready in": "within", "max": "maximum",
}


def replace(mapped, pattern, callback):
    """Fragments are either source spans (copied) or (literal, source-span) pairs."""
    chunks, spans, end = [], [], 0
    for match in pattern.finditer(mapped.text):
        chunks.append(mapped.text[end:match.start()]); spans.extend(mapped.spans[end:match.start()])
        for fragment in callback(match):
            if isinstance(fragment[0], int):
                start, stop = fragment
                chunks.append(mapped.text[start:stop]); spans.extend(mapped.spans[start:stop])
            else:
                literal, (start, stop) = fragment
                chunks.append(literal)
                anchor = (mapped.spans[start][0], mapped.spans[stop - 1][1])
                spans.extend([anchor] * len(literal))
        end = match.end()
    chunks.append(mapped.text[end:]); spans.extend(mapped.spans[end:])
    return Normalized("".join(chunks), tuple(spans), True)


def lexical(text, ingredients):
    mapped = normalize_request(text, ingredients)
    tokens = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(p) for p in sorted(PHRASES, key=len, reverse=True)) + r")(?!\w)", re.I)
    mapped = replace(mapped, tokens, lambda m: [(PHRASES.get(m.group().casefold(), m.group()), m.span())])
    substitutions = (
        (r"\bi have\s+(?=(?:rm|myr)\s*-?\d)", lambda m: [("budget ", m.span())]),
        (r"\bcook\s+(?=for\b|vegan\b|vegetarian\b|halal\b)", lambda m: [("meal ", m.span())]),
        (r"\b(?:want|cook)\s+(?=breakfast\b|lunch\b|dinner\b|snack\b|meal\b)", lambda m: [("", m.span())]),
        (r"(?<!\w)(?P<value>-?\d+(?:\.\d+)?)\s+ringgit\b", lambda m: [("RM", m.span("value")), m.span("value")]),
        (r"\bpax\b", lambda m: [("people", m.span())]),
        (r"\bno (?:known )?allergies\s*,", lambda m: [("no allergies;", m.span())]),
        (rf"\b{NUMBER}\s+of us (?:are|is)\s+(?=vegan\b|vegetarian\b|halal\b)", lambda m: [("", m.span())]),
        (r"\bboleh\s*(?=[?!.]*$)", lambda m: [("please", m.span())]),
    )
    for expression, callback in substitutions:
        mapped = replace(mapped, re.compile(expression, re.I), callback)
    names = sorted({alias for i in ingredients for alias in (i.name, *i.aliases)}, key=len, reverse=True)
    if names:
        food = "|".join(re.escape(name) for name in names)
        food_list = r"(?:" + food + r")(?:\s*(?:and|,)\s*(?:" + food + r"))*"
        mapped = replace(mapped, re.compile(r"(?<!\w)(?P<food>" + food_list + r")\s+(?P<suffix>allerg(?:y|ies))\b", re.I),
                         lambda m: [("allergic to ", m.span("suffix")), m.span("food")])
        mapped = replace(mapped, re.compile(r"(?<!\w)(?P<food>" + food + r")\s+(?P<symptom>makes me sick)\b", re.I),
                         lambda m: [("without ", m.span("symptom")), m.span("food"), ("; symptom", m.span("symptom"))])
    return mapped


def current_revision(mapped):
    """One explicit scalar correction per field; preserve superseded source evidence."""
    patterns = {
        "budget": r"\b(?:rm|myr)\s*-?\d+(?:\.\d+)?",
        "servings": rf"\bfor\s+{NUMBER}(?:\s+(?:people|persons|servings))?\b(?!\s*(?:days?|minutes?|hours?))",
        "preparation_minutes": rf"(?<!\w){NUMBER}\s+(?:minutes?|mins?|hours?|hrs?)\b",
    }
    correction = re.compile(r"\b(?:actually|sorry|sebenarnya|maksud saya)\s*[,;:]?\s*(?:make it\s+)?(?P<value>"
                            + "|".join("(?:" + p + ")" for p in patterns.values()) + ")", re.I)
    changes = {}
    for match in correction.finditer(mapped.text):
        field = next(k for k, p in patterns.items() if re.fullmatch(p, match.group("value"), re.I))
        changes.setdefault(field, []).append(match)
    chars, old = list(mapped.text), []
    for field, matches in changes.items():
        if len(matches) != 1:
            continue  # ambiguous correction chains stay visible and ask back
        correction_match = matches[0]
        for match in re.finditer(patterns[field], mapped.text, re.I):
            if match.end() <= correction_match.start():
                start, end = mapped.original_span(*match.span())
                old.append(Observation(field="superseded_" + field, value=match.group(), strength="HARD", start=start, end=end))
                chars[match.start():match.end()] = " " * (match.end() - match.start())
        chars[correction_match.start():correction_match.start("value")] = " " * (correction_match.start("value") - correction_match.start())
    return Normalized("".join(chars), mapped.spans, True), old


def understand_request(text, ingredients):
    if not isinstance(text, str) or not text.strip() or len(text) > 500 or any(ord(c) < 32 and c not in "\r\n\t" for c in text):
        result = _understand_english(text, ingredients)
        result.parser_version = VERSION
        return result
    mapped, superseded = current_revision(lexical(text, ingredients))
    # Negative dietary statements are not positive certification. Preserve the
    # statement and ask for clarification rather than manufacturing a diet code.
    negated = list(re.finditer(r"\bnot\s+(vegan|vegetarian|halal)\b", mapped.text, re.I))
    names = sorted({a for i in ingredients for a in (i.name, *i.aliases)}, key=len, reverse=True)
    ambiguous_allergy, ambiguous_food = [], []
    if names:
        food = "(?:" + "|".join(re.escape(n) for n in names) + ")"
        foods = food + r"(?:\s*(?:and|,)\s*" + food + ")*"
        ambiguous_allergy = list(re.finditer(r"\b(?:(?:no|not)\s+(?:allergic to|allergy to)|without\s+(?:an\s+)?allergy to)\s+" + foods, mapped.text, re.I))
        ambiguous_food = [m for m in re.finditer(r"\bnot\s+" + foods, mapped.text, re.I)
                          if not any(a.start() <= m.start() < a.end() for a in ambiguous_allergy)]
    chars = list(mapped.text)
    for match in (*negated, *ambiguous_allergy, *ambiguous_food):
        chars[match.start():match.end()] = " " * (match.end() - match.start())
    parsed_text = "".join(chars)
    result = _understand_english(parsed_text, ingredients)
    result.parser_version = VERSION
    for field in ("evidence", "unresolved_mentions"):
        converted = []
        for item in getattr(result, field):
            start, end = mapped.original_span(item.start, item.end)
            converted.append(item.model_copy(update={"start": start, "end": end,
                             **({"value": text[start:end]} if field == "unresolved_mentions" else {})}))
        setattr(result, field, converted)
    result.evidence.extend(superseded)
    for match in negated:
        start, end = mapped.original_span(*match.span())
        result.evidence.append(Observation(field="negated_dietary_statement", value=text[start:end], strength="HARD", start=start, end=end))
        result.clarifications.append(Clarification(field="dietary_requirements", reason="UNSUPPORTED"))
    for matches, field in ((ambiguous_allergy, "allergies"), (ambiguous_food, "excluded_ingredients")):
        for match in matches:
            start, end = mapped.original_span(*match.span())
            result.unresolved_mentions.append(Observation(field=field, value=text[start:end], strength="HARD", start=start, end=end))
            result.clarifications.append(Clarification(field=field, reason="UNSUPPORTED"))
    if ambiguous_allergy:
        result.allergy_statement = "CONFLICT" if result.allergies else "UNRESOLVED"
    if re.search(r"\bper\s+(?:person|head)\b|\bseorang\b.*\b(?:orang|people)\b", mapped.text, re.I):
        result.budget = None
        result.evidence = [e.model_copy(update={"field": "per_person_budget"}) if e.field == "budget" else e for e in result.evidence]
        result.clarifications.append(Clarification(field="budget", reason="UNSUPPORTED"))
    # Hard exclusions dominate soft tastes; retain source observations and the
    # conflict clarification, rather than recommending a contradictory preference.
    forbidden = set(result.allergies) | set(result.excluded_ingredients)
    result.preferred_ingredients = [p for p in result.preferred_ingredients if p not in forbidden]
    # Extracted compatible syntax is not an assertion that dietary metadata exists.
    # The authoritative symbolic feasibility layer still enforces every diet.
    result.clarifications = [c for c in result.clarifications if not (
        c.field == "dietary_requirements" and c.reason == "UNKNOWN" and result.dietary_requirements)]
    unique = dict.fromkeys((c.field, c.reason) for c in result.clarifications)
    result.clarifications = [Clarification(field=f, reason=r) for f, r in unique]
    for field in ("preferred_ingredients", "required_ingredients", "excluded_ingredients", "allergies", "dietary_requirements"):
        setattr(result, field, sorted(getattr(result, field)))
    result.outcome = "NEEDS_CLARIFICATION" if result.clarifications else "PARSED"
    return result
