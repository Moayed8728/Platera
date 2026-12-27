"""Render the already-recorded objective pilot; never rerun a candidate."""
import csv
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
folder=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
s=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
fig,axes=plt.subplots(1,2,figsize=(9,4))
axes[0].bar(['Rules','Keyword'],[s['rules']['providedCorrect'],s['keyword']['providedCorrect']])
axes[0].set(ylim=(0,100),ylabel='Correct provided fields / 100',title='40 generated extraction prompts')
a=s['objectiveFeasibility'];axes[1].bar(['Candidate','Keyword + exact\nvalidation'],[a['candidateCorrect'],a['keywordValidatedCorrect']])
axes[1].set(ylim=(0,40),ylabel='Correct objective outcomes / 40',title='Feasibility; no subjective judgments')
fig.suptitle('PROPOSED automated objective pilot — not independent human acceptance')
fig.tight_layout();fig.savefig(out/'objective-pilot.png',dpi=180);plt.close(fig)
if (folder/'basic-keyword-comparison.json').exists():
 b=json.loads((folder/'basic-keyword-comparison.json').read_text(encoding='utf-8'))
 fig,ax=plt.subplots(figsize=(7,4))
 ax.bar(['Bare keyword','Keyword + exact\nvalidation','Candidate'],[b['bareKeywordCorrect'],b['exactValidatedKeywordCorrect'],b['candidateCorrect']])
 ax.set(ylim=(0,b['cases']),ylabel='Correct objective cases / 40',title='Generated pilot: objective feasibility, not human suitability')
 fig.tight_layout();fig.savefig(out/'basic-keyword-comparison.png',dpi=180);plt.close(fig)
if (folder/'summary.csv').exists():
 print('Recorded summary CSV retained; figures rendered from existing results.')
 raise SystemExit(0)
with (folder/'summary.csv').open('x',encoding='utf-8',newline='') as f:
 w=csv.writer(f);w.writerow(['metric','correct','total','evidence'])
 for name in ('rules','keyword'):w.writerow([name+'-provided-fields',s[name]['providedCorrect'],s[name]['providedTotal'],'GENERATED_OBJECTIVE_PILOT'])
 w.writerow(['candidate-feasibility',a['candidateCorrect'],a['cases'],'GENERATED_OBJECTIVE_PILOT'])
 w.writerow(['keyword-exact-validated-feasibility',a['keywordValidatedCorrect'],a['cases'],'GENERATED_OBJECTIVE_PILOT'])
