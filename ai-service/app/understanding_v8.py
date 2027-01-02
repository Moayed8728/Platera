"""Offline EN/MS grammar for scoped request facts and evidence-preserving clarification."""

from dataclasses import dataclass
from decimal import Decimal
import re

from app.request_language import Normalized
from app.understanding import Clarification, Observation, UnderstoodRequest, _NUMBERS
from app.understanding_v3 import replace
from app.understanding_v6 import understand_request as parse_v6
from app.understanding_v7 import NUMBER
from app.understanding_v7_2 import BUDGET, DINERS, GROUP_COUNT, GROUPS


VERSION = "en-ms-grammar-v8-final1"
CLAUSE = re.compile(r"(?:[^;.!?\n]|(?<=\d)\.(?=\d))+")
CURRENCY = r"(?:rm|myr)\s*"
PERSON = r"(?:pax|people|persons?|servings?|orang(?:\s+dewasa)?|adults?|diners?)"
TIME = r"(?:minutes?|mins?|minit|hours?|hrs?|jam)"
DAYS = r"(?:days?|hari)"
MEALS = r"(?:meals?|kali makan)"
PANTRY_UNIT = r"(?:kg|kilograms?|kilo|g|grams?|gram|ml|l|lit(?:re|er)s?|pieces?|each|biji|butir|keping|batang|ekor)"
CHOICE = r"(?:to|or|hingga|sampai|atau|[-–—/])"
APPROX = r"(?:about|around|roughly|approximately|maybe|nearly|lebih\s+kurang|kira[- ]kira|sekitar)"
LOWER = r"(?:at\s+least|more\s+than|no\s+less\s+than|minimum|sekurang[- ]kurangnya|lebih\s+daripada)"
UPPER = r"(?:at\s+most|up\s+to|max(?:imum)?|no\s+more\s+than|within|under|tidak\s+lebih\s+daripada)"
MEAL_WORD = r"breakfast|lunch|dinner|snack|meal|recipe|resipi|hidangan|sarapan|makan tengah hari|makan malam|snek"
FRAME = re.compile(
    rf"^\s*(?:(?:(?:could|can)\s+you\s+|please\s+)?(?:suggest|recommend|find|plan)\s+(?:me\s+)?"
    rf"|i\s+(?:need|would\s+like)\s+|(?:boleh\s+|tolong\s+)?cadangkan\s+)"
    rf"(?:(?:an?|some|satu)\s+)?(?P<meal>{MEAL_WORD})\b\s*[,?:;]?\s*", re.I,
)
OFF_DOMAIN = re.compile(
    r"^\s*(?:(?:please\s+|(?:can|could)\s+you\s+|tolong\s+|boleh\s+tak\s+))*"
    r"(?:(?:play|shuffle|put on)\s+(?!with\b)(?:music|jazz|rock|songs?|a song|the radio|a podcast)\b"
    r"|(?:set|cancel)\s+(?:an?\s+|the\s+)?(?:alarm|reminder)\b|(?:check|show|tell me|what is|what's)\s+"
    r"(?:the\s+)?(?:weather|temperature outside|exchange rate|stock price|football score)\b"
    r"|(?:book|reserve|buy)\s+(?:an?\s+|the\s+)?(?:train ticket|flight|hotel)\b"
    r"|(?:turn|switch)\s+(?:on|off)\s+(?:the\s+)?(?:lights?|tv|radio)\b"
    r"|(?:send|write)\s+(?:an?\s+)?(?:email|text message)\b"
    r"|call\s+(?:my\s+|your\s+|the\s+)(?:mother|mom|mum|father|dad|sister|brother|doctor)\b"
    r"|solve\s+(?:(?:this|the|my)\s+)?(?:algebra|math(?:s|ematics)?)\s+(?:question|problem)\b"
    r"|(?:mainkan|pasang)\s+(?:lagu|muzik|radio)\b|(?:ramalan|semak|tengok)\s+cuaca\b"
    r"|(?:tempah|beli)\s+(?:tiket\s+(?:kereta\s+api|kapal\s+terbang)|hotel)\b"
    r"|(?:tetapkan|batalkan)\s+(?:penggera|peringatan)\b|(?:hantar|tulis)\s+(?:emel|mesej)\b"
    r"|telefon\s+(?:ibu|ayah|adik|abang|kakak|doktor)\b|selesaikan\s+(?:soalan|masalah)\s+(?:algebra|matematik)\b)", re.I,
)


def _rule(pattern):
    return re.compile(pattern, re.I)


# Prefixes below signal a grammatical role. Remove them only before the role's
# own bounded wording, and retain a meal token when accepting polite framing.
REWRITES = (
    (r"\b(?:my|our) (?:spending limit|price limit) is\s+(?=(?:rm|myr)\s*\d)", "budget "),
    (r"\b(?:i can spend|we can spend|budget cap|had bajet|belanja maksimum)\s+"
     r"(?=(?:up to\s+|no more than\s+|tidak lebih daripada\s+)?(?:rm|myr)\s*\d)", "budget "),
    (r"\b(?:i have (?:a )?budget of|saya ada bajet)\s+(?=(?:rm|myr)\s*\d)", "budget "),
    (rf"\b(?:i need|we need|kami perlu|saya perlukan)\s+(?={MEAL_WORD}\b)", ""),
    (rf"\b(?:for (?:a|the) (?:group|party) of|(?:need\s+to\s+|to\s+)?feed|hidang untuk)\s+(?={NUMBER}\b)", "for "),
    (r"\b(?:keep out|leave out|skip|omit|ketepikan|taknak)\s+", "without "),
    (r"\b(?:has to include|make sure to use|wajib guna|wajib gunakan)\s+", "must use "),
    (r"\b(?:i would prefer|i'd prefer|i would rather have|pilihan saya)\s+", "prefer "),
    (r"\b(?:must be|has to be|wajib|mesti|asalkan)\s+(?=(?:halal|vegan|vegetarian)\b)", ""),
    (r"\b(?:snek|snacks)\b", "snack"),
    (r"\b(?:i have no (?:known )?(?:food )?allergies|no known food allergies|"
     r"no food allergies|saya tiada alahan makanan|tiada alahan makanan)\b", "no allergies"),
    (r"\b(?:saya|kami|kita)\s+(?:alah|alergi|alahan)\s+kepada\s+", "allergic to "),
    (r"\b(?:no more than|tidak lebih daripada|paling lama|paling banyak)\s+"
     r"(?=(?:rm|myr)\b|\d|one\b|two\b|three\b|satu\b|dua\b|tiga\b)", "at most "),
    (rf"\b(?:prep\s+limit(?:\s+is)?|masa\s+(?:penyediaan|memasak)|siap\s+tak\s+lebih)"
     rf"\s*(?:[:=]\s*)?(?={NUMBER}\b|{UPPER}\b)", "prep "),
    (rf"\b(?:cook for|masak selama)\s+(?={NUMBER}\s*{TIME}\b)", "prep "),
    (r"\b(?:vegetarian|vegan|halal)\s+(?:sahaja|only)\b", None),
)
MEAL_NAMES = {"snack": "snack", "snek": "snack", "sarapan": "breakfast", "makan tengah hari": "lunch",
              "makan malam": "dinner", "breakfast": "breakfast", "lunch": "lunch", "dinner": "dinner"}
MONEY_COMMA = _rule(rf"(?<!\w){CURRENCY}\d+,(?P<cents>\d{{2}})(?!\d|[.,]\d)")
RINGGIT = _rule(r"(?<![\w.,])(?P<amount>\d+(?:[.,]\d+)?)\s+ringgit\b")
MALAY_DIGITS = dict(zip("satu dua tiga empat lima enam tujuh lapan sembilan".split(), range(1, 10), strict=True))
MALAY_NONZERO = "|".join(MALAY_DIGITS)
MALAY_CARDINAL = _rule(rf"\b(?:sebelas|(?:{MALAY_NONZERO})\s+belas|(?:{MALAY_NONZERO})\s+puluh"
                      rf"(?:\s+(?:{MALAY_NONZERO}))?)\b"
                      rf"(?=\s+(?:{PERSON}|{TIME}|{DAYS}|{MEALS}|{PANTRY_UNIT}|ringgit)\b)")
HALF_HOUR = _rule(r"\b(?:half (?:an|one) hour|setengah jam)\b")
HALF_KILO = _rule(r"\b(?:half (?:a|one) kilo(?:gram)?(?:\s+of)?|setengah (?:kilo(?:gram)?|kg))\b")
SERVING_WORD = _rule(rf"(?P<n>\b{NUMBER})\s+(?:adults?|diners?|orang dewasa)\b(?!\s+(?:and|dan)\s+{NUMBER})")
GROUP_TAIL = _rule(rf"\b(?:for|untuk)\s+(?P<n>{NUMBER})\s+(?:of us|daripada kami)"
                   r"(?=\s*(?:[,;.!?]|$|(?:with|without|dengan|tanpa)\b))")
COMPOUND_TIME = _rule(rf"(?<![.\w-])(?P<h>{NUMBER})\s*(?:hours?|hrs?|jam)\s+(?:(?:and|dan)\s+)?(?P<m>{NUMBER})\s*(?:minutes?|mins?|minit)\b")
PANTRY_PREFIX = _rule(r"\b(?:i have|in my pantry(?:\s+i have)?|pantry(?:\s+contains|\s*:)|"
                      r"saya (?:sudah )?ada|pantri\s*:|isi pantri)\b|\b(?:pantry|pantri)\s*:")
PANTRY_COUNT = _rule(rf"(?P<n>\b{NUMBER})\s+(?:biji|butir|keping|batang|ekor)\b")
PANTRY_LOCAL = _rule(r"\b(?:baki dalam pantri|isi pantri|stok pantri|in my pantry)\s*:?\s*")


@dataclass(frozen=True)
class Issue:
    field: str
    start: int
    end: int
    reason: str = "UNSUPPORTED"


def _subject(match):
    return [(MEAL_NAMES.get(match["meal"].casefold(), "meal") + "; ", match.span("meal"))]


def _malay_cardinal(match):
    words = match[0].casefold().split()
    if len(words) == 1:
        value = 11
    elif words[1] == "belas":
        value = 10 + MALAY_DIGITS[words[0]]
    else:
        value = 10 * MALAY_DIGITS[words[0]] + (MALAY_DIGITS[words[2]] if len(words) == 3 else 0)
    return [(str(value), match.span())]


def _prior_clause(text, offset):
    preceding = text[:offset]
    clauses = list(CLAUSE.finditer(preceding))
    if not clauses or preceding[-1:] in ";.!?\n":
        return ""
    return clauses[-1][0]


def _rewrite(text, food_pattern):
    mapped = Normalized(text, tuple((i, i + 1) for i in range(len(text))), False)
    mapped = replace(mapped, FRAME, _subject)
    for pattern, literal in REWRITES:
        mapped = replace(mapped, _rule(pattern), lambda match: [(
            literal if literal is not None else match[0].split()[0], match.span())])
    mapped = replace(mapped, BUDGET, lambda match: [("budget ", match.span())])
    mapped = replace(mapped, MALAY_CARDINAL, _malay_cardinal)
    mapped = replace(mapped, RINGGIT, lambda match: [("RM", match.span()), match.span("amount")])
    mapped = replace(mapped, MONEY_COMMA, lambda match: [(match[0].replace(",", "."), match.span())])
    mapped = replace(mapped, GROUP_COUNT, lambda match: [(f'for {GROUPS[match["count"].casefold()]} people', match.span())])
    mapped = replace(mapped, DINERS, lambda match: [("for ", match.span()), match.span("number"), (" people", match.span())])
    mapped = replace(mapped, SERVING_WORD, lambda match: [match.span("n"), (" people", match.span())])
    mapped = replace(mapped, GROUP_TAIL, lambda match: [("for ", match.span()), match.span("n"), (" people", match.span())])
    mapped = replace(mapped, PANTRY_LOCAL, lambda match: [("pantry: ", match.span())])
    mapped = replace(mapped, HALF_HOUR, lambda match: [("30 minutes", match.span())])
    mapped = replace(mapped, HALF_KILO, lambda match: [("0.5 kg", match.span())] if
                     PANTRY_PREFIX.search(_prior_clause(mapped.text, match.start())) else [match.span()])
    if food_pattern:
        standalone = _rule(rf"(?P<delimiter>^|[;.!?\n])\s*(?P<food>{food_pattern})"
                           r"\s+(?P<marker>required|mandatory|wajib)\b(?=\s*(?:[;.!?\n]|$))")

        def mandatory(match):
            prefix = [match.span("delimiter")] if match["delimiter"] else []
            return [*prefix, (f" must use {match['food']}", (match.start("food"), match.end("marker")))]

        mapped = replace(mapped, standalone, mandatory)
    return mapped


def _quantity_patterns(unit):
    amount = rf"{NUMBER}\s*-?\s*{unit}\b"
    return _rule(rf"(?<![.\w-])(?:(?:{APPROX}|{LOWER}|between|antara)\s+{amount}"
                 rf"|(?:between|antara)\s+{NUMBER}(?:\s*{unit})?\s+(?:and|dan)\s+{amount}"
                 rf"|{NUMBER}(?:\s*{unit})?\s*{CHOICE}\s*{amount})")


QUANTITY_SCOPES = tuple((field, _quantity_patterns(unit)) for field, unit in (
    ("servings", PERSON), ("preparation_minutes", TIME), ("planning_days", DAYS), ("meal_count", MEALS),
))
BUDGET_SCOPE = _rule(rf"(?<!\w)(?:(?:{APPROX}|{LOWER}|between|antara)\s+{CURRENCY}{NUMBER}"
                     rf"(?:\s*(?:{CHOICE}|and|dan)\s*(?:{CURRENCY})?{NUMBER}\b(?!\s*{PERSON}\b))?"
                     rf"|{CURRENCY}{NUMBER}\s*{CHOICE}\s*(?:{CURRENCY})?{NUMBER}\b"
                     rf"(?![.,]\d|\s*(?:{PERSON}|{TIME}|{DAYS}|{MEALS}|{PANTRY_UNIT})\b)"
                     rf"|{CURRENCY}{NUMBER}\s*(?:(?:per\s*[- ]?\s*|for each\s+)(?:person|head|serving|meal|day|diner)|"
                     r"a day|each|minimum|ke atas|or more|seorang|setiap\s+(?:orang|hari|hidangan))\b)")
BARE_SERVING = _rule(rf"\b(?:for|untuk|serves|servings\s*:)\s*(?:(?:{APPROX}|{LOWER}|{UPPER})\s+{NUMBER}"
                     rf"(?:\s+{PERSON})?\b(?!\s*{TIME}\b|\s*{DAYS}\b|\s*{MEALS}\b)"
                     rf"|{NUMBER}\s*{CHOICE}\s*{NUMBER}\b(?:\s+{PERSON})?"
                     rf"(?![.,]\d|\s*(?:{TIME}|{DAYS}|{MEALS}|{PANTRY_UNIT})\b))")
MASS_AS_SERVING = _rule(rf"\b(?:for|untuk|serves)\s+{NUMBER}\s*{PANTRY_UNIT}\b[^,;.!?\n]*")
MIXED_SERVING = _rule(rf"\b(?:for|untuk)\s+{NUMBER}(?:\s+{PERSON})?\s+(?:(?:and|dan)\s+"
                      rf"(?:(?:{NUMBER}|a|an|seorang)\s+(?:children|child|kids?|kanak-kanak)|{NUMBER}\s+{PERSON})"
                      r"|(?:or|atau)\s+ber(?:dua|tiga|empat|lima|enam))\b")
PANTRY_RANGE = _quantity_patterns(PANTRY_UNIT)
PER_MEAL = _rule(rf"\b{NUMBER}\s*{MEALS}\s+(?:per\s+day|each\s+day|sehari|setiap\s+hari)\b")
DIET = r"(?:vegan|vegetarian|halal|dairy[- ]free|gluten[- ]free)"
DIET_SCOPE = _rule(rf"\b(?:(?:(?:prefer|preferably|if possible|optional|kalau boleh|not|bukan)\s+|non[- ]){DIET}"
                   rf"|{DIET}\s+(?:or|atau)\s+{DIET}|{DIET}\s+(?:if possible|kalau boleh|style)"
                   r"|(?:dairy|gluten)[- ]free|keto|paleo|kosher|pescatarian|low[- ](?:carb|sodium|sugar|fodmap))\b")
ALLERGY_START = _rule(r"\b(?:allerg\w*|alergi|alahan|alah|intoleran\w*|pantang)\b")
EXCLUSION_START = _rule(r"\b(?:without|exclude|avoid|no|tanpa|jangan|elakkan|bebas daripada|free of)\b")
UNCERTAIN_SAFETY = _rule(r"\b(?:or|atau|maybe|possibly|might|may|suspect|mungkin|kalau boleh|if possible|not sure|belum pasti)\b|/")
NEXT_ROLE = _rule(r"\s+(?:but|tapi)\s+|,\s*(?=(?:prefer|without|exclude|using|must use|allergic to|tanpa|alergi)\b)")


def _quantities(clause):
    for field, pattern in (*QUANTITY_SCOPES, ("budget", BUDGET_SCOPE), ("servings", BARE_SERVING), ("servings", MIXED_SERVING),
                           ("meal_count", PER_MEAL), ("servings", MASS_AS_SERVING)):
        for match in pattern.finditer(clause):
            yield Issue(field, *match.span())
    if PANTRY_PREFIX.search(clause):
        for match in PANTRY_RANGE.finditer(clause):
            yield Issue("pantry", *match.span())


def _safety(clause):
    for match in DIET_SCOPE.finditer(clause):
        yield Issue("dietary_requirements", *match.span())
    for field, prefix in (("allergies", ALLERGY_START), ("excluded_ingredients", EXCLUSION_START)):
        for match in prefix.finditer(clause):
            boundary = NEXT_ROLE.search(clause, match.end())
            end = boundary.start() if boundary else len(clause)
            # Preceding uncertainty attaches only immediately to the allergy marker.
            before = re.search(r"\b(?:might be|may be|possibly|maybe|suspect|mungkin|"
                               r"(?:not sure|tak pasti|belum pasti)(?:\s+(?:if|whether|i'm|i am|saya))*)\s*$",
                               clause[:match.start()], re.I)
            start = before.start() if before and field == "allergies" else match.start()
            if field == "excluded_ingredients" and _rule(r"^no\s+(?:known\s+)?allerg").match(clause[start:end]):
                continue
            if (before and field == "allergies") or match[0].casefold() == "pantang" or UNCERTAIN_SAFETY.search(clause, start, end):
                yield Issue(field, start, end)


def _span_issues(text, food_pattern):
    issues = []
    counted_food = _rule(rf"\b(?:for|untuk)\s+{NUMBER}\s+{food_pattern}(?!\w)") if food_pattern else None
    postfix = _rule(rf"(?<!\w){food_pattern}\s+(?:required|mandatory|wajib)\b") if food_pattern else None
    for match in CLAUSE.finditer(text):
        fragment = match[0]
        local = (*_quantities(fragment), *_safety(fragment))
        if counted_food:
            local += tuple(Issue("servings", *marker.span()) for marker in counted_food.finditer(fragment))
        if postfix:
            local += tuple(Issue("required_ingredients", *marker.span()) for marker in postfix.finditer(fragment))
        issues.extend(Issue(item.field, match.start() + item.start, match.start() + item.end, item.reason)
                      for item in local)
    # A money or pantry quantity can never define a person count.
    return list(dict.fromkeys(issues))


def _number(word):
    word = word.casefold()
    words = _NUMBERS | dict(zip("satu dua tiga empat lima enam tujuh lapan sembilan sepuluh".split(),
                               map(str, range(1, 11)), strict=True))
    return Decimal(words.get(word, word.replace(",", ".")))


def _finish_rewrite(mapped):
    def compound(match):
        hours, minutes = _number(match["h"]), _number(match["m"])
        if hours > 0 and hours == hours.to_integral_value() and 0 <= minutes < 60 and minutes == minutes.to_integral_value():
            return [(f"{int(hours * 60 + minutes)} minutes", match.span())]
        return [match.span()]

    mapped = replace(mapped, COMPOUND_TIME, compound)

    def count(match):
        if not PANTRY_PREFIX.search(_prior_clause(mapped.text, match.start())):
            return [match.span()]
        return [match.span("n"), (" pieces", match.span())]

    return replace(mapped, PANTRY_COUNT, count)


def _remap(found, mapped, text):
    for name in ("evidence", "unresolved_mentions"):
        observations = []
        for item in getattr(found, name):
            start, end = mapped.original_span(item.start, item.end)
            updates = {"start": start, "end": end}
            if name == "unresolved_mentions":
                updates["value"] = text[start:end]
            observations.append(item.model_copy(update=updates))
        setattr(found, name, observations)


def understand_request(text, ingredients):
    if (not isinstance(text, str) or not text.strip() or len(text) > 500
            or any(ord(character) < 32 and character not in "\r\n\t" for character in text)):
        result = parse_v6(text, ingredients)
        result.parser_version = VERSION
        return result
    if OFF_DOMAIN.match(text):
        return UnderstoodRequest(parser_version=VERSION, outcome="INVALID_INPUT",
                                 clarifications=[Clarification(field="text", reason="UNSUPPORTED")])
    names = sorted({name for ingredient in ingredients for name in (ingredient.name, *ingredient.aliases)},
                   key=lambda name: (-len(name), name))
    food_pattern = "(?:" + "|".join(map(re.escape, names)) + ")" if names else None
    mapped = _rewrite(text, food_pattern)
    issues = [(issue, mapped.original_span(issue.start, issue.end)) for issue in _span_issues(mapped.text, food_pattern)]
    chars = list(mapped.text)
    for issue, _ in issues:
        chars[issue.start:issue.end] = " " * (issue.end - issue.start)
    mapped = _finish_rewrite(Normalized("".join(chars), mapped.spans, True))
    if not mapped.text.strip():
        result = UnderstoodRequest(parser_version=VERSION, clarifications=[
            Clarification(field=field, reason="MISSING") for field in ("budget", "servings")])
    else:
        result = parse_v6(mapped.text, ingredients)
        _remap(result, mapped, text)
    for issue, (start, end) in issues:
        if issue.field in {"budget", "servings", "meal_count", "planning_days", "preparation_minutes"}:
            setattr(result, issue.field, None)
            result.evidence = [item for item in result.evidence if item.field != issue.field]
        result.clarifications = [item for item in result.clarifications
                                 if not (item.field == issue.field and item.reason == "MISSING")]
        check = Clarification(field=issue.field, reason=issue.reason)
        if check not in result.clarifications:
            result.clarifications.append(check)
        mention = Observation(field=issue.field, value=text[start:end], strength="HARD", start=start, end=end)
        if mention not in result.unresolved_mentions:
            result.unresolved_mentions.append(mention)
        if issue.field == "allergies":
            result.allergy_statement = "CONFLICT" if result.allergy_statement == "USER_STATED_NONE" else "UNRESOLVED"
        result.outcome = "NEEDS_CLARIFICATION"
    result.parser_version = VERSION
    return result
