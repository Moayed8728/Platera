"""Offline candidate for explicit quantity scope and evidence-preserving framing."""
import re

from app.request_language import Normalized
from app.understanding import Clarification, Observation
from app.understanding_v3 import replace
from app.understanding_v6 import understand_request as parse_v6

VERSION = "en-ms-grammar-v7-dev1"
NUMBER = r"(?:\d+(?:[.,]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|satu|dua|tiga|empat|lima|enam|tujuh|lapan|sembilan|sepuluh)"
CURRENCY = r"(?:rm|myr)\s*"
UNIT = r"(?:pax|people|persons?|servings?|orang|hidangan|days?|hari|minutes?|mins?|minit|hours?|jam)"
CONNECTOR = r"(?:to|or|and|hingga|sampai|atau|dan|[-–—/])"
RANGE = re.compile(
    rf"(?<!\w)(?:{CURRENCY}{NUMBER}\s*{CONNECTOR}\s*{CURRENCY}{NUMBER}"
    rf"|{CURRENCY}{NUMBER}\s*(?:to|or|hingga|sampai|atau|[-–—/])\s*{NUMBER}\b(?!\s+{UNIT}\b)"
    rf"|(?:for|untuk)\s+{NUMBER}\s*{CONNECTOR}\s*{NUMBER}(?:\s+{UNIT})?"
    rf"|{NUMBER}\s*{CONNECTOR}\s*{NUMBER}\s+{UNIT})\b", re.I,
)
APPROXIMATE = re.compile(
    rf"\b(?:about|around|roughly|approximately|maybe|lebih kurang|kira[- ]kira|sekitar)\s+"
    rf"(?:{CURRENCY}{NUMBER}|{NUMBER}\s+{UNIT})\b", re.I,
)
RATE = re.compile(r"\b(?:per\s+(?:person|head|serving|meal|day)|setiap\s+(?:orang|hari|hidangan))\b", re.I)
MALAY_RATE = re.compile(rf"{CURRENCY}{NUMBER}\s+(?P<rate>seorang)\b", re.I)
FRAMING = re.compile(
    r"^\s*(?:(?:please\s+)?(?:suggest|recommend|find)\s+(?:me\s+)?(?:a|some)\s+(?:recipe|meal)"
    r"|(?:boleh\s+)?cadangkan\s+(?:satu\s+)?(?:resipi|hidangan))(?=\s|[,;:])\s*[,;:]?\s*",
    re.I,
)
CLAUSE = re.compile(r"(?:[^;.!?\n]|(?<=\d)\.(?=\d))+")


def quantity_questions(text):
    """Find quantity clauses whose amount cannot be treated as a single value."""
    findings = []
    for clause in CLAUSE.finditer(text):
        fragment = clause.group()
        spans = [(match.span(), False) for match in (*RANGE.finditer(fragment), *APPROXIMATE.finditer(fragment))]
        if re.search(CURRENCY + NUMBER, fragment, re.I):
            spans.extend((match.span(), True) for match in RATE.finditer(fragment))
            spans.extend((match.span("rate"), True) for match in MALAY_RATE.finditer(fragment))
        for (begin, finish), rate in spans:
            amount = fragment[begin:finish]
            if rate or re.search(CURRENCY + NUMBER, amount, re.I):
                field = "budget"
            elif re.search(r"\b(?:days?|hari)\b", amount, re.I):
                field = "planning_days"
            elif re.search(r"\b(?:minutes?|mins?|minit|hours?|jam)\b", amount, re.I):
                field = "preparation_minutes"
            else:
                field = "servings"
            start, end = clause.start() + begin, clause.start() + finish
            findings.append(Observation(field=field, value=text[start:end], strength="HARD", start=start, end=end))
    return findings


def understand_request(text, ingredients):
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        result = parse_v6(text, ingredients)
        result.parser_version = VERSION
        return result
    mapped = Normalized(text, tuple((i, i + 1) for i in range(len(text))), False)
    # Retain a meal intent token so a framing-only request still needs facts.
    mapped = replace(mapped, FRAMING, lambda match: [("meal ", match.span())])
    result = parse_v6(mapped.text, ingredients)
    result.parser_version = VERSION
    for field in ("evidence", "unresolved_mentions"):
        observations = []
        for item in getattr(result, field):
            start, end = mapped.original_span(item.start, item.end)
            changes = {"start": start, "end": end}
            if field == "unresolved_mentions":
                changes["value"] = text[start:end]
            observations.append(item.model_copy(update=changes))
        setattr(result, field, observations)
    for item in quantity_questions(text):
        setattr(result, item.field, None)
        result.evidence = [observation for observation in result.evidence if observation.field != item.field]
        result.unresolved_mentions.append(item)
        check = Clarification(field=item.field, reason="CONFLICT")
        if check not in result.clarifications:
            result.clarifications.append(check)
        result.outcome = "NEEDS_CLARIFICATION"
    return result
