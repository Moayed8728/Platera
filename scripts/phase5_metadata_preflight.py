"""Metadata-only matching readiness check. Never opens dataset.json, review contents or pair labels."""
import argparse
import hashlib
import json
from pathlib import Path

RELEASE_SHA='7c4349e5cd09cb3fa6b6b74f43fd460c7a96c8d1a3623c8ced5e930016879939'
MODEL_SHA='16032c0a9b12181a912aa9a188ed76d2abb04198ba43a85f4318315d4d56f8bf'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(release, models):
    splits=json.loads((release/'splits.json').read_text(encoding='utf-8'))
    manifest=json.loads((models/'manifest.json').read_text(encoding='utf-8'))
    report=json.loads((models/'report.json').read_text(encoding='utf-8'))
    expected={name:entry['sha256'] for name,entry in splits['splits'].items()}
    checks={'releaseRecordedHash':sha(release/'splits.json')==RELEASE_SHA,
            'modelRecordedHash':sha(models/'manifest.json')==MODEL_SHA,
            'modelReportHash':sha(models/'report.json')==manifest['reportSha256'],
            'reviewRecordExists':(release/'review.json').is_file(),
            'allThreeSplitsMatch':expected==report['splitSha256'],
            'protectedTestNotScored':report['testScored'] is False}
    for name in ('ann','dnn'):
        entry=manifest.get('models',{}).get(name,{})
        for suffix,key,label in (('json','sha256','ExportHash'),('pt','checkpointSha256','CheckpointHash')):
            path=models/f'{name}.{suffix}'
            checks[name+label]=path.is_file() and sha(path)==entry.get(key)
    return {'format':'phase5-metadata-preflight-v1','checks':checks,'passed':all(checks.values()),
            'splitSha256':expected,'releaseSplitsSha256':sha(release/'splits.json'),
            'modelManifestSha256':sha(models/'manifest.json'),
            'scope':'Metadata and file existence only; no label inspection, model inference or personal acceptance.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release',type=Path,required=True)
    parser.add_argument('--models',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    result=inspect(args.release,args.models)
    with args.out.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(result,stream,indent=2);stream.write('\n')
    print('Metadata check passed.' if result['passed'] else 'Metadata check failed; no scoring or approval performed.')
    raise SystemExit(0 if result['passed'] else 1)
