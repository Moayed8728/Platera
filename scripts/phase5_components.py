"""Phase 5 reproducible component replay; never opens protected matching/image sets.

Run with the locked service environment, from the repository root:
  ai-service/.venv/Scripts/python scripts/phase5_components.py --out <new directory>
All reused data are exposed development fixtures; these are not independent scientific scores.
"""
import argparse
import csv
import hashlib
import json
import platform
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ai-service'))
import evaluation_smoke as smoke
import evaluation_harness as harness
from app.snapshot import Ingredient
from app.understanding import understand_request
from app.recommendation import RecommendationSnapshot
from app.workflow import RecommendationCommand, run_workflow

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {'budget', 'servings', 'preparation_minutes', 'preferred_ingredients',
          'excluded_ingredients', 'dietary_requirements', 'allergies'}


def keyword(text, vocabulary):
    """Frozen minimal keyword comparator: RM digits, numeric people, literal canonical names."""
    result = {}
    budget = re.search(r'\bRM\s*(\d+(?:\.\d{1,2})?)', text, re.I)
    people = re.search(r'\b(\d+)\s*(?:people|persons|servings)\b', text, re.I)
    if budget:
        result['budget'] = f'{float(budget[1]):.2f}'
    if people:
        result['servings'] = int(people[1])
    names = sorted(item.name for item in vocabulary if re.search(r'\b'+re.escape(item.name)+r'\b', text, re.I))
    if names:
        result['preferred_ingredients'] = names
    return result


def nlp():
    runs = []
    for relative in ('requests/v0.1/requests.json', 'requests/rephrased-v0.1/requests.json'):
        path = ROOT/'docs/evaluation'/relative
        data = json.loads(path.read_text())
        vocabulary = [Ingredient(id=smoke.rai.uid(3, n), **item) for n, item in enumerate(data['vocabulary'], 1)]
        cases = [{'id': case['id'], 'input': case['text'], 'expected': case.get('fields', {})}
                 for case in data['cases'] if case['expected'] == 'PARSED']
        source = smoke.dataset(data['dataset'], data['version'], path.read_bytes())
        def actual(text):
            result = understand_request(text, vocabulary)
            return {k: sorted(v) if isinstance(v, list) else v for k, v in result.model_dump(include=FIELDS).items()
                    if v not in (None, [])}
        for name, role, function in (('keyword', 'BASELINE', lambda text: keyword(text, vocabulary)),
                                     ('english-rules', 'CANDIDATE', actual)):
            run = harness.run('nlp-extraction', cases, function, evidence='SYNTHETIC_DEVELOPMENT',
                              candidate=smoke.candidate(name, 'phase5-frozen-v1', role), dataset=source)
            runs.append(run)
    return runs


def workflow():
    fixture = json.loads((ROOT/'docs/contracts/fixtures/phase4-recommendations.json').read_text())
    rows = []
    for repeat in range(10):
        for name in ('success', 'infeasible', 'ambiguous', 'contradictory', 'unknown'):
            request = RecommendationSnapshot.model_validate(fixture['snapshot'] | {'text': fixture[name]['text']})
            started = time.perf_counter()
            result, path = run_workflow(RecommendationCommand(request))
            rows.append({'case': name, 'repeat': repeat, 'expected': fixture[name]['outcome'],
                         'actual': result.outcome, 'path': path, 'correct': result.outcome == fixture[name]['outcome'],
                         'ms': (time.perf_counter()-started)*1000})
    return {'evidence': 'SYNTHETIC_DEVELOPMENT', 'records': rows, 'correct': sum(r['correct'] for r in rows),
            'total': len(rows), 'scope': 'Recommendation and clarification routing; remaining nodes covered by focused tests.'}


def clarification():
    """Keep partial field labels out of extraction accuracy; score all available prompt outcomes separately."""
    rows = []
    for relative in ('requests/v0.1/requests.json', 'requests/rephrased-v0.1/requests.json'):
        path = ROOT/'docs/evaluation'/relative
        for row in smoke.rai.request_scenarios(path):
            rows.append({'dataset': relative, **row})
    return {'evidence': 'SYNTHETIC_DEVELOPMENT', 'records': rows, 'correct': sum(r['pass'] for r in rows),
            'total': len(rows), 'labelStatus': 'Existing exposed, AI-assisted labels pending independent review.'}


def paired():
    """Offline paired trials; baseline may violate joint constraints and is never served to customers."""
    import random
    from fractions import Fraction
    from dataclasses import replace
    rng = random.Random(smoke.rai.SEED + 50)
    rows = []
    for number in range(24):
        days = 2 + number % 2
        recipes = (((1, rng.randrange(100, 401, 50)), (2, rng.randrange(100, 401, 50))),)
        offers = smoke.shop(rng, (1, 2))
        graph = smoke.kitchen(offers, recipes)
        times = smoke.meal_times(graph, days)
        request = smoke.PlanningInput(times, 2, 10000)
        started = time.perf_counter()
        joint = smoke.plan_meals(graph, request, (), smoke.stored(graph))
        joint_ms = (time.perf_counter()-started)*1000
        # Independent daily planning repeats the same authoritative initial stock snapshot, intentionally
        # exposing the absence of combined conservation. Aggregate validation is separate and explicit.
        started = time.perf_counter()
        daily = [smoke.search_basket(graph, graph.derive(smoke.UUID(smoke.rai.uid(6, 1)), 2), 10000)
                 for _ in times]
        daily_ms = (time.perf_counter()-started)*1000
        combined = {}
        for answer in daily:
            if answer.cost_cents is not None:
                for listing, count in answer.lines:
                    combined[str(listing)] = combined.get(str(listing), 0) + count
        needs = smoke.total_needs(recipes * days)
        daily_violations = smoke.broken_rules(offers, list(combined.items()), needs, request.budget_cents)
        rows.append({'family': 'joint-vs-independent', 'case': number, 'days': days,
                     'jointOutcome': joint.outcome, 'jointCostCents': joint.plan.basket.cost_cents if joint.plan else None,
                     'jointMs': joint_ms, 'dailyMs': daily_ms,
                     'dailyCostCents': sum(p.cost_cents for p in daily) if all(p.cost_cents is not None for p in daily) else None,
                     'dailyAggregateViolations': daily_violations,
                     'jointViolations': smoke.broken_rules(offers, joint.plan.basket.lines, needs, request.budget_cents)
                         if joint.plan else None})
        if joint.plan:
            change = ('stock', 'price', 'expiry', 'budget', 'pantry')[number % 5]
            changed = [dict(row) for row in offers]
            hit = str(joint.plan.basket.lines[0][0]) if joint.plan.basket.lines else None
            for row in changed:
                if row['id'] == hit:
                    if change in ('stock', 'expiry'):
                        # Fresh authoritative snapshot excludes this depleted/expired listing.
                        row['availablePackages'] = 0
                    elif change == 'price':
                        row['discountedPrice'] = f"{Fraction(row['discountedPrice']) * 2:.2f}"
            changed = [row for row in changed if row['availablePackages'] > 0]
            fresh = smoke.kitchen(changed, recipes)
            budget = 100 if change == 'budget' else 10000
            lots = ()
            if change == 'pantry':
                until = times[-1] + smoke.timedelta(days=1)
                lots = (smoke.PantryLot(smoke.UUID(smoke.rai.uid(7, 1)), smoke.UUID(smoke.rai.uid(3, 1)),
                                        'G', Fraction(200), until, until),)
            started = time.perf_counter()
            repaired = smoke.repair_plan(fresh, joint.plan, lots, smoke.stored(fresh), budget_cents=budget)
            repair_ms = (time.perf_counter()-started)*1000
            started = time.perf_counter()
            regenerated = smoke.plan_meals(fresh, replace(request, budget_cents=budget), lots, smoke.stored(fresh))
            rows.append({'family': 'repair-vs-regeneration', 'case': number, 'mutation': change,
                         'repairOutcome': repaired.proposed.outcome, 'regenerationOutcome': regenerated.outcome,
                         'repairMs': repair_ms, 'regenerationMs': (time.perf_counter()-started)*1000,
                         'repairCostCents': repaired.proposed.plan.basket.cost_cents if repaired.proposed.plan else None,
                         'regenerationCostCents': regenerated.plan.basket.cost_cents if regenerated.plan else None,
                         'repairChangedPackages': sum(abs(after-before) for _, before, after in repaired.package_changes),
                         'expiryScope': 'Expired listing excluded by authoritative snapshot, same as stock; no expiry-reason claim.'})
    for number in range(40):
        graph, choices = smoke.menu(rng)
        ranked = smoke.rai.rank_baskets(graph, choices, 1000).accepted
        weighted = sorted(ranked, key=lambda r: (-r.evaluation.weighted_score, r.identifier))
        rows.append({'family': 'fuzzy-vs-weighted', 'case': number,
                     'fuzzyTop': ranked[0].identifier if ranked else None,
                     'weightedTop': weighted[0].identifier if weighted else None,
                     'oracle': 'None: no independent human suitability labels; report agreement only.'})
    return {'evidence': 'SYNTHETIC_DEVELOPMENT', 'records': rows}


def execute(out):
    if out.exists():
        raise ValueError('Refusing to overwrite an existing evidence directory')
    out.mkdir(parents=True)
    # Freeze all experiment inputs before executing the first component.
    files = [Path(__file__).resolve(), ROOT/'scripts/evaluation_smoke.py', ROOT/'scripts/evaluation_harness.py',
             ROOT/'docs/evaluation/requests/v0.1/requests.json', ROOT/'docs/evaluation/requests/rephrased-v0.1/requests.json',
             ROOT/'docs/contracts/fixtures/phase4-recommendations.json', ROOT/'ai-service/uv.lock']
    manifest = {'format': 'platera-phase5-development-v1', 'environment': {**harness.commit(), 'python': platform.python_version(),
                'platform': platform.platform()}, 'seeds': [smoke.rai.SEED],
                'inputs': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                'limitations': ['Exposed developer fixtures; expected labels require independent review.',
                               'No protected data, tuning, activation or human acceptance.',
                               'Smoke matching uses historical training artifacts, not current held-out acceptance.']}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    runs = nlp() + list(smoke.everything())
    (out/'runs.json').write_text(json.dumps(runs, indent=2)+'\n')
    scores = [harness.score(run) for run in runs]
    # Reused symbolic adapter computes outcomes before timing; do not report those timings as inference latency.
    for score in scores:
        if score['component'] == 'symbolic-reasoning':
            score['latencyMs'] = None
    (out/'scores.json').write_text(json.dumps(scores, indent=2)+'\n')
    (out/'workflow.json').write_text(json.dumps(workflow(), indent=2)+'\n')
    (out/'clarification.json').write_text(json.dumps(clarification(), indent=2)+'\n')
    (out/'paired.json').write_text(json.dumps(paired(), indent=2)+'\n')
    with (out/'cases.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['component', 'candidate', 'dataset', 'case', 'correct', 'category', 'ms'])
        writer.writeheader()
        for run in runs:
            for row in run.get('records', []):
                writer.writerow({'component': run['component'], 'candidate': run['candidate']['id'],
                                 'dataset': run['dataset']['id'], 'case': row['scenario'],
                                 **{key: row[key] for key in ('correct', 'category', 'ms')}})
    print(json.dumps({'runs': len(runs), 'out': str(out), 'scores': scores}, indent=1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    execute(parser.parse_args().out)
