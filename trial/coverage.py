"""Verify selected regression portfolios using real tests. Independent subset oracle."""
import itertools
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compass import solve
from test_compass import PlannerTests

TESTS = ('minimum_cost_and_replay', 'observation_not_an_effect',
         'constraints_are_not_writable_facts', 'changed_revision_and_invalidations',
         'reuse_or_bypass', 'limit_is_not_exhaustion', 'bad_requests', 'command')


def covers(actions, known):
    return set('12345678') <= set(known).union(*(a['effects'] for a in actions))


def oracle(actions, known):
    return min(sum(a['cost'] for a in group)
               for length in range(len(actions) + 1)
               for group in itertools.combinations(actions, length) if covers(group, known))


def exercise(actions, prior, picks):
    lookup = {a['name']: a for a in actions}
    if not isinstance(picks, list) or not all(isinstance(p, str) and p in lookup for p in picks):
        return {'status': 'invalid'}
    selected = [lookup[p] for p in picks]
    expanded = list(itertools.chain.from_iterable(a['effects'] for a in selected))
    suite = unittest.TestSuite(PlannerTests('test_' + TESTS[int(k) - 1]) for k in expanded)
    result = unittest.TestResult()
    suite.run(result)
    if not result.wasSuccessful() or result.testsRun != len(expanded) or result.skipped:
        raise RuntimeError(str(result))
    return {'covered': covers(selected, prior), 'cost': sum(a['cost'] for a in selected),
            'ran': result.testsRun, 'duplicate': len(expanded) - len(set(expanded) - set(prior))}


def compare(answers):
    problem = json.loads(Path('examples/suites.json').read_text())
    for case, prior, offline in [('fresh', {}, ''), ('changed', {'2': True, '6': True}, 'AP')]:
        jobs = [a for a in problem['actions'] if a['name'] not in offline]
        plan = solve(problem | {'actions': jobs, 'state': prior})
        optimum = oracle(jobs, prior)
        if plan['cost'] != optimum:
            raise ValueError('search disagrees with exhaustive subset oracle')
        print(json.dumps({'case': case, 'prediction': [s['action'] for s in plan['steps']], 'cost': optimum}))
        for label, answer in answers.items():
            print(json.dumps({'case': case, 'label': label, **exercise(jobs, prior, answer.get(case))}))


if __name__ == '__main__':
    # Run the same two real tests before treating them as reusable evidence.
    prior = unittest.TestSuite(PlannerTests('test_' + TESTS[i]) for i in (1, 5))
    results = unittest.TestResult()
    prior.run(results)
    if not results.wasSuccessful() or results.testsRun != 2 or results.skipped:
        raise RuntimeError('prior evidence failed')
    compare(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {})
