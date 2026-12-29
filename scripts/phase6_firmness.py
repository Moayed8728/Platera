"""How many wrong test answers would change each rule's result (amendment 3, AI-ONLY-AMENDMENT.md). It changes no decision.

    python scripts/phase6_firmness.py --results docs/evaluation/phase6/matching-results.json

Reads only the counts of a scored test. "wrongAnswersToChange" is the smallest number of cases whose test answer would have to
be wrong, all in the least lucky way. Few means that the result is not firm, because nobody checked the answers by hand.
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase6_evaluation import PROTOCOL, load, render  # noqa: E402


def better(this, other):
    total = this + other
    tail = sum(math.comb(total, k) for k in range(min(this, other) + 1)) / 2 ** total if total else 1.0
    return this > other and 2 * tail < 0.05


def for_rate(rule, count, total):
    def met(value):
        return value / total >= rule["value"] if rule["at"] == "least" else value / total <= rule["value"]
    return next((step for step in range(1, total + 1) if any(0 <= value <= total and met(value) != met(count) for value in (count - step, count + step))), None)


def for_comparison(this, other):
    """One wrong test answer can move a case from one side of the comparison to the other."""
    start, step = better(this, other), 0
    while better(this, other) == start and step < 10_000:
        step += 1
        this, other = (this - 1, other + 1) if start else (this + 1, max(0, other - 1))
    return step


def firmness(rules, report):
    result = {}
    for name, decision in report["decisions"].items():
        result[name] = []
        for rule, found in zip(rules["criteria"], decision["rules"]):
            if rule["metric"] == "betterThanBestSimpleMethod":
                steps = [(better(item["onlyThis"], item["onlyOther"]), for_comparison(item["onlyThis"], item["onlyOther"])) for item in found["measured"].values()]
                # met needs every comparison, so one flip is enough to lose it and all failed ones have to flip to win it
                number = min(step for _, step in steps) if found["met"] else sum(step for good, step in steps if not good)
            else:
                measured = report["methods"][name][rule["metric"]]
                number = for_rate(rule, measured["count"], measured["of"]) if measured["of"] else None
            result[name].append({"rule": rule["id"], "met": found["met"], "wrongAnswersToChange": number})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, required=True)
    report = load(parser.parse_args(argv).results)
    print(render(firmness(load(PROTOCOL)["studies"][report["study"]], report)), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
