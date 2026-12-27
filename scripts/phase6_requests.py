"""Make request cases with known answers from sentence patterns, and run the current request parser on them.

    uv --directory ai-service run --locked python ../scripts/phase6_requests.py --patterns ../docs/evaluation/phase6/request-patterns-development.json

A pattern is one sentence with slots, the facts it states and the outcome it should have. The answer follows from the
pattern, so nobody labels anything, and the result says how the parser handles these sentences, not how customers write.
Development patterns are public. The patterns of the protected test are kept outside Git, and this tool prints counts only.
"""
import argparse
import json
import platform
import random
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "ai-service"), str(ROOT / "scripts")]
from phase6_evaluation import render, score_nlp, write_new  # noqa: E402

FIELDS = ("budget", "servings", "preferred_ingredients", "required_ingredients", "excluded_ingredients", "dietary_requirements",
          "allergies", "meal_count", "preparation_minutes", "planning_days")
EMPTY = (None, [], "")


def cases(patterns, seed, each):
    """Fill every pattern up to `each` times, without repeating a sentence. {food} slots take different foods."""
    rows, foods, seen = [], patterns["foods"], set()
    for number, pattern in enumerate(patterns["patterns"], 1):
        for turn in range(each):
            rng = random.Random(f"{seed}:{number}:{turn}")
            chosen = rng.sample(sorted(foods), 3)
            values = {"rm": str(rng.choice((12, 18, 25, 40, 65))), "n": str(rng.randint(2, 6)), "min": str(rng.choice((15, 20, 35, 45)))}
            language = pattern["language"]
            words = {f"food{index}": foods[name]["ms" if language == "ms" else "en"] for index, name in enumerate(chosen, 1)}

            def fill(value):
                if isinstance(value, list):
                    return sorted(fill(item) for item in value)
                if value == "{rm}":
                    return f"{int(values['rm']):.2f}"
                if value in ("{n}", "{min}"):
                    return int(values[value[1:-1]])
                return chosen[int(value[5]) - 1] if isinstance(value, str) and value.startswith("{food") else value
            expected = {"outcome": pattern["outcome"], "fields": {key: fill(value) for key, value in pattern["fields"].items()},
                        "mustAsk": pattern.get("mustAsk", False)}
            if "never" in pattern:
                expected["never"] = {key: fill(value) for key, value in pattern["never"].items()}
            text = pattern["text"].format(**values, **words)
            if text in seen:
                continue
            seen.add(text)
            rows.append({"id": f"R{number:03d}-{turn + 1}", "text": text, "language": language,
                         "category": pattern["category"], "expected": expected, "origin": "GENERATED_FROM_PATTERN"})
    unknown = {name for row in rows for name in row["expected"]["fields"]} - set(FIELDS)
    if unknown:
        raise ValueError(f"Unknown fields: {sorted(unknown)}")
    return rows


def parse(patterns, rows):
    from app.snapshot import Ingredient
    from app.understanding import understand_request
    known = [Ingredient(id=f"30000000-0000-4000-8000-{number:012d}", name=name, aliases=[])
             for number, name in enumerate(sorted(patterns["foods"]), 1)]
    answers = {}
    for row in rows:
        started = time.perf_counter()
        found = understand_request(row["text"], known)
        elapsed = (time.perf_counter() - started) * 1000
        values = found.model_dump(include=set(FIELDS))
        answers[row["id"]] = {"id": row["id"], "ms": elapsed, "answer": {
            "outcome": found.outcome, "fields": {key: value for key, value in values.items() if value not in EMPTY}}}
    return answers


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--patterns", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=6)
    parser.add_argument("--each", type=int, default=2)
    parser.add_argument("--save-cases", type=Path, help="write the cases to this new private file and do not run the parser")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    patterns = json.loads(args.patterns.read_text(encoding="utf-8"))
    rows = cases(patterns, args.seed, args.each)
    if args.save_cases:
        write_new(args.save_cases, rows)
        print(f"{len(rows)} cases from {len(patterns['patterns'])} patterns: {dict(Counter(row['language'] for row in rows))}")
        return 0
    from app.understanding import UnderstoodRequest
    metrics, _ = score_nlp(rows, parse(patterns, rows))
    report = {"evidence": "SYNTHETIC_DEVELOPMENT", "parser": UnderstoodRequest().parser_version, "patterns": len(patterns["patterns"]),
              "cases": len(rows), "seed": args.seed, "python": platform.python_version(), **metrics}
    if args.out:
        write_new(args.out, report)
    print(render(report), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
