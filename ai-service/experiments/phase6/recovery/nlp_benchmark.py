"""Use the frozen scorer on disclosed development cases only."""
import argparse
import json
import sys
import time
from pathlib import Path
from uuid import UUID

from splits import hash_file, write_json

ROOT = Path(__file__).resolve().parents[4]
PATTERNS = ROOT / "docs/evaluation/phase6/request-patterns-development.json"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "ai-service")]
from app.snapshot import Ingredient
from app.understanding_v5 import understand_request as v5
from app.understanding_v6 import understand_request as v6
from app.understanding_v7 import understand_request as v7
from app.understanding_v7_2 import understand_request as v7_2
from phase6_evaluation import paired, score_nlp
from phase6_requests import EMPTY, FIELDS, cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    value = json.loads(PATTERNS.read_bytes())
    rows = cases(value, seed=6, each=2)
    foods = [Ingredient(id=UUID(int=index), name=name, aliases=[])
             for index, name in enumerate(sorted(value["foods"]), 1)]
    report, decisions = {}, {}
    for name, method in (("v5", v5), ("v6", v6), ("v7", v7), ("v7-dev2", v7_2)):
        predictions = {}
        for row in rows:
            start = time.perf_counter()
            result = method(row["text"], foods)
            ms = (time.perf_counter() - start) * 1000
            extracted = result.model_dump(include=set(FIELDS))
            predictions[row["id"]] = {"ms": ms, "answer": {"outcome": result.outcome,
                "fields": {key: val for key, val in extracted.items() if val not in EMPTY}}}
        report[name], decisions[name] = score_nlp(rows, predictions)
    write_json(args.out, {"scope": "Previously exposed public synthetic patterns; regression only",
               "patternsSha256": hash_file(PATTERNS), "patterns": len(value["patterns"]),
               "requests": len(rows), "methods": report, "pairedVsV5Unadjusted": paired(decisions["v7"], decisions["v5"]),
               "v7Sha256": hash_file(ROOT / "ai-service/app/understanding_v7.py")})


if __name__ == "__main__":
    main()
