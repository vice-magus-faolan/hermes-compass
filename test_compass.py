import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from compass import answer, solve


def example(name):
    return json.loads(Path('examples', name + '.json').read_text())


def route(result):
    return [step['action'] for step in result['steps']]


class PlannerTests(unittest.TestCase):
    def test_minimum_cost_and_replay(self):
        p = example('export')
        original = copy.deepcopy(p)
        plan = solve(p)
        self.assertEqual(plan['cost'], 6)
        self.assertEqual(plan['steps'][-1]['matched'], {'zipped': True})
        self.assertEqual(p, original)
        self.assertEqual(solve(dict(p, validate=route(plan)))['status'], 'valid')
        self.assertEqual(solve(dict(p, validate=['quick', 'static']))['status'], 'incomplete')
        self.assertEqual(solve(dict(p, validate=['digest']))['unmet']['zipped']['need'], True)
        self.assertEqual(solve(dict(p, validate=['other']))['unknown_action'], 'other')

    def test_no_engine_probe_for_existing_csv(self):
        p = example('export') | {'state': {'csv': True, 'verified': True, 'notes': True}}
        self.assertEqual(solve(p)['investigate_now'], [])
        self.assertEqual(route(solve(p)), ['bundle', 'digest'])

    def test_observation_not_an_effect(self):
        p = example('export') | {'state': {}}
        self.assertEqual(solve(p)['investigate_now'], ['detect'])
        self.assertEqual(route(solve(p)), ['all_local'])
        self.assertEqual(solve(dict(p, validate=['detect', 'quick']))['unchecked_suffix'], 1)
        self.assertIsNone(solve(dict(p, validate=['portable']))['unmet']['engine']['have'])
        p['state']['engine'] = False
        self.assertIn('portable', route(solve(p)))

    def test_constraints_are_not_writable_facts(self):
        p = example('export') | {'goal': {'published': True}, 'state': {'publish': True, 'zipped': True}}
        self.assertEqual(solve(p)['status'], 'exhausted_model')
        self.assertEqual(solve(p)['blocked_now']['upload']['missing_grants'], ['publish'])
        self.assertEqual(solve(dict(p, grants=['publish']))['cost'], 0)

    def test_changed_revision_and_invalidations(self):
        p = example('change') | {'state': {'change': True, 'reviewed': True, 'tested': True},
                                 'revision': 'v1', 'evidence': {'tested': {'source': 'suite', 'revision': 'v1'}}}
        self.assertEqual(route(solve(p)), [])
        p['revision'] = 'v2'
        self.assertEqual(solve(p)['stale'], ['tested'])
        self.assertEqual(route(solve(p)), ['local_tests'])
        p.pop('evidence')
        p['state'].update(tested=False, assigned=True)
        actions = route(solve(p))
        self.assertEqual(actions[:2], ['diagnose', 'correct'])
        self.assertCountEqual(actions[2:], ['local_tests', 'review'])

    def test_reuse_or_bypass(self):
        p = example('change')
        self.assertIn('read_ticket', route(solve(p)))
        p['state']['current_note'] = True
        self.assertNotIn('inspect', route(solve(p)))
        self.assertEqual(route(solve(dict(p, goal={'known': True}))), ['read_ticket'])

    def test_limit_is_not_exhaustion(self):
        p = example('export') | {'limit': 0}
        self.assertEqual(solve(p)['status'], 'limit')
        self.assertEqual(solve(dict(p, state=p['goal']))['cost'], 0)
        p.update(limit=10, actions=[dict(name='loop', effects={'x': None}, cost=0)])
        self.assertEqual(solve(p)['status'], 'exhausted_model')

    def test_bad_requests(self):
        p = example('export')
        for override in [{'goal': {}}, {'state': {'x': 1}}, {'state': {'x': 'false'}},
                         {'actions': [p['actions'][0]] * 2}, {'limit': True}, {'pre': {}},
                         {'actions': [dict(name='x', effects={'a': True}, cost=-1)]}]:
            self.assertEqual(answer(p | override)['status'], 'bad_input')

    def test_command(self):
        for raw, code, status in [(b'{"goal":{},"goal":true}', 2, 'bad_input'),
                                  (Path('examples/change.json').read_bytes(), 0, 'planned')]:
            proc = subprocess.run([sys.executable, 'compass.py'], input=raw, capture_output=True)
            self.assertEqual((proc.returncode, json.loads(proc.stdout)['status']), (code, status))
