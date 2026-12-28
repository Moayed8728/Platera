"""Bounded English/Malay lexical normalization with original-text span provenance.

This is a disclosed deterministic grammar, not unrestricted translation or semantic
safety certification. Unrecognized words survive and therefore require clarification.
"""
from dataclasses import dataclass
import re

PHRASES = {
    "must use": "must use", "use": "using",
    "saya alah kepada": "allergic to", "alah kepada": "allergic to",
    "saya tidak mahu": "without", "saya tak mahu": "without", "tidak mahu": "without",
    "tak mahu": "without", "tak nak": "without", "jangan letak": "without", "jangan guna": "without",
    "makan tengah hari": "lunch", "makan malam": "dinner", "sarapan": "breakfast",
    "saya sudah ada": "i have", "saya ada": "i have", "saya mahu": "i want",
    "mesti gunakan": "must use", "mesti guna": "must use", "alergi kepada": "allergic to",
    "tiada alahan": "no allergies", "kurang daripada": "less than", "sekurang kurangnya": "at least",
    "bajet": "budget", "untuk": "for", "orang": "people", "seorang": "one people",
    "hidangan": "servings", "tanpa": "without", "elakkan": "avoid", "jangan": "avoid",
    "gunakan": "using", "guna": "using", "dengan": "with", "dan": "and",
    "mahu": "want", "minit": "minutes", "jam": "hours", "hari": "days",
    "alahan": "allergy", "alergi": "allergic", "pantri": "pantry", "dalam": "within",
    "makanan laut": "seafood", "tidak": "not", "bukan": "not", "satu": "one", "dua": "two", "tiga": "three",
    "empat": "four", "lima": "five", "enam": "six", "tujuh": "seven", "lapan": "eight",
    "sembilan": "nine", "sepuluh": "ten",
}
INGREDIENT_PHRASES = {"dada ayam": "chicken breast", "brokoli": "broccoli", "kubis bunga": "cauliflower",
                      "kacang tanah": "peanut", "telur": "egg", "susu": "milk", "tauhu": "tofu", "beras": "rice", "udang": "prawn"}


@dataclass(frozen=True)
class Normalized:
    text: str
    spans: tuple[tuple[int, int], ...]
    changed: bool

    def original_span(self, start, end):
        if not 0 <= start < end <= len(self.spans):
            raise ValueError("Invalid normalized observation span")
        return self.spans[start][0], self.spans[end - 1][1]


def normalize_request(text, ingredients=()):
    phrases = dict(PHRASES)
    known = {item.name.casefold() for item in ingredients}
    phrases.update({source: target for source, target in INGREDIENT_PHRASES.items() if target in known})
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(p) for p in sorted(phrases, key=len, reverse=True)) + r")(?!\w)", re.I)
    chunks, spans, end = [], [], 0
    for match in pattern.finditer(text):
        chunks.append(text[end:match.start()])
        spans.extend((i, i + 1) for i in range(end, match.start()))
        replacement = phrases.get(match.group().casefold(), match.group())
        chunks.append(replacement)
        spans.extend([match.span()] * len(replacement))
        end = match.end()
    chunks.append(text[end:])
    spans.extend((i, i + 1) for i in range(end, len(text)))
    normalized = "".join(chunks)
    return Normalized(normalized, tuple(spans), normalized != text)
