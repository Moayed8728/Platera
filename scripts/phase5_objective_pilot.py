"""Objective generated pilot for a PROPOSED methodology amendment; never a human or protected test.
Run once to a fresh directory. Oracle uses only Decimal arithmetic and exhaustive package enumeration.
"""
import argparse
import copy
import csv
import hashlib
import itertools
import json
import re
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ai-service'))
from app.snapshot import Ingredient
from app.understanding import understand_request
from app.recommendation import RecommendationSnapshot
from app.workflow import RecommendationCommand,run_workflow

FIELDS=('budget','servings','preparation_minutes','preferred_ingredients','excluded_ingredients','dietary_requirements','allergies','required_ingredients')


def package_oracle(snapshot,recipe,budget,servings):
    """Independent exhaustive objective feasibility, not preference or food-safety inference."""
    needs={r['ingredientId']:Decimal(r['quantity'])*Decimal(servings)/Decimal(recipe['baseServings']) for r in recipe['ingredients']}
    now=datetime.fromisoformat(snapshot['referenceTime'].replace('Z','+00:00'))
    offers=[r for r in snapshot['listings'] if datetime.fromisoformat(r['expiresAt'].replace('Z','+00:00'))>now]
    best=None
    for store in {r['storeId'] for r in offers}:
        local=[r for r in offers if r['storeId']==store]
        for counts in itertools.product(*(range(r['availablePackages']+1) for r in local)):
            total=sum((Decimal(r['discountedPrice'])*n for r,n in zip(local,counts)),Decimal(0))
            if total>Decimal(budget): continue
            if all(sum((Decimal(r['packageQuantity'])*n for r,n in zip(local,counts) if r['ingredientId']==key and r['packageUnit']=='G'),Decimal(0))>=amount for key,amount in needs.items()):
                best=total if best is None else min(best,total)
    return None if best is None else str(best)


def generate():
    snapshot=json.loads((ROOT/'docs/contracts/fixtures/phase4-recommendations.json').read_text(encoding='utf-8'))['snapshot']
    vocabulary=json.loads((ROOT/'docs/evaluation/requests/v0.1/requests.json').read_text(encoding='utf-8'))['vocabulary']
    nlp=[];worlds=[]
    for index in range(40):
        budget=f'{10+(index//8)*10}.00'; people=1+index%3
        gold=dict.fromkeys(FIELDS)
        for key in FIELDS[3:]:gold[key]=[]
        gold.update(budget=budget,servings=people)
        prefix=f'RM{budget} for {people} people'
        variant=index%8
        if variant==0:
            text=prefix+' using chicken breast and broccoli';gold['required_ingredients']=['broccoli','chicken breast']
        elif variant==1:
            text=prefix+' without broccoli';gold['excluded_ingredients']=['broccoli']
        elif variant==2:
            text=prefix+' vegetarian';gold['dietary_requirements']=['vegetarian']
        elif variant==3:
            text=prefix+' vegan';gold['dietary_requirements']=['vegan']
        elif variant==4:
            text=prefix+' in 20 minutes';gold['preparation_minutes']=20
        elif variant==5:
            text=prefix+' allergic to peanuts';gold['allergies']=['peanut']
        elif variant==6:
            text=f'Dinner for {people} people in {10+index} minutes';gold['budget']=None;gold['preparation_minutes']=10+index
        else:
            text=f'I have RM{budget}';gold['servings']=None
        nlp.append({'id':f'A{index+1:02}','text':text,'fields':gold,'expectedOutcome':'NEEDS_CLARIFICATION' if variant>=6 else 'PARSED'})
        world=copy.deepcopy(snapshot)
        second=copy.deepcopy(world['recipes'][0]);second['id']='60000000-0000-4000-8000-000000000099';second['name']='Synthetic alternative ratio'
        second['ingredients'][0]['quantity']='200.000';second['ingredients'][1]['quantity']='300.000'
        world['recipes'].append(second)
        world['text']=prefix+' using chicken breast and broccoli'
        for n,listing in enumerate(world['listings']):
            listing['availablePackages']=(index+n)%5
            listing['discountedPrice']=f'{3+(index+n)%8}.00'
        world['listings']=[r for r in world['listings'] if r['availablePackages']>0]
        acceptable=[r['id'] for r in world['recipes'] if package_oracle(world,r,budget,people) is not None]
        worlds.append({'id':f'F{index+1:02}','snapshot':world,'budget':budget,'servings':people,'acceptableRecipeIds':acceptable})
    return {'status':'AI_ASSISTED_GENERATED_OBJECTIVE_PILOT_NOT_INDEPENDENT_HUMAN_EVIDENCE','vocabulary':vocabulary,'nlp':nlp,'feasibility':worlds}


def evaluate(data):
    vocabulary=[Ingredient(id=f'30000000-0000-4000-8000-{n:012d}',**row) for n,row in enumerate(data['vocabulary'],1)]
    records=[]
    for case in data['nlp']:
        for method in ('rules','keyword'):
            start=time.perf_counter()
            if method=='rules':
                result=understand_request(case['text'],vocabulary);fields=result.model_dump(include=set(FIELDS));outcome=result.outcome
            else:
                fields=dict.fromkeys(FIELDS)
                for key in FIELDS[3:]: fields[key]=[]
                money=re.search(r'\bRM(\d+(?:\.\d{2})?)',case['text']);people=re.search(r'(\d+) people',case['text'])
                fields['budget']=f'{Decimal(money[1]):.2f}' if money else None
                fields['servings']=int(people[1]) if people else None
                fields['preferred_ingredients']=sorted(r.name for r in vocabulary if r.name in case['text'])
                outcome='PARSED' if money and people else 'NEEDS_CLARIFICATION'
            fields={k:sorted(v) if isinstance(v,list) else v for k,v in fields.items()}
            gold=case['fields'];present=[k for k in FIELDS if gold[k] not in (None,[])]
            records.append({'family':'nlp','case':case['id'],'method':method,'actualFields':fields,
                            'providedCorrect':sum(fields[k]==gold[k] for k in present),'providedTotal':len(present),
                            'allFieldsCorrect':sum(fields[k]==gold[k] for k in FIELDS),'allFieldsTotal':len(FIELDS),
                            'outcomeCorrect':outcome==case['expectedOutcome'],'ms':(time.perf_counter()-start)*1000})
    for case in data['feasibility']:
        world=case['snapshot'];start=time.perf_counter()
        answer,_=run_workflow(RecommendationCommand(RecommendationSnapshot.model_validate(world)))
        candidate_ms=(time.perf_counter()-start)*1000
        top=str(answer.results[0].recipeId) if answer.results else None
        baseline=next((r['id'] for r in world['recipes'] if all(next(i['name'] for i in world['ingredients'] if i['id']==need['ingredientId']) in world['text'] for need in r['ingredients']) and package_oracle(world,r,case['budget'],case['servings']) is not None),None)
        good=case['acceptableRecipeIds']
        records.append({'family':'objective-feasibility','case':case['id'],'actualOutcome':answer.outcome,'candidateTop':top,'keywordValidatedTop':baseline,'acceptableRecipeIds':good,
                        'candidateCorrect':top in good if good else top is None,'baselineCorrect':baseline in good if good else baseline is None,
                        'scope':'Keyword baseline with exact feasibility validation; not subjective suitability.','candidateMs':candidate_ms,'candidateAndBaselineMs':(time.perf_counter()-start)*1000})
    return records


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    data=generate();raw=json.dumps(data,indent=2,sort_keys=True)
    (args.out/'frozen-inputs.json').write_text(raw+'\n',encoding='utf-8',newline='\n')
    (args.out/'manifest.json').write_text(json.dumps({'sourceSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'inputSha256':hashlib.sha256((raw+'\n').encode()).hexdigest(),'methodology':'Proposed automated objective supplement; active human protocol unchanged; no protected data or models.'},indent=2)+'\n',encoding='utf-8')
    records=evaluate(data)
    (args.out/'results.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    summary={}
    for method in ('rules','keyword'):
        rows=[r for r in records if r['family']=='nlp' and r['method']==method]
        summary[method]={'prompts':len(rows),'providedCorrect':sum(r['providedCorrect'] for r in rows),'providedTotal':sum(r['providedTotal'] for r in rows),'clarificationOutcomeCorrect':sum(r['outcomeCorrect'] for r in rows)}
    rows=[r for r in records if r['family']=='objective-feasibility']
    summary['objectiveFeasibility']={'cases':len(rows),'candidateCorrect':sum(r['candidateCorrect'] for r in rows),'keywordValidatedCorrect':sum(r['baselineCorrect'] for r in rows)}
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary,indent=2))
