"""Plot recorded development metrics and historical training curves; never run inference."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

folder = Path(sys.argv[1])
root = Path(__file__).resolve().parents[1]
figures = root/'docs/evidence/phase5'
figures.mkdir(parents=True, exist_ok=True)
scores = json.loads((folder/'scores.json').read_text())
matching = [s for s in scores if s['component'].startswith('matching-')]
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar([s['candidate']['id'] for s in matching], [s['cases']['rate'] for s in matching])
ax.set(ylim=(0, 1), ylabel='Correct-name fraction', title='Exposed TRAINING names: not held-out acceptance')
fig.tight_layout(); fig.savefig(figures/'training-name-comparison.png', dpi=180); plt.close(fig)
fig, ax = plt.subplots(figsize=(9, 4))
rows = [s for s in scores if 'latencyMs' in s and s['latencyMs'] and not s['component'].startswith('matching')]
ax.barh([s['component']+'/'+s['candidate']['id'] for s in rows], [s['latencyMs']['p95'] for s in rows])
ax.set(xlabel='p95 milliseconds (single-machine development replay)', title='Component latency; timeouts remain in JSON denominators')
fig.tight_layout(); fig.savefig(figures/'latency.png', dpi=180); plt.close(fig)
report = json.loads((root/'ai-service/models/matching-v0.1/experiment/report.json').read_text())
cnn = json.loads((root/'ai-service/models/cnn-mendeley-known-v1/report.json').read_text())
fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
for ax, (name, model) in zip(axes, list(report['models'].items())+[('custom CNN', cnn)]):
    curve = model['trainingCurve']
    ax.plot([r['epoch'] for r in curve], [r.get('trainLoss', r.get('weightedTrainLoss')) for r in curve], label='Train (weighted for ANN/DNN)')
    ax.plot([r['epoch'] for r in curve], [r.get('validationLoss', r.get('validation_loss')) for r in curve], label='Validation')
    ax.set(title=name, xlabel='Recorded epoch', ylabel='Loss'); ax.legend()
fig.suptitle('Previously recorded training curves; no retraining or protected scoring')
fig.tight_layout(); fig.savefig(figures/'historical-loss-curves.png', dpi=180); plt.close(fig)
(folder/'plot-environment.json').write_text(json.dumps({'matplotlib': matplotlib.__version__, 'source': 'scores.json and committed historical model reports'}, indent=2)+'\n')
