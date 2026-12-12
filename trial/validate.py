"""Validate externally proposed suites against the same two snapshots."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compass import solve


def validate(choices):
    p = json.loads(Path('examples/suites.json').read_text())
    changed = {**p, 'state': {'2': True, '6': True},
               'actions': [a for a in p['actions'] if a['name'] not in ('A', 'P')]}
    output = {}
    for case, snapshot in [('fresh', p), ('changed', changed)]:
        verdict = solve({**snapshot, 'validate': choices[case]})
        output[case] = {k: verdict[k] for k in ('status', 'cost', 'predicted_gap', 'unknown_action') if k in verdict}
    return output


if __name__ == '__main__':
    if len(sys.argv) > 1:
        choices = json.loads(Path(sys.argv[1]).read_text())['validate']
    else:
        choices = json.loads(Path('trial/portfolios.json').read_text())['router-native']
    print(json.dumps(validate(choices), sort_keys=True))
