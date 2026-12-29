"""New public synthetic low-budget cases against an exhaustive cost reference."""
import json
import random
import subprocess
import sys
import time
import types
from dataclasses import replace
from pathlib import Path

import phase6_invariants as cases
from app.planning import plan_meals


def main():
    baseline = types.ModuleType('budget_baseline')
    sys.modules[baseline.__name__] = baseline
    exec(compile(subprocess.check_output(['git', 'show', '5d135e4:ai-service/app/planning.py'], text=True),
                 '5d135e4:planning.py', 'exec'), baseline.__dict__)
    rows = []
    for size in (3, 5, 8):
        for number in range(6):
            case = cases.large_world(random.Random(f'20261229:budget-proof:{size}:{number}'), size)
            request = replace(case['request'], budget_cents=1)
            oracle = cases.plan_oracle(case, request, (), (), case['storage'])
            row = dict(recipes=size, case=number, oracleMinimum=oracle, budget=1)
            for name, planner in [('baseline', baseline.plan_meals), ('current', plan_meals)]:
                start = time.perf_counter()
                result = planner(cases.graph_of(case), request, (), case['storage'])
                row[name] = dict(outcome=result.outcome, complete=result.complete,
                    minimum=result.minimum_feasible_cents, reasons=result.reasons,
                    milliseconds=1000 * (time.perf_counter() - start))
                assert not result.plan
                assert result.outcome != 'INFEASIBLE' or oracle is None or oracle > 1
            rows.append(row)
    report = dict(evidence='SYNTHETIC_DEVELOPMENT', baseline='5d135e4', cases=rows)
    path = Path(sys.argv[1])
    with path.open('x', encoding='utf-8') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    print(json.dumps({name: {outcome: sum(row[name]['outcome'] == outcome for row in rows)
        for outcome in ('INFEASIBLE', 'INCOMPLETE')} for name in ('baseline', 'current')}, indent=2))


if __name__ == '__main__':
    main()
