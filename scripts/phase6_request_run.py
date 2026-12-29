"""Run both frozen request parsers on the blind sentences of the Phase 6 request test (QA-001, #43).

    cd ai-service && uv run --locked python ../scripts/phase6_request_run.py --work <the folder that `open` made>

Reads inputs.jsonl, which holds sentences without answers, and writes one <name>.jsonl per parser next to it. It needs no
model file and no network. Only the evaluation owner runs it on closed sentences; developers use public ones.
"""
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.parser_selection import parse_request  # noqa: E402
from app.snapshot import Ingredient  # noqa: E402
from app.understanding import _understand_english  # noqa: E402

VOCABULARY = ROOT / "docs" / "evaluation" / "phase6" / "request-patterns-development.json"
CANDIDATE = "en-ms-grammar-v5-dev1"
METHODS = {"phase5-english-parser": _understand_english,
           CANDIDATE: lambda text, foods: parse_request(text, foods, candidate=CANDIDATE)}
FIELDS = ("budget", "servings", "preferred_ingredients", "required_ingredients", "excluded_ingredients",
          "dietary_requirements", "allergies", "meal_count", "preparation_minutes", "planning_days")


def vocabulary():
    names = json.loads(VOCABULARY.read_text(encoding="utf-8"))["foods"]
    return [Ingredient(id=UUID(int=number), name=name, aliases=[]) for number, name in enumerate(sorted(names), 1)]


def answer(method, text, foods):
    parsed = method(text, foods)
    values = {field: getattr(parsed, field) for field in FIELDS}
    return {"outcome": parsed.outcome, "fields": {name: value for name, value in values.items() if value not in (None, [], "")}}


def run(work):
    rows = [json.loads(line) for line in (work / "inputs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(set(row) != {"id", "text"} for row in rows):
        raise ValueError("Only sentences with an id are accepted, never answers")
    foods = vocabulary()
    for name, method in METHODS.items():
        with (work / f"{name}.jsonl").open("x", encoding="utf-8", newline="\n") as out:
            for row in rows:
                start = perf_counter()
                found = answer(method, row["text"], foods)
                out.write(json.dumps({"id": row["id"], "answer": found, "ms": (perf_counter() - start) * 1000}) + "\n")
        print(f"{name}: {len(rows)} sentences")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, required=True)
    run(parser.parse_args().work)
