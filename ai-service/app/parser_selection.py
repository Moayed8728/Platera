"""Explicit candidate registry shared by live reasoning and offline evaluation."""
from app.understanding import understand_request as original
from app.understanding_v3 import VERSION as V3, understand_request as v3
from app.understanding_v4 import VERSION as V4, understand_request as v4
from app.understanding_v5 import VERSION as V5, understand_request as v5

LIVE_PARSER = V5
PARSERS = {"english-malay-parser": original, V3: v3, V4: v4, V5: v5}


def parse_request(text, ingredients, *, candidate=LIVE_PARSER):
    return PARSERS[candidate](text, ingredients)
