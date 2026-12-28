"""Versioned public development scoring and independent blind adapter."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.parser_selection import LIVE_PARSER, PARSERS, parse_request
from app.snapshot import Ingredient

DIRECTORY = ROOT / "docs/evaluation/phase6/parser-safety-v1"
FIELDS = ("budget", "servings", "preferred_ingredients", "required_ingredients",
          "excluded_ingredients", "dietary_requirements", "allergies", "preparation_minutes", "planning_days", "pantry")


def knowledge(names):
    return [Ingredient(id=UUID(int=i), name=name, aliases=[]) for i, name in enumerate(sorted(names), 1)]


def assess(path, candidate):
    data = json.loads(path.read_text(encoding="utf-8"))
    ingredients = knowledge(data["ingredients"])
    totals = dict(wholeCorrect=0, fieldsCorrect=0, missed=0, extra=0, incorrect=0, unsafe=0)
    rows = []
    for case in data["cases"]:
        parsed = parse_request(case["text"], ingredients, candidate=candidate)
        actual = parsed.model_dump()
        expected = case["expected"]
        counts = dict(fieldsCorrect=0, missed=0, extra=0, incorrect=0)
        for field in FIELDS:
            truth, value = expected.get(field), actual[field]
            if truth == value and truth not in (None, []):
                counts["fieldsCorrect"] += 1
            elif truth in (None, []) and value not in (None, []):
                counts["extra"] += 1
            elif truth not in (None, []) and value in (None, []):
                counts["missed"] += 1
            elif truth not in (None, []) and truth != value:
                counts["incorrect"] += 1
        unsafe = bool(set(case.get("neverPrefer", [])) & set(parsed.preferred_ingredients)) or (
            expected["outcome"] == "NEEDS_CLARIFICATION" and parsed.outcome == "PARSED")
        correct = parsed.outcome == expected["outcome"] and not any(counts[k] for k in ("missed", "extra", "incorrect"))
        for key, value in counts.items():
            totals[key] += value
        totals["unsafe"] += unsafe
        totals["wholeCorrect"] += correct
        rows.append({"id": case["id"], "outcome": parsed.outcome, "correct": correct, "unsafe": unsafe, **counts})
    return {"candidate": candidate, "requests": len(rows), **totals, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("benchmark", "predict"))
    parser.add_argument("--candidate", choices=PARSERS)
    parser.add_argument("--inputs", type=Path, default=DIRECTORY / "cases.json")
    parser.add_argument("--knowledge", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output path")
    if args.command == "benchmark":
        receipt = {"scope": "Original exposed and synthetic development controls. No independent acceptance.",
                   "inputsSha256": hashlib.sha256(args.inputs.read_bytes()).hexdigest(),
                   "methods": [assess(args.inputs, version) for version in ("en-ms-grammar-v3-dev1", args.candidate or LIVE_PARSER)]}
        result = json.dumps(receipt, indent=2) + "\n"
    else:
        if args.knowledge is None or args.candidate is None:
            parser.error("Choose an explicit candidate and provide the frozen public vocabulary")
        from time import perf_counter
        ingredients = knowledge(json.loads(args.knowledge.read_text(encoding="utf-8"))["foods"])
        rows = [json.loads(line) for line in args.inputs.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows or len(rows) > 10000 or any(set(row) != {"id", "text"} for row in rows) or len({row["id"] for row in rows}) != len(rows):
            parser.error("Expected bounded blind id/text rows with unique IDs")
        predictions = []
        for row in rows:
            start = perf_counter()
            parsed = parse_request(row["text"], ingredients, candidate=args.candidate)
            fields = (*FIELDS[:-1], "meal_count")
            predictions.append({"id": row["id"], "ms": (perf_counter() - start) * 1000,
                                "answer": {"outcome": parsed.outcome, "fields": {
                                    key: getattr(parsed, key) for key in fields if getattr(parsed, key) not in (None, [])}}})
        result = "".join(json.dumps(row) + "\n" for row in predictions)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        output.write(result)


if __name__ == "__main__":
    main()
