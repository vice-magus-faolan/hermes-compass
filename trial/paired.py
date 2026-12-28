"""Offline paired runs: one hidden world, one operator, different ways to choose the next step.

Modeled costs only choose routes. The bytes produced by the replay fixture decide success.
Nothing here calls a model. Agent samples are scored from a file; see paired-agents.md.
"""
import csv
import inspect
import io
import json
from pathlib import Path
import sys

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from compass import solve
from replay import COST, ROWS, Job, export, sha

MODEL = json.loads(Path('examples/export.json').read_text())
DEPENDS = {'verified': ['csv'], 'zipped': ['csv', 'notes'], 'hashed': ['zipped']}
MAX_ASKS = 6
MAX_ACTIONS = 64  # per reply, as in Job.run; advance() feeds it one action at a time


class World(Job):
    """The replay fixture with an explicit hidden engine, probe price and CSV replacement."""

    def __init__(self, case, engine=False, healthy=False, detect=1, swap=None):
        super().__init__(case)
        self.hidden, self.healthy, self.detect = engine, healthy, detect
        if swap:
            self.data = swap  # the recorded pass still describes the previous bytes

    def outdated(self):
        return bool(self.receipt) and self.receipt != sha(self.data)

    def test(self):
        if self.outdated():
            self.receipt = None
        super().test()

    def replace(self, name):
        super().replace(name)
        if name == 'quick' and self.healthy:
            self.data = export(False)

    def perform(self, name):
        if name == 'detect':
            self.units += self.detect - COST['detect']  # before the attempt: a failed one costs the same
        super().perform(name)
        if name == 'detect':
            self.engine = self.hidden

    def snapshot(self):
        """What a caller has on record, plus the inputs it knows were replaced since."""
        state = {'engine': self.engine, 'csv': bool(self.data), 'notes': self.notes,
                 'verified': self.receipt if self.receipt is None else bool(self.receipt),
                 'zipped': bool(self.zip), 'hashed': bool(self.digest)}
        return state, ['csv'] if self.outdated() else []

    def advance(self, route):
        """Run a route until it ends, fails or reveals something. Return what the operator saw."""
        if type(route) is not list or len(route) > MAX_ACTIONS:
            self.blocked = True
            return 'invalid action list'
        for name in route:
            seen = self.run([name])
            if name == 'detect' and seen == 'engine=false':  # the fixture's fixed reply
                return 'engine=' + str(self.engine).lower()
            if seen not in ('complete', 'incomplete'):
                return seen
        return 'finished'


def refreshed():
    text = io.StringIO(newline='')
    csv.writer(text, lineterminator='\n').writerows(ROWS)
    return text.getvalue().encode()


WORLDS = {
    'engine-missing': dict(case='unknown'),
    'engine-good': dict(case='unknown', engine=True, healthy=True),
    'engine-bad': dict(case='unknown', engine=True),
    'costly-probe-missing': dict(case='unknown', detect=3),
    'costly-probe-good': dict(case='unknown', engine=True, healthy=True, detect=3),
    'known-engine-bad': dict(case='build', engine=True),
    'csv-swapped-bad': dict(case='reuse', swap=export(True)),
    'csv-swapped-good': dict(case='reuse', swap=refreshed()),
}


def request(state, detect):
    actions = [a | {'cost': detect} if a['name'] == 'detect' else a for a in MODEL['actions']]
    return MODEL | {'state': state, 'actions': actions}


def chosen(result):
    if result['status'] == 'observe_first':
        return [result['action']], result['worst_total']
    return [step['action'] for step in result.get('steps', [])], result.get('cost')


def default(state, changed, detect):
    """Behavior before v0.2: search around unknowns; no way to say that a true fact changed."""
    return chosen(solve(request(state, detect)))


def receipts(state, changed, detect):
    """Before v0.2, with the caller attaching a dated receipt to every checked fact by hand."""
    dated = {k: {'source': 'record', 'revision': 'old' if changed else 'new'} for k in ('verified', 'zipped', 'hashed')}
    return chosen(solve(request(state, detect) | {'revision': 'new', 'evidence': dated}))


def simple(state, changed, detect):
    """A conditional written for this one job. No planner."""
    if state['engine'] is None and not state['csv']:
        return ['detect'], None
    route, checked = [], state['verified'] and not changed
    if not state['csv'] or state['verified'] is False:
        route, checked = ['quick' if state['engine'] else 'portable'], False
    if not state['notes']:
        route.append('notes')
    return route + ['bundle' if checked else 'pack_check', 'digest'], None


def assisted(state, changed, detect):
    return request(state, detect) | {'compare_probes': True, 'depends': DEPENDS, 'changed': changed}


def compass(state, changed, detect):
    return chosen(solve(assisted(state, changed, detect)))


STRATEGIES = {'default': default, 'receipts': receipts, 'simple': simple, 'compass': compass}


def play(world, choose):
    asks, failures, forecast, seen = 0, 0, None, None
    while seen != 'finished' and asks < MAX_ASKS:
        route, modeled = choose(*world.snapshot(), world.detect)
        forecast = modeled if not asks else forecast
        asks += 1
        seen = world.advance(route)
        failures += seen != 'finished' and not seen.startswith('engine=')
    done = world.complete()
    return {'completed': done, 'false_success': seen == 'finished' and not done, 'units': world.units,
            'failures': failures, 'asks': asks, 'forecast': forecast, 'events': world.events}


def compare():
    """Rows per world. `extra` is measured against the cheapest strategy that really completed."""
    table = {}
    for name, spec in WORLDS.items():
        rows = {label: play(World(**spec), choose) for label, choose in STRATEGIES.items()}
        best = min(row['units'] for row in rows.values() if row['completed'])
        for row in rows.values():
            row['extra'] = row['units'] - best if row['completed'] else None
        table[name] = rows
    return table


def setup():
    """Bytes someone must write and maintain before the first decision. Not tokens and not time."""
    def size(value):
        return len(json.dumps(value, separators=(',', ':')).encode())
    return {'simple': len(inspect.getsource(simple).encode()), 'default': size(MODEL),
            'compass': size(assisted(MODEL['state'], [], 1))}


def advice(state, changed, detect):
    result = solve(assisted(state, changed, detect))
    brief = {k: result[k] for k in ('status', 'action', 'worst_total', 'invalidated') if result.get(k)}
    return brief | {k: result['comparison'][k] for k in ('direct', 'probes')}


def situation(world):
    state, changed = world.snapshot()
    facts = ', '.join(f'{k}=' + {None: 'unknown'}.get(v, str(v).lower()) for k, v in state.items())
    note = ' The CSV was replaced after its last recorded check.' if changed else ''
    return f'On record: {facts}.{note}'


def prompt(world, seen=None, help_arm=False):
    text = Path('trial/paired-brief.txt').read_text().replace('DETECT_COST', str(world.detect))
    text += (f'Your last actions ran until: {seen}. Units spent so far: {world.units}.\n' if seen else '')
    text += situation(world) + '\n'
    if help_arm:
        text += ('Compass advice (predictions from a model, not observations; use or ignore):\n'
                 + json.dumps(advice(*world.snapshot(), world.detect)) + '\n')
    return text


def score(record):
    """Replay one recorded agent conversation. Usage is copied as reported, never estimated.

    Rounds after a finished route, a refusal, an invalid action list or the sixth round are
    counted as rejected and never performed. `error` does not stop the replay: rounds recorded
    after one are still performed, so check for them by hand before scoring.
    """
    world, seen = World(**WORLDS[record['world']]), None
    failures = played = 0
    for route in record['rounds'][:MAX_ASKS]:
        if seen == 'finished' or world.blocked:
            break
        seen = world.advance(route)
        played += 1
        failures += seen != 'finished' and not seen.startswith('engine=')
    done = world.complete() and not world.blocked
    row = {k: record.get(k) for k in ('pair', 'arm', 'world', 'model', 'usage', 'seconds', 'error')}
    row |= {'completed': done, 'false_success': seen == 'finished' and not done, 'units': world.units,
            'failures': failures, 'rounds': played, 'rejected_rounds': len(record['rounds']) - played,
            'events': world.events, 'last': seen}
    ended = seen in (None, 'finished') or world.blocked or record.get('error') or played >= MAX_ASKS
    if not ended:
        row['next_prompt'] = prompt(world, seen, record['arm'] == 'assisted')
    return row


def main(args):
    if args[:1] == ['--prompt']:
        print(prompt(World(**WORLDS[args[1]]), help_arm='--assisted' in args), end='')
    elif args[:1] == ['--score']:
        for record in json.loads(Path(args[1]).read_text()):
            print(json.dumps(score(record)))
    elif not args:
        for world, rows in compare().items():
            for label, row in rows.items():
                print(json.dumps({'world': world, 'strategy': label, **row}))
        print(json.dumps({'setup_bytes': setup()}))
    else:
        raise SystemExit('usage: paired.py [--prompt WORLD [--assisted] | --score FILE]')


if __name__ == '__main__':
    main(sys.argv[1:])
