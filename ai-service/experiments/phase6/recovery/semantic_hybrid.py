"""Bounded, deterministic ingredient ambiguity and product-role checks."""

import re

from matching import normalize


ALTERNATIVE = re.compile(r"\b(?:or|atau)\b")
PURPOSE = re.compile(r"\b(?:for|untuk)\b")
PRODUCT = re.compile(r"\b(?:shampoo|syampu|conditioner|losyen|lotion|fragrance|pewangi|"
                     r"crisps|kerepek|coklat|chocolate|popcorn|crackers|cookies|biskut|"
                     r"jelly|agar agar|instant (?:mi|mee|noodles)|mi segera)\b")
FORM_GROUPS = (
    ({"liquid", "cecair", "broth"}, {"cube", "kiub", "cubes"}),
    ({"breast", "dada"}, {"thigh", "paha", "peha"}),
    ({"condensed", "pekat"}, {"evaporated", "sejat"}),
    ({"dried", "kering"}, {"fresh", "segar", "hidup"}),
    ({"large", "besar"}, {"small", "kecil", "shallot"}),
)


def alternatives(catalog):
    by_phrase = {}
    for item in catalog:
        for variant in (item["name"], *item["aliases"]):
            text = normalize(variant)
            if len(text) > 2:
                by_phrase.setdefault(text, set()).add(item["id"])
    return sorted(by_phrase.items(), key=lambda item: -len(item[0]))


def mentioned(text, phrases):
    # Prefer the longest explicitly named ingredient(s) within a clause.
    padded = f" {text} "
    matches = [(key, values) for key, values in phrases if f" {key} " in padded]
    if not matches:
        return set()
    limit = len(matches[0][0])
    return {key for name, values in matches if len(name) == limit for key in values}


def check(text, phrases):
    normalized = normalize(text)
    item = PURPOSE.split(normalized, maxsplit=1)[0]
    if PRODUCT.search(item):
        return "NO_MATCH"
    clauses = ALTERNATIVE.split(item, maxsplit=1)
    if len(clauses) == 2:
        a, b = (mentioned(clause.strip(), phrases) for clause in clauses)
        left, right = (set(clause.split()) for clause in clauses)
        if (a and b and a != b) or ((a or b) and any(
                (left & group_one and right & group_two) or (left & group_two and right & group_one)
                for group_one, group_two in FORM_GROUPS)):
            return "ASK"
    return None
