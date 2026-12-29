"""Offline EN/MS parser candidate with constrained clause normalization."""
import re

from app.request_language import Normalized
from app.understanding_v3 import replace
from app.understanding_v7 import NUMBER, understand_request as parse_v7

VERSION = "en-ms-grammar-v7-dev2"
MEAL_FRAME = re.compile(
    r"^\s*(?:(?:(?:could|can) you|please)\s+(?:suggest|recommend)\s+(?:a\s+)?(?:breakfast|lunch|dinner|meal|recipe)"
    r"|i need (?:a|an) (?:meal|recipe)|tolong cadangkan (?:resipi|hidangan))\s*[,?:;]\s*", re.I,
)
BUDGET = re.compile(r"\b(?:my|our)\s+(?:total\s+)?budget\s+is\s+(?=(?:RM|MYR)\s*\d)"
                    r"|\bbajet\s+(?:saya|kami)\s+(?=(?:RM|MYR)\s*\d)", re.I)
DINERS = re.compile(rf"\bfor\s+(?P<number>{NUMBER})\s+(?:adults?|diners?)\b", re.I)
GROUP_COUNT = re.compile(r"\buntuk\s+(?:kami|kita)\s+ber(?P<count>dua|tiga|empat|lima|enam)\b", re.I)
GROUPS = {"dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6}


def understand_request(text, ingredients):
    if not isinstance(text, str) or not text.strip() or len(text) > 500 or any(
        ord(character) < 32 and character not in "\r\n\t" for character in text
    ):
        result = parse_v7(text, ingredients)
        result.parser_version = VERSION
        return result
    mapped = Normalized(text, tuple((i, i + 1) for i in range(len(text))), False)
    mapped = replace(mapped, MEAL_FRAME, lambda match: [("meal; ", match.span())])
    mapped = replace(mapped, BUDGET, lambda match: [("budget ", match.span())])
    mapped = replace(mapped, DINERS, lambda match: [("for ", match.span()), match.span("number"), (" people", match.span())])
    mapped = replace(mapped, GROUP_COUNT, lambda match: [
        (f'for {GROUPS[match["count"].casefold()]} people', match.span())
    ])
    result = parse_v7(mapped.text, ingredients)
    for field in ("evidence", "unresolved_mentions"):
        items = []
        for item in getattr(result, field):
            start, end = mapped.original_span(item.start, item.end)
            updates = {"start": start, "end": end}
            if field == "unresolved_mentions":
                updates["value"] = text[start:end]
            items.append(item.model_copy(update=updates))
        setattr(result, field, items)
    result.parser_version = VERSION
    return result
