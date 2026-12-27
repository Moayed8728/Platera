"""Contract/privacy checks; synthetic test declarations are never human acceptance evidence."""
import importlib.util
import json
import sys
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('phase5_review_packets',Path(__file__).parents[1]/'phase5_review_packets.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)


def ready(tmp_path):
    folder=tmp_path/'private'
    p.prepare(folder)
    inputs=json.loads((folder/'inputs-to-author.json').read_text())
    for n,row in enumerate(inputs['nlp']): row['text']=f'Synthetic test prompt {n}'
    (folder/'inputs-to-author.json').write_text(json.dumps(inputs))
    (folder/'custodian.json').write_text(json.dumps({'authoredOn':'synthetic-test','record':'synthetic-test-only','predictionsNotConsulted':True}))
    return folder


def test_private_outputs_and_no_existing_gold(tmp_path):
    with pytest.raises(ValueError): p.prepare(p.ROOT/'artifacts/private-test')
    folder=tmp_path/'private';p.prepare(folder)
    d=json.loads((folder/'inputs-to-author.json').read_text())
    assert len(d['nlp'])==40 and len(d['suitability'])==38
    assert all(set(row)=={'id','text','fixture'} for row in d['suitability'])
    assert 'vocabulary' in d
    with pytest.raises(ValueError): p.distribute(folder)
    with pytest.raises(FileExistsError): p.prepare(folder)


def test_distribution_refuses_prediction_or_gold_injection(tmp_path):
    folder=ready(tmp_path);path=folder/'inputs-to-author.json';data=json.loads(path.read_text())
    data['nlp'][0]['expected']={'budget':'20.00'};path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='input facts only'): p.distribute(folder)


def test_separate_blank_packets_and_changed_inputs_rejected(tmp_path):
    folder=ready(tmp_path);p.distribute(folder)
    a=json.loads((folder/'qaid/labels.json').read_text());b=json.loads((folder/'garrah/labels.json').read_text())
    assert a['reviewer']!=b['reviewer'] and a['inputSha256']==b['inputSha256']
    assert len(a['nlp'])==40 and len(a['suitability'])==38
    with pytest.raises(ValueError,match='Incomplete'): p.validate(folder/'qaid')
    path=folder/'qaid/inputs.json';data=json.loads(path.read_text());data['nlp'][0]['text']='tampered';path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='changed frozen'): p.validate(folder/'qaid')


def completed(folder,reviewer):
    path=folder/reviewer/'labels.json';data=json.loads(path.read_text())
    for row in data['nlp']:
        row.update(reviewed=True,outcome='NEEDS_CLARIFICATION')
        row['fields'].update({key:[] for key in p.FIELDS[3:]})
    for row in data['suitability']:
        row.update(reviewed=True,expectedOutcome='NEEDS_CLARIFICATION',acceptableRecipeIds=[])
    data['attestation'].update(completedOn='synthetic-test',record='synthetic-test-only',independentlyCompleted=True,predictionsConsulted=False,priorExposure='synthetic-test',aiUse='synthetic-test')
    path.write_text(json.dumps(data));return path,data


def test_comparison_counts_no_labels_and_requires_distinct_people(tmp_path,capsys):
    folder=ready(tmp_path);p.distribute(folder)
    completed(folder,'qaid');path,b=completed(folder,'garrah')
    b['nlp'][0]['fields']['budget']='12.00';path.write_text(json.dumps(b))
    out=tmp_path/'agreement.json';p.compare(folder/'qaid',folder/'garrah',out)
    actual=json.loads(out.read_text())
    assert actual['families']['nlp']['agreed']==39
    assert actual['families']['nlp']['disagreementIds']==['N01']
    assert '12.00' not in out.read_text() and '12.00' not in capsys.readouterr().out
    assert actual['status']=='NOT_ADJUDICATED'
    with pytest.raises(ValueError): p.compare(folder/'qaid',folder/'qaid',tmp_path/'again.json')


def test_recommended_outcome_requires_nonempty_set(tmp_path):
    folder=ready(tmp_path);p.distribute(folder);path,data=completed(folder,'qaid')
    data['suitability'][0]['expectedOutcome']='RECOMMENDED';path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='acceptable recipe'): p.validate(folder/'qaid')
