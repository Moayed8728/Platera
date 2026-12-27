"""Prepare private, prediction-free Phase 5 human-review packets. Standard library only.

Outputs and completed labels must stay outside the source repository.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('budget', 'servings', 'preparation_minutes', 'preferred_ingredients', 'excluded_ingredients',
          'dietary_requirements', 'allergies')
PEOPLE = {'qaid': 'Omar Qaid', 'garrah': 'Garrah Thabit'}


def private(path):
    path = path.resolve()
    if path == ROOT or ROOT in path.parents:
        raise ValueError('Reviewer outputs must be outside the repository')
    return path


def write(path, data):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prepare(out):
    out = private(out)
    out.mkdir(parents=True, exist_ok=False)
    source = json.loads((ROOT/'docs/evaluation/scenarios.json').read_text(encoding="utf-8"))
    inputs = {'nlp': [{'id': f'N{n:02}', 'text': ''} for n in range(1, 41)],
              'suitability': [{'id': c['id'], 'text': c['text'], 'fixture': c['fixture']} for c in source['cases']],
              'catalog': source['catalog'],
              'vocabulary': json.loads((ROOT/'docs/evaluation/requests/v0.1/requests.json').read_text(encoding="utf-8"))['vocabulary'],
              'exposure': 'Suitability inputs are the public legacy benchmark, not unseen test cases.'}
    write(out/'inputs-to-author.json', inputs)
    write(out/'custodian.json', {'name': 'Omar Elnamla', 'authoredOn': '', 'record': '',
                                'predictionsNotConsulted': None, 'reviewersConfirmedNoConsultation': None})


def distribute(folder):
    folder = private(folder)
    inputs = json.loads((folder/'inputs-to-author.json').read_text(encoding="utf-8"))
    attestation = json.loads((folder/'custodian.json').read_text(encoding="utf-8"))
    if len(inputs['nlp']) != 40 or any(not r['text'].strip() for r in inputs['nlp']):
        raise ValueError('Elnamla must author all 40 prompts before freezing/distribution')
    if len({r['id'] for r in inputs['nlp']}) != 40 or len({r['text'].strip() for r in inputs['nlp']}) != 40:
        raise ValueError('Prompt IDs and texts must be unique')
    if set(inputs) != {'nlp','suitability','catalog','vocabulary','exposure'} or any(set(r) != {'id','text'} for r in inputs['nlp']) or any(set(r) != {'id','text','fixture'} for r in inputs['suitability']):
        raise ValueError('Packets may contain input facts only; remove gold labels, predictions and extra fields')
    if not attestation['authoredOn'] or not attestation['record'] or attestation['predictionsNotConsulted'] is not True:
        raise ValueError('Custodian must record actual authorship and prediction-exposure declaration')
    digest = fingerprint(inputs)
    write(folder/'freeze.json', {'inputSha256': digest, 'nlp': 40, 'suitability': 38,
                                 'custodian': attestation, 'status': 'FROZEN_FOR_INDEPENDENT_ANNOTATION'})
    for reviewer, name in PEOPLE.items():
        packet = folder/reviewer
        packet.mkdir(exist_ok=False)
        write(packet/'inputs.json', inputs)
        write(packet/'labels.json', {'reviewer': name, 'inputSha256': digest,
            'nlp': [{'id': r['id'], 'reviewed': False, 'outcome': None,
                     'fields': dict.fromkeys(FIELDS), 'notes': ''} for r in inputs['nlp']],
            'suitability': [{'id': r['id'], 'reviewed': False, 'expectedOutcome': None,
                             'acceptableRecipeIds': None, 'notes': ''} for r in inputs['suitability']],
            'attestation': {'completedOn': '', 'record': '', 'independentlyCompleted': None,
                            'predictionsConsulted': None, 'priorExposure': '', 'aiUse': ''}})
    print('Frozen 40 NLP prompts and 38 exposed suitability cases; two separate blank packets created.')


def validate(packet):
    packet = private(packet)
    inputs = json.loads((packet/'inputs.json').read_text(encoding="utf-8"))
    labels = json.loads((packet/'labels.json').read_text(encoding="utf-8"))
    if labels['reviewer'] not in PEOPLE.values() or labels['inputSha256'] != fingerprint(inputs):
        raise ValueError('Wrong reviewer or changed frozen inputs')
    for family, count in (('nlp', 40), ('suitability', 38)):
        rows = labels[family]
        if len(rows) != count or {r['id'] for r in rows} != {r['id'] for r in inputs[family]}:
            raise ValueError('Missing, duplicated or changed case IDs')
        for row in rows:
            if row['reviewed'] is not True:
                raise ValueError('Incomplete personal review')
            if family == 'nlp':
                if row['outcome'] not in ('PARSED', 'NEEDS_CLARIFICATION', 'INVALID_INPUT') or set(row['fields']) != set(FIELDS):
                    raise ValueError('NLP outcome or field vocabulary invalid')
                f = row['fields']
                if any(not isinstance(f[k], list) or any(not isinstance(v,str) for v in f[k]) for k in FIELDS[3:]):
                    raise ValueError('Ingredient/diet/allergy fields must be string arrays, empty when absent')
                if f['budget'] is not None:
                    import re
                    if not isinstance(f['budget'],str) or not re.fullmatch(r'(0|[1-9][0-9]*)\.[0-9]{2}',f['budget']):
                        raise ValueError('Budget must be a decimal string or null')
                for key in ('servings','preparation_minutes'):
                    if f[key] is not None and (type(f[key]) is not int or f[key] <= 0):
                        raise ValueError('Counts must be positive integers or null')
            elif row['expectedOutcome'] not in ('RECOMMENDED','NO_FEASIBLE_RECIPE','NEEDS_CLARIFICATION','SERVICE_UNAVAILABLE') or not isinstance(row['acceptableRecipeIds'],list):
                raise ValueError('Suitability outcome/set incomplete')
            elif any(x != inputs['catalog']['recipe']['id'] for x in row['acceptableRecipeIds']):
                raise ValueError('Unknown recipe in acceptable set')
            elif (row['expectedOutcome']=='RECOMMENDED') != bool(row['acceptableRecipeIds']):
                raise ValueError('Recommendation requires an acceptable recipe; refusals require an empty set')
    a = labels['attestation']
    if not a['completedOn'] or not a['record'] or a['independentlyCompleted'] is not True or a['predictionsConsulted'] is not False or not a['priorExposure'] or not a['aiUse']:
        raise ValueError('Missing personal independence/exposure/AI-use declaration')
    return labels


def compare(first, second, out):
    left,right = validate(first),validate(second)
    if left['reviewer']==right['reviewer'] or left['inputSha256']!=right['inputSha256']:
        raise ValueError('Two different reviewers on identical frozen inputs are required')
    summary = {'inputSha256':left['inputSha256'], 'families':{}, 'status':'NOT_ADJUDICATED'}
    for family in ('nlp','suitability'):
        a={r['id']:r for r in left[family]}; b={r['id']:r for r in right[family]}
        keys=('outcome','fields') if family=='nlp' else ('expectedOutcome','acceptableRecipeIds')
        def normalized(row):
            value={k:row[k] for k in keys}
            if family=='nlp': value['fields']={k:sorted(v) if isinstance(v,list) else v for k,v in value['fields'].items()}
            else: value['acceptableRecipeIds']=sorted(value['acceptableRecipeIds'])
            return value
        ids=[key for key in a if normalized(a[key])!=normalized(b[key])]
        summary['families'][family]={'total':len(a),'agreed':len(a)-len(ids),'disagreementIds':ids}
    write(private(out),summary)
    print('Private agreement report written; no label values printed. Adjudication is still required.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--out',type=Path,required=True)
    p=sub.add_parser('distribute');p.add_argument('folder',type=Path)
    p=sub.add_parser('validate');p.add_argument('packet',type=Path)
    p=sub.add_parser('compare');p.add_argument('first',type=Path);p.add_argument('second',type=Path);p.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.command=='prepare': prepare(args.out)
        elif args.command=='distribute': distribute(args.folder)
        elif args.command=='validate': validate(args.packet); print('Complete structure and declarations; not proof of human authorship.')
        else: compare(args.first,args.second,args.out)
    except (ValueError,KeyError,TypeError) as error:
        parser.exit(2,f'Review packet rejected: {error}\n')
