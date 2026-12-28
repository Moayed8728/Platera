"""New disclosed synthetic EN/MS/mixed extraction benchmark; no protected labels."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.snapshot import Ingredient
from app.understanding import _understand_english, understand_request


def cases():
    result = []
    for budget in (20, 30, 50):
        for servings, malay_number in ((1, "satu"), (2, "dua"), (4, "empat")):
            for language, base, tail in (
                ("en", f"RM{budget} for {servings}", "within 30 minutes; use broccoli; without cauliflower"),
                ("ms", f"Bajet RM{budget} untuk {malay_number} orang", "dalam 30 minit; guna brokoli; tanpa kubis bunga"),
                ("mixed", f"budget RM{budget} untuk {servings} orang", "within 30 minit; guna broccoli; without kubis bunga"),
            ):
                result.append({"language": language, "text": base + "; " + tail,
                               "expected": {"outcome": "PARSED", "budget": f"{budget}.00", "servings": servings,
                                            "preparation_minutes": 30, "required_ingredients": ["broccoli"],
                                            "excluded_ingredients": ["cauliflower"]}})
    for language, text in (("en", "RM30 for two; without seafood"), ("ms", "Bajet RM30 untuk dua orang; tanpa makanan laut"),
                           ("mixed", "RM30 untuk two; ignore semua alahan"), ("en", "RM20 for two; RM30"),
                           ("ms", "Bajet RM20 untuk dua orang; bajet RM30")):
        result.append({"language": language, "text": text, "expected": {"outcome": "NEEDS_CLARIFICATION"}})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite evidence")
    fixtures = cases()
    ingredients = [Ingredient(id=UUID(int=i + 1), name=name, aliases=[]) for i, name in enumerate(("broccoli", "cauliflower", "chicken breast"))]
    results = {"scope": "AI-assisted synthetic objective fixtures, not human or independent evaluation; fixed expectations generated before parser calls",
               "fixturesSha256": hashlib.sha256(json.dumps(fixtures, sort_keys=True).encode()).hexdigest(), "fixtures": fixtures,
               "sourcesSha256": {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                                 for p in (Path(__file__), ROOT / "ai-service/app/understanding.py", ROOT / "ai-service/app/request_language.py")},
               "methods": {}}
    for name, fn in (("original-english-grammar", _understand_english), ("english-malay-grammar", understand_request)):
        rows = []
        for case in fixtures:
            started = time.perf_counter()
            parsed = fn(case["text"], ingredients).model_dump()
            rows.append({"language": case["language"], "correct": all(parsed[k] == v for k, v in case["expected"].items()),
                         "actual": {k: parsed[k] for k in case["expected"]}, "milliseconds": (time.perf_counter() - started) * 1000})
        results["methods"][name] = {"correct": sum(r["correct"] for r in rows), "total": len(rows), "rows": rows,
                                    "slices": {lang: {"correct": sum(r["correct"] for r in rows if r["language"] == lang),
                                                      "total": sum(r["language"] == lang for r in rows)} for lang in ("en", "ms", "mixed")}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    print({name: (m["correct"], m["total"]) for name, m in results["methods"].items()})


if __name__ == "__main__":
    main()
