"""Versioned grammar development benchmark/isolated blind-input adapter.

Only public development patterns are used by `benchmark`. Model developers must
never call `predict` on protected inputs; only Elnamla may do so after an approved
one-time opening with this separately declared candidate. No memory or training.
"""
import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ai-service"), str(ROOT / "scripts")]
from app.snapshot import Ingredient
from app.understanding_v3 import VERSION, understand_request
from phase6_requests import cases, FIELDS, EMPTY
from phase6_evaluation import score_nlp


def predict(rows, foods):
    known = [Ingredient(id=f"30000000-0000-4000-8000-{i:012d}", name=name, aliases=[])
             for i, name in enumerate(sorted(foods), 1)]
    for row in rows:
        started = time.perf_counter()
        parsed = understand_request(row["text"], known)
        yield {"id": row["id"], "ms": (time.perf_counter() - started) * 1000,
               "answer": {"outcome": parsed.outcome,
                          "fields": {field: getattr(parsed, field) for field in FIELDS if getattr(parsed, field) not in EMPTY}}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument("--patterns", type=Path, required=True)
    benchmark.add_argument("--baseline", type=Path, required=True, help="Existing receipt, never rerun the frozen study")
    benchmark.add_argument("--seed", type=int, default=6)
    benchmark.add_argument("--each", type=int, default=2)
    benchmark.add_argument("--out", type=Path, required=True)
    inference = sub.add_parser("predict")
    inference.add_argument("--inputs", type=Path, required=True)
    inference.add_argument("--knowledge", type=Path, required=True, help="Fixed PUBLIC pattern vocabulary, not labels")
    inference.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite evidence/predictions")
    if args.command == "benchmark":
        patterns = json.loads(args.patterns.read_text())
        rows = cases(patterns, args.seed, args.each)
        found = {r["id"]: r for r in predict(rows, patterns["foods"])}
        metrics, _ = score_nlp(rows, found)
        baseline = json.loads(args.baseline.read_text())
        if (baseline["cases"], baseline["seed"], baseline["patterns"]) != (len(rows), args.seed, len(patterns["patterns"])):
            p.error("Baseline receipt does not name the same public pattern scenario set")
        result = {"evidence": "AI_ASSISTED_SYNTHETIC_DEVELOPMENT_NOT_INDEPENDENT", "parser": VERSION,
                  "cases": len(rows), "patterns": len(patterns["patterns"]), "seed": args.seed,
                  "method": "Development patterns inspected while refining grammar; not an unseen test. Two conservative negated-diet clarifications disagree with pattern expectations.",
                  "python": platform.python_version(), "protectedDataUsed": False, "memoryStored": False,
                  "baselineReusedNotRerun": {"path": str(args.baseline).replace("\\", "/"), "sha256": hashlib.sha256(args.baseline.read_bytes()).hexdigest(),
                                             "metrics": {k: baseline[k] for k in ("requestsCorrect", "fieldsCorrect", "fieldsInvented", "unsafeReadings")}},
                  "sourceSha256": {str(s.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(s.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                                   for s in (Path(__file__), ROOT / "ai-service/app/understanding_v3.py", ROOT / "ai-service/app/understanding.py", ROOT / "ai-service/app/request_language.py")},
                  **metrics}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(result, out, indent=2); out.write("\n")
        print(json.dumps({key: result[key] for key in ("parser", "requestsCorrect", "fieldsCorrect", "fieldsInvented", "unsafeReadings")}))
    else:
        vocabulary = json.loads(args.knowledge.read_text())["foods"]
        rows = [json.loads(line) for line in args.inputs.read_text().splitlines() if line.strip()]
        if not rows or len(rows) > 10000 or any(set(r) != {"id", "text"} for r in rows) or len({r["id"] for r in rows}) != len(rows):
            p.error("Blind id/text rows with unique references required; no labels accepted")
        answers = list(predict(rows, vocabulary))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as out:
            for row in answers:
                out.write(json.dumps(row) + "\n")
        print(json.dumps({"parser": VERSION, "casesWritten": len(answers), "memoryStored": False}))


if __name__ == "__main__":
    main()
