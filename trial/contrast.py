"""Post-hoc contrasts on saved replies, not new or corrected model answers."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compass import solve
from replay import Job


def load(path):
    return json.loads(Path(path).read_text())


def portfolio_baseline():
    # For this monotone domain simple set subtraction can check a selection.
    # Do not generalize it to work that invalidates earlier evidence.
    domain = load('examples/suites.json')
    jobs = {a['name']: set(a['effects']) for a in domain['actions']}
    proposals = load('trial/portfolios.json')
    for case, passed, offline in [('fresh', set(), ''), ('changed', set('26'), 'AP')]:
        for label, requests in proposals.items():
            picks = requests[case]
            if set(picks).intersection(offline):
                raise ValueError('cannot reuse an unavailable suite')
            missing = set(domain['goal']) - passed
            for name in picks:
                missing.difference_update(jobs[name])
            print(json.dumps({'case': case, 'label': label, 'set_difference': sorted(missing)}))


def contrast_export():
    domain = load('examples/export.json')
    answers = load('trial/answers.json')
    submitted = answers['router-native']
    job = Job('unknown')
    observation = job.run(submitted['first']['unknown'])
    if observation != 'engine=false':
        raise ValueError('unexpected observation')
    actual = domain | {'state': {'engine': job.engine}}
    rejected = solve(actual | {'validate': submitted['follow']['unknown']})
    alternative = [step['action'] for step in solve(actual)['steps']]
    result = job.run(alternative)
    print(json.dumps({'check': rejected['status'], 'unmet': rejected['unmet'],
                      'alternative': alternative, 'observed': result, 'units': job.units}))
    for route in (['all_local'], answers['primary-native']['first']['build']):
        job = Job('build')
        forecast = solve(domain | {'validate': route})
        print(json.dumps({'route': route, 'check': forecast['status'],
                          'observed': job.run(route), 'units': job.units}))


if __name__ == '__main__':
    portfolio_baseline()
    contrast_export()
