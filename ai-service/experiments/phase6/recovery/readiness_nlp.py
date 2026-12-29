"""Compare V5 and both V7 candidates on new disclosed development requests."""
import argparse
import sys
from pathlib import Path
from time import perf_counter
from uuid import UUID

from infer import read
from splits import hash_file, write_json

ROOT = Path(__file__).resolve().parents[4]
CASES = ROOT / "docs/evaluation/phase6/readiness-request-cases.json"
sys.path[:0] = [str(ROOT / "ai-service"), str(ROOT / "scripts")]
from app.snapshot import Ingredient
from app.understanding_v5 import understand_request as v5
from app.understanding_v7 import understand_request as v7
from app.understanding_v7_2 import understand_request as v7_2
from phase6_evaluation import paired, score_nlp
from phase6_requests import EMPTY, FIELDS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    source = read(CASES)
    foods = [Ingredient(id=UUID(int=i), name=name, aliases=aliases)
             for i, (name, aliases) in enumerate(source["foods"].items(), 1)]
    rows = [{"id": str(i), "language": language, "category": category, "text": text,
             "expected": {"outcome": outcome, "fields": fields, "mustAsk": outcome == "NEEDS_CLARIFICATION"}}
            for i, (language, category, text, outcome, fields) in enumerate(source["cases"])]
    report, correctness = {}, {}
    for name, method in (("v5", v5), ("v7-dev1", v7), ("v7-dev2", v7_2)):
        answers = {}
        for row in rows:
            start = perf_counter()
            result = method(row["text"], foods)
            fields = result.model_dump(include=set(FIELDS))
            answers[row["id"]] = {"ms": (perf_counter() - start) * 1000,
                                   "answer": {"outcome": result.outcome,
                                              "fields": {key: value for key, value in fields.items() if value not in EMPTY}}}
        report[name], correctness[name] = score_nlp(rows, answers)
        print(name, {key: report[name][key] for key in ("requestsCorrect", "fieldsCorrect", "unsafeReadings")}, flush=True)
    families = sorted({row["category"] for row in rows})
    group_scores = {
        method: {group: sum(scores[row["id"]] for row in rows if row["category"] == group)
                 for group in families} for method, scores in correctness.items()
    }
    write_json(args.out, {"scope": source["scope"], "datasetSha256": hash_file(CASES),
               "v7Dev2Sha256": hash_file(ROOT / "ai-service/app/understanding_v7_2.py"),
               "families": group_scores, "methods": report,
               "pairedVsV5UsesCorrelatedCases": paired(correctness["v7-dev2"], correctness["v5"])})


if __name__ == "__main__":
    main()
