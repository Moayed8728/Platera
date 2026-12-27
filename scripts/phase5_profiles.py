"""Frozen paired synthetic profiles; evaluation episodes never update the trained profile."""
import json
import random
import hashlib
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase5_components as components
s = components.smoke
out = Path(sys.argv[1])
if out.exists():
    raise ValueError('Refusing to overwrite results')
config = {'seeds': list(range(701, 713)), 'preferred': [1, 2], 'trainingEpisodes': 20,
          'evaluationEpisodes': 20, 'evidence': 'SIMULATED_PREFERENCE', 'sourceSha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
out.with_suffix('.manifest.json').write_text(json.dumps(config, indent=2)+'\n')
rows = []
for seed in config['seeds']:
    for preferred in config['preferred']:
        rng = random.Random(seed)
        state = s.PreferenceState()
        original = state
        for _ in range(20):
            graph, choices = s.menu(rng)
            chosen = s.top(graph, choices, state)
            state = s.learn(state, 'ACCEPT' if chosen == preferred else 'REJECT',
                            frozenset({s.UUID(s.rai.uid(3, chosen))}), frozenset(graph.ingredients), consent=True)
        frozen = state
        for episode in range(20):
            graph, choices = s.menu(rng)
            static, adaptive = s.top(graph, choices), s.top(graph, choices, frozen)
            rows.append({'seed': seed, 'preferredIngredient': preferred, 'episode': episode,
                         'staticCorrect': static == preferred, 'adaptiveCorrect': adaptive == preferred,
                         'resetNeutral': s.top(graph, choices, s.PreferenceState()) == static,
                         'otherUserUnchanged': original == s.PreferenceState()})
        assert state == frozen
out.write_text(json.dumps({'config': config, 'records': rows, 'summary': {
    'profiles': 24, 'episodes': len(rows), 'adaptiveCorrect': sum(r['adaptiveCorrect'] for r in rows),
    'staticCorrect': sum(r['staticCorrect'] for r in rows), 'resetNeutral': all(r['resetNeutral'] for r in rows),
    'functionalIsolation': all(r['otherUserUnchanged'] for r in rows)}}, indent=2)+'\n')
print(json.loads(out.read_text())['summary'])
