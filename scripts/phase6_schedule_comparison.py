"""Compare public synthetic planning with commit 1408da2 and an exhaustive oracle."""
import argparse
import json
import random
import statistics
import subprocess
import sys
import time
import types
from collections import Counter
from pathlib import Path

import phase6_invariants as cases
from app.planning import plan_meals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    baseline = types.ModuleType('planning_baseline')
    sys.modules[baseline.__name__] = baseline
    source = subprocess.check_output(
        ['git', 'show', '1408da2:ai-service/app/planning.py'], text=True)
    exec(compile(source, '1408da2:planning.py', 'exec'), baseline.__dict__)
    counts = {name: Counter() for name in ('baseline', 'current')}
    timings = {name: [] for name in counts}
    misses = []
    for seed in (20270113, 20261229):
        for size in (3, 5, 8):
            for number in range(60):
                case = cases.large_world(random.Random(f'{seed}:large:{size}:{number}'), size)
                request = case['request']
                graph = cases.graph_of(case)
                least = cases.plan_oracle(case, request, (), (), case['storage'])
                exists = least is not None and least <= request.budget_cents
                for name, planner in (('baseline', baseline.plan_meals), ('current', plan_meals)):
                    start = time.perf_counter()
                    result = planner(graph, request, (), case['storage'], limits=cases.LIMITS)
                    timings[name].append(1000 * (time.perf_counter() - start))
                    counts[name]['feasible'] += exists
                    counts[name]['found'] += bool(result.plan)
                    counts[name]['optimal'] += bool(result.plan) and result.plan.basket.cost_cents == least
                    counts[name]['missed'] += exists and not result.plan
                    counts[name]['brokenRules'] += len(cases.outcome_problems(
                        case, request, (), (), case['storage'], result))
                    if exists and not result.plan:
                        misses.append(dict(seed=seed, recipes=size, case=number,
                                           implementation=name, outcome=result.outcome,
                                           complete=result.complete, reasons=result.reasons))
    report = dict(evidence='SYNTHETIC_DEVELOPMENT', baseline='1408da2',
                  limits=dict(states=cases.LIMITS.maximum_states, seconds=cases.LIMITS.maximum_seconds),
                  kitchens=360, results=counts, misses=misses)
    report['latencyMs'] = {name: dict(p50=statistics.median(values),
        p95=sorted(values)[int(len(values) * .95) - 1], maximum=max(values))
        for name, values in timings.items()}
    with args.out.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'misses'}, indent=2))
    return int(any(row['brokenRules'] for row in counts.values()))


if __name__ == '__main__':
    raise SystemExit(main())
