"""Evaluate the frozen V8 and approved Phase 5 baseline on authorized blind inputs."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.understanding import _understand_english
from app.understanding_v8 import VERSION, understand_request
from phase6_request_run_v6 import answer, vocabulary


def verify_package():
    path = ROOT / "candidate-manifest.json"
    if not path.is_file():
        raise ValueError("Run from the verified, frozen reviewer package")
    manifest = json.loads(path.read_bytes())
    if manifest["candidate"] != VERSION:
        raise ValueError("Candidate identifier differs from the package manifest")
    for entry, expected in manifest["sha256"].items():
        target = (ROOT / entry).resolve()
        if not target.is_relative_to(ROOT) or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {entry}")
    return VERSION


def run(work):
    verify_package()
    rows = [json.loads(line) for line in (work / "inputs.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if (not rows or any(not isinstance(row, dict) or set(row) != {"id", "text"} or
                        not isinstance(row["id"], str) or not row["id"] or not isinstance(row["text"], str) for row in rows)
            or len({row["id"] for row in rows}) != len(rows)):
        raise ValueError("Expected unique blind input identifiers and text, with no reference answers")
    methods = {"phase5-english-parser": _understand_english, VERSION: understand_request}
    paths = {name: work / f"{name}.jsonl" for name in methods}
    if any(path.exists() for path in paths.values()):
        raise FileExistsError("A prediction receipt exists in this blind workspace")
    foods = vocabulary()
    for name, method in methods.items():
        with paths[name].open("x", encoding="utf-8", newline="\n") as file:
            for row in rows:
                start = perf_counter_ns()
                found = answer(method, row["text"], foods)
                elapsed = (perf_counter_ns() - start) / 1_000_000
                file.write(json.dumps({"id": row["id"], "answer": found, "ms": elapsed}) + "\n")
        print(f"{name}: {len(rows)} sentences")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--verify", action="store_true")
    group.add_argument("--work", type=Path)
    options = parser.parse_args()
    if options.verify:
        print(verify_package())
    else:
        run(options.work)
