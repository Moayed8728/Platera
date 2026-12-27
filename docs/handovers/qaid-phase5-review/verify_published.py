"""Recount Omar Qaid's published journey results and compare them with the consolidated report.

Reads committed development evidence only. Runs no experiment and prints no case label.
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
JOURNEYS = ROOT / "docs/evaluation/customer-journeys"


def count(rows):
    rows = list(rows)
    return sum(rows), len(rows)


def recount(records):
    journeys = [row for row in records if row["group"] != "language"]
    checks = [check for row in journeys for check in row["checks"]]
    named = lambda name: count(check["pass"] for check in checks if check["check"] == name)  # noqa: E731
    good = lambda rows: count(all(check["pass"] for check in row["checks"]) for row in rows)  # noqa: E731
    return {"shared sentences": good(row for row in records if row["group"] == "language"),
            "correct baskets": named("basket satisfies the fixture"), "quote imports": named("quote imported"),
            "checkouts": named("order placed"), "feasible journeys": good(row for row in journeys if row["feasible"]),
            "refusals": good(row for row in journeys if not row["feasible"])}


def search(records):
    totals = Counter()
    for row in records:
        methods = {item["method"]: item for item in row["record"].get("search", ())}
        if not methods or methods["exhaustive"]["costCents"] is None:
            continue
        totals["solvable"] += 1
        for name, item in methods.items():
            totals[name, "found"] += item["costCents"] is not None
            totals[name, "cheapest"] += item["costCents"] == methods["exhaustive"]["costCents"]
    return totals


def main():
    records = json.loads((JOURNEYS / "results.json").read_text(encoding="utf-8"))["records"]
    report = (ROOT / "docs/evaluation/phase5/REPORT.md").read_text(encoding="utf-8")
    section = report[report.index("**Omar Qaid:**"):report.index("**Garrah Thabit:**")]
    wrong = 0
    for name, (passed, total) in recount(records).items():
        same = re.search(rf"(?<!\d){passed}/{total}(?!\d)", section) is not None
        wrong += not same
        print(f"{'same     ' if same else 'DIFFERENT'} {name}: {passed}/{total}")
    infrastructure = sum(row["failureCategory"] == "INFRASTRUCTURE" for row in records)
    same = infrastructure == 0 and f"zero infrastructure failures in {len(records)} checks" in section
    wrong += not same
    print(f"{'same     ' if same else 'DIFFERENT'} infrastructure failures: {infrastructure} of {len(records)} cases")
    totals = search(records)
    print(f"Search, {totals['solvable']} solvable shops:", "; ".join(
        f"{name} found {totals[name, 'found']}, cheapest {totals[name, 'cheapest']}"
        for name in ("exhaustive", "greedy", "astar", "branch_and_bound")))
    print("Search comparison mentioned in the consolidated section:", "yes" if "greedy" in section.lower() else "NO")
    return wrong


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
