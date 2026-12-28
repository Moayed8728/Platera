"""Explicit candidate registry shared by live reasoning and offline evaluation."""
from app.understanding import understand_request as original
from app.understanding_v3 import VERSION as V3, understand_request as v3
from app.understanding_v4 import VERSION as V4, understand_request as v4

LIVE_PARSER = V4
PARSERS = {"english-malay-parser": original, V3: v3, V4: v4}


def parse_request(text, ingredients, *, candidate=LIVE_PARSER):
    return PARSERS[candidate](text, ingredients)
