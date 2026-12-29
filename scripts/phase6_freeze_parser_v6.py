"""Declare the corrected, development-tested parser without opening a protected test."""
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path


def main():
    paths = ['ai-service/app/__init__.py', 'ai-service/app/understanding.py',
        'ai-service/app/understanding_v3.py', 'ai-service/app/understanding_v6.py',
        'ai-service/app/request_language.py', 'ai-service/app/snapshot.py',
        'ai-service/pyproject.toml', 'ai-service/uv.lock',
        'scripts/phase6_request_run_v6.py', 'docs/evaluation/phase6/request-patterns-development.json']
    checksums = {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in paths}
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    for name in paths:
        committed = subprocess.check_output(['git', 'show', f'{commit}:{name}'])
        assert hashlib.sha256(committed).hexdigest() == checksums[name], f'Uncommitted frozen source: {name}'
    descriptor = dict(name='en-ms-grammar-v6-final1', study='nlp', role='CANDIDATE',
        commit=commit, artifactSha256=checksums,
        settings=dict(vocabulary='docs/evaluation/phase6/request-patterns-development.json',
                      runner='scripts/phase6_request_run_v6.py', python='3.12', device='cpu'),
        trainingData='Written rules corrected using disclosed synthetic chicken-meat/egg/stock regressions only',
        pretrained='NONE', device='cpu', status='FINAL_FOR_INDEPENDENT_EVALUATION_ONLY',
        activation='WITHHELD; live V5 pin unchanged; no protected evaluation performed',
        supersedes='en-ms-grammar-v5-dev1 for the next independent request evaluation',
        requiredNextStep='Evaluation owner adopts this candidate/runner and refreshes the protocol freeze before both checksum acceptances')
    out = Path('docs/evaluation/phase6/parser-v6-final')
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'candidate.json').open('x', encoding='utf-8') as target:
        json.dump(descriptor, target, indent=2)
        target.write('\n')
    archive = Path('artifacts/phase6/handoff/final/parser-v6-final1.zip')
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for name in paths:
            bundle.write(name, name)
        bundle.write(out / 'candidate.json', 'candidate.json')
    print(json.dumps(dict(candidate=descriptor['name'], sourceCommit=commit,
        descriptorSha256=hashlib.sha256((out / 'candidate.json').read_bytes()).hexdigest(),
        archive=str(archive.resolve()), archiveSha256=hashlib.sha256(archive.read_bytes()).hexdigest()), indent=2))


if __name__ == '__main__':
    main()
