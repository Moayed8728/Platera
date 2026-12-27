"""Evaluate the proposal's bare keyword recipe baseline on an already-frozen objective pilot.
No model, candidate replay, label changes or live cart writes. Offline baseline can be infeasible.
"""
import argparse,json
from pathlib import Path


def analyse(folder):
 data=json.loads((folder/'frozen-inputs.json').read_text(encoding='utf-8'))
 answers={r['case']:r for r in json.loads((folder/'results.json').read_text(encoding='utf-8')) if r['family']=='objective-feasibility'}
 records=[]
 for case in data['feasibility']:
  s=case['snapshot'];names={r['id']:r['name'] for r in s['ingredients']}
  top=next((r['id'] for r in s['recipes'] if all(names[n['ingredientId']] in s['text'] for n in r['ingredients'])),None)
  good=case['acceptableRecipeIds'];actual=answers[case['id']]
  records.append({'case':case['id'],'bareKeywordTop':top,'correct':top in good if good else top is None,
                  'offeredInfeasible':top is not None and top not in good,'candidateCorrect':actual['candidateCorrect'],
                  'exactValidatedKeywordCorrect':actual['baselineCorrect']})
 return {'method':'Literal canonical ingredient-keyword match; first matching recipe; no feasibility guard.',
         'scope':'Offline proposal baseline only, never served or imported into carts; generated objective labels, not subjective suitability.',
         'cases':len(records),'bareKeywordCorrect':sum(r['correct'] for r in records),
         'bareKeywordInfeasibleOffers':sum(r['offeredInfeasible'] for r in records),
         'candidateCorrect':sum(r['candidateCorrect'] for r in records),
         'exactValidatedKeywordCorrect':sum(r['exactValidatedKeywordCorrect'] for r in records),'records':records}


if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
 report=analyse(args.folder)
 with args.out.open('x',encoding='utf-8',newline='\n') as f:json.dump(report,f,indent=2);f.write('\n')
 print(json.dumps({k:v for k,v in report.items() if k!='records'},indent=2))
