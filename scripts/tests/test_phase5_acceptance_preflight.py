import importlib.util,json,os,subprocess,sys
from pathlib import Path
import pytest
spec=importlib.util.spec_from_file_location('review',Path(__file__).parents[1]/'phase5_review_packets.py');review=importlib.util.module_from_spec(spec);spec.loader.exec_module(review)


def test_windows_utf8_packets_do_not_depend_on_process_locale(tmp_path):
 folder=tmp_path/'private';review.prepare(folder)
 p=folder/'inputs-to-author.json';data=json.loads(p.read_text(encoding='utf-8'))
 for n,row in enumerate(data['nlp']):row['text']=f'Café — synthetic rice request {n}'
 p.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
 (folder/'custodian.json').write_text(json.dumps({'authoredOn':'SYNTHETIC TEST','record':'SYNTHETIC TEST ONLY','predictionsNotConsulted':True}),encoding='utf-8')
 env={**os.environ,'PYTHONUTF8':'0'}
 process=subprocess.run([sys.executable,str(Path(review.__file__)),'distribute',str(folder)],env=env,capture_output=True)
 assert process.returncode==0,process.stderr
 q=json.loads((folder/'qaid/inputs.json').read_text(encoding='utf-8'))
 g=json.loads((folder/'garrah/inputs.json').read_text(encoding='utf-8'))
 assert q==g==data


def test_metadata_checker_never_reads_protected_labels(tmp_path):
 spec=importlib.util.spec_from_file_location('metadata',Path(__file__).parents[1]/'phase5_metadata_preflight.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 release=tmp_path/'release';models=tmp_path/'models';release.mkdir();models.mkdir()
 splits={'train':'a','validation':'b','test':'c'}
 (release/'splits.json').write_text(json.dumps({'splits':{s:{'sha256':v} for s,v in splits.items()}}))
 (release/'review.json').write_bytes(b'NOT JSON: PROTECTED LABELS MUST NOT BE OPENED')
 (release/'dataset.json').write_bytes(b'NOT JSON: PROTECTED LABELS MUST NOT BE OPENED')
 (models/'report.json').write_text(json.dumps({'splitSha256':splits,'testScored':False}))
 (models/'manifest.json').write_text(json.dumps({'reportSha256':m.sha(models/'report.json')}))
 actual=m.inspect(release,models)
 assert actual['checks']['allThreeSplitsMatch'] and actual['checks']['reviewRecordExists']
 assert not actual['passed'] # synthetic files do not match the frozen real artifacts
 manifest={'reportSha256':m.sha(models/'report.json'),'models':{}}
 for name in ('ann','dnn'):
  for ext in ('json','pt'):(models/f'{name}.{ext}').write_bytes(b'synthetic frozen bytes')
  manifest['models'][name]={'sha256':m.sha(models/f'{name}.json'),'checkpointSha256':m.sha(models/f'{name}.pt')}
 (models/'manifest.json').write_text(json.dumps(manifest))
 assert m.inspect(release,models)['checks']['annExportHash']
 (models/'ann.json').write_bytes(b'changed')
 assert not m.inspect(release,models)['checks']['annExportHash']


def test_objective_oracle_checks_whole_packages_budget_stock_expiry():
 spec=importlib.util.spec_from_file_location('pilot',Path(__file__).parents[1]/'phase5_objective_pilot.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 recipe={'baseServings':2,'ingredients':[{'ingredientId':'rice','quantity':'300'}]}
 row={'storeId':'shop','ingredientId':'rice','packageUnit':'G','packageQuantity':'200','discountedPrice':'4.00','availablePackages':2,'expiresAt':'2030-01-02T00:00:00Z'}
 world={'referenceTime':'2030-01-01T00:00:00Z','listings':[row]}
 assert m.package_oracle(world,recipe,'8.00',2)=='8.00'
 assert m.package_oracle(world,recipe,'7.99',2) is None
 row['availablePackages']=1;assert m.package_oracle(world,recipe,'10.00',2) is None
 row['availablePackages']=2;row['expiresAt']=world['referenceTime'];assert m.package_oracle(world,recipe,'10.00',2) is None


def test_generated_using_is_required_not_preferred():
 spec=importlib.util.spec_from_file_location('pilot',Path(__file__).parents[1]/'phase5_objective_pilot.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 data=m.generate()
 assert len(data['nlp'])==40 and len({r['text'] for r in data['nlp']})==40
 assert data['nlp'][0]['fields']['required_ingredients']==['broccoli','chicken breast']
 assert data['nlp'][0]['fields']['preferred_ingredients']==[]
