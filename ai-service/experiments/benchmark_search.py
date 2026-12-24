"""Small synthetic search comparison with a separate Cartesian-product oracle."""

import argparse
import hashlib
import itertools
import json
import random
from pathlib import Path

from app.knowledge import KnowledgeGraph
from app.search import search_basket
from app.snapshot import Snapshot


def run():
    rng = random.Random(20261225)
    source_path = Path(__file__).parents[1] / "tests/fixtures/phase2_snapshot.json"
    cases = []
    for index in range(20):
        source = json.loads(source_path.read_text())
        need = rng.randint(1, 8)
        source["recipes"][0]["ingredients"] = [dict(source["recipes"][0]["ingredients"][0], quantity=str(need))]
        offers, quantities, prices, stocks = [], [], [], []
        for item in range(3):
            quantity, price, stock = rng.randint(1, 6), rng.randint(1, 10), rng.randint(1, 4)
            quantities.append(quantity)
            prices.append(price * 100)
            stocks.append(stock)
            offers.append(dict(source["listings"][0], id=f"50000000-0000-4000-8000-{item + 1:012d}",
                               productId=f"40000000-0000-4000-8000-{item + 1:012d}",
                               packageQuantity=str(quantity), discountedPrice=f"{price}.00", availablePackages=stock))
        source["listings"] = offers
        graph = KnowledgeGraph(Snapshot.model_validate(source))
        derived = graph.derive(next(iter(graph.recipes)), 2)
        costs = [sum(n * price for n, price in zip(counts, prices, strict=True))
                 for counts in itertools.product(*(range(stock + 1) for stock in stocks))
                 if sum(n * q for n, q in zip(counts, quantities, strict=True)) >= need]
        oracle = min(costs) if costs else None
        result = {"id": f"synthetic-{index:02d}", "requiredGrams": need, "packageGrams": quantities,
                  "pricesCents": prices, "stock": stocks, "oracleCostCents": oracle, "methods": {}}
        for method in ("exhaustive", "greedy", "astar", "branch_and_bound"):
            answer = search_basket(graph, derived, 10000, method=method)
            if method != "greedy" and (not answer.complete or answer.cost_cents != oracle):
                raise AssertionError("Exact method disagrees with independent oracle")
            result["methods"][method] = {"outcome": answer.outcome, "costCents": answer.cost_cents,
                "expandedStates": answer.expanded_states, "packageStates": answer.package_states,
                "seconds": answer.elapsed_seconds, "optimal": answer.optimal,
                "oracleGapCents": answer.cost_cents - oracle if answer.cost_cents is not None and oracle is not None else None}
        cases.append(result)
    return {"purpose": "Original synthetic development comparison, not independent assessed evaluation",
        "seed": 20261225, "astarHeuristic": "h=0 (uniform-cost search)",
        "scope": "Single recipe/store, no dietary restriction; oracle enumerates all stock-bounded package count tuples",
        "sourceSha256": {name: hashlib.sha256((Path(__file__).parents[1] / name).read_bytes()).hexdigest()
                         for name in ("app/search.py", "app/knowledge.py")}, "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite comparison evidence")
    report = run()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("20 oracle comparisons completed for exhaustive, greedy, A*(h=0) and branch-and-bound.")
