import copy
import json
import subprocess
import sys
import unittest
import unittest.mock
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

    def test_compare_probes_recommends_observing(self):
        p = example('export') | {'state': {}, 'compare_probes': True}
        original = copy.deepcopy(p)
        result = solve(p)
        self.assertEqual((result['status'], result['action'], result['observe'], result['worst_total']),
                         ('observe_first', 'detect', 'engine', 9))
        self.assertEqual(result['comparison']['direct'], {'status': 'planned', 'cost': 10, 'route': ['all_local']})
        row, = result['comparison']['probes']
        self.assertEqual((row['cost'] + row['if_true']['cost'], row['cost'] + row['if_false']['cost']), (7, 9))
        # Outcomes stay hypothetical: no steps, no predicted state, and the input is untouched.
        self.assertFalse({'steps', 'predicted', 'cost'} & result.keys())
        self.assertEqual(p, original)
        for engine, branch in [(True, 'if_true'), (False, 'if_false')]:
            observed = solve(p | {'state': {'engine': engine}})
            self.assertEqual((observed['status'], route(observed)), ('planned', row[branch]['route']))
            self.assertEqual(observed['comparison']['probes'], [])
        # The default search is unchanged: it plans around the unknown and only names the probe.
        plain = solve(example('export') | {'state': {}})
        self.assertEqual((route(plain), plain['investigate_now'], 'comparison' in plain), (['all_local'], ['detect'], False))

    def test_compare_probes_prefers_direct(self):
        direct = {'name': 'direct', 'effects': {'done': True}, 'cost': 5}
        ways = [{'name': 'yes', 'pre': {'x': True}, 'effects': {'done': True}, 'cost': 1},
                {'name': 'no', 'pre': {'x': False}, 'effects': {'done': True}, 'cost': 3}]

        def ask(probe, actions=(direct, *ways), **request):
            return solve({'goal': {'done': True}, 'actions': [*actions, {'name': 'look', 'probe': 'x'} | probe],
                          'compare_probes': True} | request)

        self.assertEqual(ask({'cost': 1})['worst_total'], 4)
        self.assertEqual(ask({'cost': 2})['status'], 'planned')  # 2 + 3 ties with 5
        self.assertIn('skipped', ask({'cost': 5})['comparison']['probes'][0])
        # Only one outcome helps, so the worst case is the direct route plus the probe.
        self.assertEqual(ask({'cost': 1}, (direct, ways[0]))['comparison']['probes'][0]['worst_total'], 6)
        for request in [{'state': {'x': False}}, {'state': {'x': True}}]:
            self.assertEqual(ask({'cost': 1}, **request)['comparison']['probes'], [])
        for unavailable in [{'requires': ['look']}, {'pre': {'open': True}}]:
            result = ask({'cost': 1} | unavailable)
            self.assertEqual((route(result), result['comparison']['probes']), (['direct'], []))
        self.assertEqual(ask({'cost': 1, 'requires': ['look']}, grants=['look'])['status'], 'observe_first')
        self.assertEqual(ask({'cost': 0}, state={'done': True})['cost'], 0)

    def test_compare_probes_without_direct_route(self):
        ways = [{'name': 'yes', 'pre': {'x': True}, 'effects': {'done': True}, 'cost': 1},
                {'name': 'no', 'pre': {'x': False}, 'effects': {'done': True}, 'cost': 3}]
        look = {'name': 'look', 'probe': 'x', 'cost': 2}
        p = {'goal': {'done': True}, 'actions': [*ways, look], 'compare_probes': True}
        self.assertEqual(solve(p)['worst_total'], 5)
        self.assertEqual(solve(p)['comparison']['direct'], {'status': 'exhausted_model'})
        # An outcome with no route left is reported, never hidden behind the one that works.
        stuck = solve(p | {'actions': [ways[0], look]})
        self.assertEqual(stuck['status'], 'exhausted_model')
        self.assertEqual(stuck['comparison']['probes'][0]['if_false'], {'status': 'exhausted_model'})
        self.assertNotIn('worst_total', stuck['comparison']['probes'][0])

    def test_compare_probes_ties_and_shared_limits(self):
        ways = [{'name': f'{fact}_{value}', 'pre': {fact: value}, 'effects': {'done': True}, 'cost': 1}
                for fact in 'xy' for value in (True, False)]
        probes = [{'name': 'see_' + fact, 'probe': fact, 'cost': 1} for fact in 'yx']
        p = {'goal': {'done': True}, 'actions': [*ways, *probes], 'compare_probes': True}
        self.assertEqual(solve(p)['action'], 'see_y')  # equal totals: request order decides
        self.assertEqual(solve(p | {'actions': [*ways, *probes[::-1]]})['action'], 'see_x')
        full = solve(p)
        self.assertTrue(full['comparison']['complete'])
        # One allowance covers everything: direct uses 1 expansion, each outcome 1 more.
        short = solve(p | {'limit': 3})
        self.assertEqual((short['status'], short['expanded'], short['comparison']['complete']), ('observe_first', 3, False))
        self.assertEqual(short['comparison']['probes'][1]['if_true'], {'status': 'limit', 'bound': 'expansions'})
        for limit in (0, 1, 2):
            self.assertEqual((solve(p | {'limit': limit})['status'], solve(p | {'limit': limit})['expanded']), ('limit', limit))
        # A settled direct route survives an unfinished comparison.
        direct = {'name': 'direct', 'effects': {'done': True}, 'cost': 9}
        result = solve(p | {'actions': [direct, *ways, *probes], 'limit': 1})
        self.assertEqual((route(result), result['comparison']['complete']), (['direct'], False))
        with unittest.mock.patch('compass.MAX_STATES', 3):
            result = solve(p | {'limit': 3})
            self.assertEqual((result['status'], result['bound']), ('limit', 'states'))

    def test_dependencies_invalidate_transitively(self):
        chain = {'built': ['source'], 'tested': ['built'], 'released': ['tested'], 'docs_checked': ['docs']}
        p = {'state': dict.fromkeys(['source', 'built', 'tested', 'released', 'docs', 'docs_checked'], True),
             'goal': {'tested': True}, 'actions': [], 'depends': chain}
        self.assertEqual((solve(p)['invalidated'], solve(p)['status']), ([], 'planned'))
        self.assertEqual(solve(p | {'changed': ['source']})['invalidated'], ['built', 'released', 'tested'])
        self.assertEqual(solve(p | {'changed': ['tested']})['invalidated'], ['released'])
        self.assertEqual(solve(p | {'changed': ['source']})['status'], 'exhausted_model')
        self.assertEqual(solve(p | {'changed': ['source'], 'goal': {'source': True, 'docs_checked': True}})['cost'], 0)
        readme = {'state': dict.fromkeys(['source', 'built', 'tested', 'docs'], True), 'goal': {'tested': True},
                  'actions': [], 'depends': {'built': ['source'], 'tested': ['built']}, 'changed': ['source']}
        self.assertEqual(solve(readme)['invalidated'], ['built', 'tested'])
        # A failed check on old content is as outdated as a passing one.
        self.assertEqual(solve(p | {'changed': ['source'], 'state': {'tested': False}})['invalidated'], ['tested'])
        # An old receipt on the input has the same reach. A current receipt protects only its own fact.
        receipts = {'source': {'source': 'git', 'revision': 'A'}, 'tested': {'source': 'ci', 'revision': 'B'}}
        result = solve(p | {'revision': 'B', 'evidence': receipts})
        self.assertEqual((result['stale'], result['invalidated']), (['source'], ['built', 'released']))
        self.assertNotIn('invalidated', solve({k: v for k, v in p.items() if k != 'depends'}))

    def test_dependencies_in_replay_and_search(self):
        actions = [{'name': 'edit', 'effects': {'source': True, 'fixed': True}, 'changes': ['source'], 'cost': 1},
                   {'name': 'test', 'pre': {'source': True, 'tested': None}, 'effects': {'tested': True}, 'cost': 2},
                   {'name': 'edit_and_test', 'effects': {'source': True, 'fixed': True, 'tested': True},
                    'changes': ['source'], 'cost': 4}]
        p = {'state': {'source': True, 'tested': True, 'approved': True, 'notes': True},
             'goal': {'fixed': True, 'tested': True}, 'actions': actions,
             'depends': {'tested': ['source'], 'approved': ['tested']}}
        # The Boolean stays true, so only the declared change can reveal that the check is outdated.
        edited = solve(p | {'validate': ['edit']})
        self.assertEqual((edited['status'], edited['steps'][0]['invalidates']), ('incomplete', ['approved', 'tested']))
        self.assertIs(edited['predicted']['notes'], True)
        self.assertEqual(route(solve(p)), ['edit', 'test'])
        combined = solve(p | {'validate': ['edit_and_test']})
        self.assertEqual((combined['status'], combined['predicted']['approved']), ('valid', None))
        self.assertEqual(combined['steps'][0]['invalidates'], ['approved'])
        undeclared = [{k: v for k, v in a.items() if k != 'changes'} for a in actions]
        self.assertEqual(route(solve(p | {'actions': undeclared})), ['edit'])
        # A new Boolean value is a change in itself.
        self.assertEqual(route(solve(p | {'actions': undeclared, 'state': {'source': False, 'tested': True}})), ['edit', 'test'])

    def test_dependencies_replace_handwritten_invalidation(self):
        p = example('export')
        derived = {'verified': ['csv'], 'zipped': ['csv', 'notes'], 'hashed': ['zipped']}
        declared = copy.deepcopy(p) | {'depends': derived}
        for a in declared['actions']:
            if 'effects' in a:
                a['changes'] = [k for k in ('csv', 'notes', 'zipped') if a['effects'].get(k)]
                a['effects'] = {k: v for k, v in a['effects'].items() if v}
        for state in [{'engine': True}, {'engine': False}, {}, {'csv': True, 'verified': True, 'notes': True},
                      {'engine': False, 'csv': True, 'notes': True, 'zipped': True, 'hashed': True}]:
            self.assertEqual(route(solve(p | {'state': state})), route(solve(declared | {'state': state})))

    def test_branches_respect_dependencies(self):
        # The rebuild replaces the CSV, so an old pass must be rechecked inside each outcome too.
        p = example('export') | {'depends': {'verified': ['csv']}, 'changed': ['csv'], 'compare_probes': True,
                                 'state': {'csv': True, 'verified': True, 'notes': True}, 'goal': {'verified': True}}
        p['actions'] = [a for a in p['actions'] if a['name'] in ('quick', 'portable', 'pack_check', 'detect')]
        result = solve(p)
        self.assertEqual((result['invalidated'], route(result)), (['verified'], ['pack_check']))
        self.assertEqual(result['comparison']['probes'][0]['if_true']['route'], ['pack_check'])

    def test_dependency_errors(self):
        p = {'state': {'a': True}, 'goal': {'b': True}, 'actions': [], 'depends': {'b': ['a']}}
        self.assertEqual(answer(p)['status'], 'exhausted_model')
        write = {'name': 'w', 'effects': {'a': True}}
        for override in [{'depends': {'b': ['a'], 'a': ['b']}}, {'depends': {'a': ['a']}}, {'depends': {'b': 'a'}},
                         {'depends': ['b']}, {'changed': ['typo']}, {'changed': 'a'}, {'depends': {}, 'changed': ['a']},
                         {'actions': [write | {'changes': ['typo']}]},
                         {'actions': [{'name': 'see', 'probe': 'a', 'changes': ['a']}]},
                         {'compare_probes': 1}, {'compare_probes': True, 'validate': []}]:
            self.assertEqual(answer(p | override)['status'], 'bad_input', override)
        self.assertIn('circular depends', answer(p | {'depends': {'b': ['a'], 'a': ['b']}})['error'])

    def test_packs_compose(self):
        packs = {name: example('packs/' + name) for name in ('debugging', 'recovery', 'research', 'review', 'deployment')}
        ship = {'actions': [], 'packs': [packs[k] for k in ('debugging', 'review', 'deployment')],
                'grants': ['edit', 'staging'], 'goal': {'reviewed': True, 'smoke_passed': True, 'rollback_ready': True}}
        plan = solve(ship | {'state': {'symptom': True}})
        self.assertEqual(route(plan)[:6], ['reproduce', 'bisect', 'fix', 'run_tests', 'request_review', 'build_artifact'])
        self.assertEqual(plan['cost'], 21)
        # Findings force an edit, which outdates the test and the staged build from another pack.
        done = dict.fromkeys(['change', 'tested', 'artifact', 'staged', 'smoke_passed', 'rollback_ready'], True)
        again = solve(ship | {'state': done | {'reviewed': False}})
        self.assertEqual(again['steps'][0]['action'], 'address_findings')
        self.assertEqual(again['steps'][0]['invalidates'], sorted(done.keys() - {'change'} | {'reviewed'}))
        self.assertEqual(again['cost'], 14)
        # The review pack alone cannot retest; it says so instead of reusing the old pass.
        alone = ship | {'packs': [packs['review']], 'goal': {'reviewed': True}}
        self.assertEqual(solve(alone | {'state': {'change': True, 'tested': True, 'reviewed': False}})['status'], 'exhausted_model')
        self.assertEqual(solve(ship | {'state': {'symptom': True}, 'grants': []})['status'], 'exhausted_model')
        everything = {'actions': [], 'packs': list(packs.values()), 'grants': ['edit', 'staging', 'restore', 'operate'],
                      'goal': {'service_up': True, 'report': True}, 'compare_probes': True}
        self.assertEqual((solve(everything)['action'], solve(everything)['worst_total']), ('check_backup', 21))

    def test_pack_probe_worth(self):
        def ask(name, goal, **request):
            return solve({'actions': [], 'packs': [example('packs/' + name)], 'goal': goal, 'compare_probes': True,
                          'grants': ['edit', 'restore', 'operate']} | request)
        recovery = ask('recovery', {'service_up': True})
        self.assertEqual((recovery['status'], recovery['comparison']['direct']['cost'], recovery['worst_total']), ('observe_first', 15, 10))
        # A cheap look that pays off only one way loses on the worst case, however likely it seems.
        for name, goal, state, direct, totals in [('debugging', {'tested': True}, {'symptom': True}, 12, (7, 13)),
                                                  ('research', {'report': True}, {}, 11, (9, 12))]:
            result = ask(name, goal, state=state)
            row, = result['comparison']['probes']
            self.assertEqual((result['status'], result['cost']), ('planned', direct))
            self.assertEqual((row['cost'] + row['if_true']['cost'], row['cost'] + row['if_false']['cost']), totals)

    def test_pack_collisions_and_bounds(self):
        pack = example('packs/review')
        p = {'goal': {'reviewed': True}, 'actions': [], 'packs': [pack]}
        self.assertEqual(answer(p | {'packs': [pack, pack]})['error'], 'duplicate action: request_review')
        self.assertEqual(answer(p | {'actions': pack['actions'][:1]})['error'], 'duplicate action: request_review')
        # Dependencies for one fact add up. A later pack cannot quietly drop an earlier input.
        extra = {'actions': [], 'depends': {'reviewed': ['policy']}}
        state = {'change': True, 'policy': True, 'reviewed': True}
        for changed in (['change'], ['policy']):
            result = solve(p | {'packs': [pack, extra], 'state': state, 'changed': changed})
            self.assertEqual(result['invalidated'], ['reviewed'])
        filler = [{'name': f'a{i}', 'effects': {'x': True}} for i in range(63)]
        wide = {'actions': [], 'depends': {'z': [f'f{i}' for i in range(63)]}}
        for override in [{'actions': filler}, {'packs': [pack, wide]}, {'packs': [{'actions': []}] * 17}, {'packs': pack},
                         {'packs': [pack, {'actions': [], 'depends': {'change': ['reviewed']}}]},
                         {'packs': [pack | {'grants': ['edit']}]}, {'packs': [pack | {'state': {'tested': True}}]},
                         {'packs': [{}]}, {'packs': [None]}]:
            self.assertEqual(answer(p | override)['status'], 'bad_input', override)
        self.assertEqual(answer(p | {'actions': filler[:62]})['status'], 'exhausted_model')

    def test_paired_outcomes(self):
        sys.path.insert(0, 'trial')
        self.addCleanup(sys.path.remove, 'trial')
        import paired
        table = paired.compare()
        units = {world: [rows[s]['units'] if rows[s]['completed'] else None for s in paired.STRATEGIES]
                 for world, rows in table.items()}
        # default, receipts, simple conditional, Compass. None: the final check rejected the result.
        self.assertEqual(units, {
            'engine-missing': [10, 10, 9, 9], 'engine-good': [10, 10, 7, 7], 'engine-bad': [10, 10, 13, 13],
            'costly-probe-missing': [10, 10, 11, 10], 'costly-probe-good': [10, 10, 9, 10],
            'known-engine-bad': [12, 12, 12, 12], 'csv-swapped-bad': [None, 10, 10, 10], 'csv-swapped-good': [None, 4, 4, 4]})
        for world, rows in table.items():
            for strategy, row in rows.items():
                self.assertEqual(row['false_success'], strategy == 'default' and world.startswith('csv-swapped'))
        # Scoring plumbing on made-up replies, not agent results.
        reply = {'pair': 0, 'arm': 'assisted', 'world': 'engine-bad', 'rounds': [['detect']], 'usage': None}
        first = paired.score(reply)
        self.assertEqual((first['completed'], first['units'], first['last']), (False, 1, 'engine=true'))
        self.assertIn('Compass advice', first['next_prompt'])
        self.assertNotIn('Compass', paired.score(reply | {'arm': 'plain'})['next_prompt'])
        failed = paired.score(reply | {'rounds': [['detect'], ['quick', 'notes', 'pack_check', 'digest']]})
        self.assertEqual((failed['failures'], failed['units'], 'next_prompt' in failed), (1, 6, True))
        for ending in [{'rounds': [['invent']]}, {'rounds': [], 'error': 'timeout'}, {'error': 'not JSON'},
                       {'world': 'csv-swapped-bad', 'rounds': [['bundle', 'digest']]}]:
            row = paired.score(reply | ending)
            self.assertEqual((row['completed'], 'next_prompt' in row), (False, False), ending)

    def score(self, world, *rounds, **fields):
        """Score a made-up conversation, not an agent result."""
        with unittest.mock.patch.object(sys, 'path', ['trial', *sys.path]):
            import paired
        return paired.score({'pair': 0, 'arm': 'plain', 'world': world, 'rounds': list(rounds), **fields})

    def test_paired_failed_detect_costs_full_price(self):
        for world, units in [('costly-probe-good', 6), ('costly-probe-missing', 6), ('engine-good', 2)]:
            row = self.score(world, ['detect'], ['detect'])
            self.assertEqual((row['units'], row['failures'], row['last']), (units, 1, 'already known'), world)
            self.assertIn(f'Units spent so far: {units}.', row['next_prompt'])
        row = self.score('known-engine-bad', ['detect'])
        self.assertEqual((row['units'], row['failures'], row['last']), (1, 1, 'already known'))

    def test_paired_rejects_rounds_after_the_end(self):
        rebuild = ['all_local']
        row = self.score('engine-missing', ['notes'], rebuild)
        self.assertEqual((row['completed'], row['false_success'], row['units'], row['events']),
                         (False, True, 1, ['notes']))
        usage = {'total_tokens': 7}
        for world, legal, last in [
                ('engine-missing', [['notes']], 'finished'),  # ended without the job being done
                ('engine-missing', [rebuild], 'finished'),
                ('engine-missing', [['detect'], ['notes']], 'finished'),
                ('engine-missing', [['notes', 'invent', 'notes']], 'refused'),
                ('engine-missing', [['detect']] * 6, 'already known')]:
            alone = self.score(world, *legal, usage=usage, error='late timeout')
            self.assertEqual((alone['last'], alone['rounds'], alone['rejected_rounds']), (last, len(legal), 0))
            for surplus in ([rebuild], [['notes'], rebuild], [None]):
                row = self.score(world, *legal, *surplus, usage=usage, error='late timeout')
                # The surplus is reported, and nothing else about the run changes.
                self.assertEqual(row, alone | {'rejected_rounds': len(surplus)})
                self.assertNotIn('next_prompt', self.score(world, *legal, *surplus))

    def test_paired_limits_actions_per_reply(self):
        for reply in (['notes'] * 65, ['all_local'] + ['static'] * 64, 'detect', None):
            row = self.score('engine-missing', ['detect'], reply, ['all_local'])
            self.assertEqual((row['last'], row['events'], row['units'], row['failures']),
                             ('invalid action list', ['detect'], 1, 1), str(reply)[:40])
            self.assertEqual((row['completed'], row['false_success'], row['rounds'], row['rejected_rounds'],
                              'next_prompt' in row), (False, False, 2, 1, False), str(reply)[:40])
        # The limit is per reply, not per conversation.
        row = self.score('engine-missing', ['notes'] * 63 + ['detect'], ['all_local'] + ['static'] * 63)
        self.assertEqual((row['completed'], row['units'], len(row['events'])), (True, 64 + 10 + 63, 128))

    def test_paired_continues_until_the_sixth_round(self):
        rounds = [['detect'], ['quick'], ['runtime'], ['detect'], ['bundle']]  # reveals or fails each time
        row = self.score('engine-missing', *rounds)
        self.assertEqual((row['rounds'], row['failures'], row['units']), (5, 4, 7))
        self.assertIn('Your last actions ran until: missing inputs. Units spent so far: 7.', row['next_prompt'])
        row = self.score('engine-missing', *rounds, ['notes', 'portable', 'pack_check', 'digest'])
        self.assertEqual((row['completed'], row['rounds'], row['units']), (True, 6, 15))
        self.assertNotIn('next_prompt', row)

    def test_command(self):
        recovery = {'goal': {'data_verified': True}, 'grants': ['restore'], 'actions': [],
                    'packs': [example('packs/recovery')], 'compare_probes': True}
        for raw, code, status in [(b'{"goal":{},"goal":true}', 2, 'bad_input'),
                                  (json.dumps(recovery).encode(), 0, 'observe_first'),
                                  (Path('examples/change.json').read_bytes(), 0, 'planned')]:
            proc = subprocess.run([sys.executable, 'compass.py'], input=raw, capture_output=True)
            self.assertEqual((proc.returncode, json.loads(proc.stdout)['status']), (code, status))
