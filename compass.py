"""Advisory, bounded forward search. Nothing here runs an action."""
from __future__ import annotations

import heapq
import json
import sys
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from itertools import count

Facts = dict[str, bool | None]
Key = frozenset[tuple[str, bool]]
MAX_STATES = 4096


def check(condition, message):
    if not condition:
        raise ValueError(message)


def label(value):
    check(isinstance(value, str) and value.strip() and len(value) <= 80, 'expected short nonempty name')
    return value


def names(values):
    check(isinstance(values, list) and len(values) <= 64, 'expected up to 64 names')
    return [label(x) for x in values]


def fields(obj, allowed):
    check(isinstance(obj, dict) and obj.keys() <= set(allowed.split()), 'unexpected field or non-object: ' + str(allowed))


def facts(obj) -> Facts:
    check(isinstance(obj, dict) and len(obj) <= 64, 'expected at most 64 facts')
    for name, value in obj.items():
        label(name)
        check(value is None or type(value) is bool, 'use true, false or null for ' + name)
    return obj.copy()


def integer(number, maximum):
    check(type(number) is int and 0 <= number <= maximum, f'expected integer 0..{maximum}')
    return number


def key(state: Facts) -> Key:
    # Forgetting a fact is indistinguishable from never having learned it.
    return frozenset((k, v) for k, v in state.items() if v is not None)


def missing(state, required):
    return {k: {'need': v, 'have': state.get(k)} for k, v in required.items() if state.get(k) is not v}


@dataclass(frozen=True)
class Action:
    name: str
    pre: Facts
    effects: Facts
    cost: int
    denied: list[str]
    probe: str | None
    changes: list[str]

    def applies(self, state):
        return not self.denied and not missing(state, self.pre)

    def after(self, state, dependents):
        # The action's own effects are applied last: it may replace an input and recheck the result.
        changed = self.changes + [k for k, v in self.effects.items() if state.get(k) is not v]
        return outdate(state, changed, dependents) | self.effects


def action(item, grants):
    fields(item, 'name pre effects cost requires probe changes')
    effects = facts(item.get('effects', {}))
    probe = label(item['probe']) if 'probe' in item else None
    changes = names(item.get('changes', []))
    check(bool(effects) != bool(probe), 'choose nonempty effects OR an observation-only probe')
    check(not (probe and changes), 'a probe observes; it cannot declare changes')
    return Action(label(item.get('name')), facts(item.get('pre', {})), effects,
                  integer(item.get('cost', 1), 1000000),
                  sorted(set(names(item.get('requires', []))) - grants), probe, changes)


def combine(problem):
    """Join the request's actions and dependencies with its reusable packs."""
    packs = problem.get('packs', [])
    check(isinstance(packs, list) and len(packs) <= 16, 'expected up to 16 packs')
    for pack in packs:
        fields(pack, 'actions depends')
    specs, inputs = [], {}
    for part in [problem, *packs]:
        actions, depends = part.get('actions'), part.get('depends', {})
        check(isinstance(actions, list) and len(specs) + len(actions) <= 64, 'expected up to 64 actions')
        check(isinstance(depends, dict) and len(depends) <= 64, 'expected depends by fact')
        specs += actions
        for name, sources in depends.items():
            inputs.setdefault(label(name), set()).update(names(sources))
    return specs, inputs


def downstream(inputs):
    """Map each input to every fact derived from it, directly or through other facts."""
    try:
        order = [*TopologicalSorter({k: sorted(v) for k, v in inputs.items()}).static_order()]
    except CycleError as exc:
        raise ValueError('circular depends: ' + ', '.join(exc.args[1])) from None
    dependents = {}
    for name in reversed(order):  # derived facts first, so each one's own set is complete
        for source in inputs.get(name, ()):
            dependents.setdefault(source, set()).update({name}, dependents.get(name, ()))
    return dependents


def outdate(state, changed, dependents, fresh=()):
    lost = set().union(*(dependents.get(name, ()) for name in changed)).difference(fresh)
    return {k: None if k in lost else v for k, v in state.items()}


def forgotten(before, after):
    return sorted(k for k, v in before.items() if v is not None and after[k] is None)


def snapshot(problem, dependents):
    state = facts(problem.get('state', {}))
    revision = problem.get('revision')
    evidence = problem.get('evidence', {})
    check(isinstance(evidence, dict) and len(evidence) <= 64, 'expected evidence by fact')
    stale = []
    for name, record in evidence.items():
        fields(record, 'revision source')
        check(name in state, 'evidence must reference a state fact')
        label(record.get('source'))
        if label(record.get('revision')) != label(revision):
            stale.append(name)
            state[name] = None
    changed = names(problem.get('changed', []))
    check(dependents or not changed, 'changed has no meaning without depends')
    for name in changed:
        check(name in state or name in dependents, 'changed names an unknown fact: ' + name)
    # A receipt for the current revision was taken after the change, so it protects its own fact.
    current = outdate(state, stale + changed, dependents, evidence.keys() - set(stale))
    return current, stale, forgotten(state, current)


def relevant(state, goal, actions):
    # Diagnostic only. Don't suggest re-acquiring known inputs or deliberately
    # forgetting a fact just to open up a different way to make the goal.
    needed = {(k, v) for k, v in goal.items() if state.get(k) is not v}
    previous = -1
    while previous != len(needed):
        previous = len(needed)
        for a in actions:
            if not a.denied and needed.intersection(a.effects.items()):
                needed.update((k, v) for k, v in a.pre.items() if v is not None and state.get(k) is not v)
    return needed


def available_probes(state, actions):
    # Cheapest first, request order for ties. A known fact leaves nothing to observe.
    return sorted((a for a in actions if a.probe and state.get(a.probe) is None and a.applies(state)),
                  key=lambda a: a.cost)


def explain(state, goal, actions):
    needed = relevant(state, goal, actions)
    blocked = {a.name: {'unmet': missing(state, a.pre), 'missing_grants': a.denied}
               for a in actions if needed.intersection(a.effects.items()) and not a.applies(state)}
    useful = {k for k, v in needed if v is not None}
    return {'goal_gap': missing(state, goal), 'blocked_now': blocked,
            'investigate_now': [a.name for a in available_probes(state, actions) if a.probe in useful]}


def replay(state, goal, actions, dependents, route):
    steps = []
    total = 0
    for name in route:
        a = actions.get(name)
        if not a:
            return {'status': 'invalid', 'at': len(steps), 'unknown_action': name}
        if not a.applies(state):
            return {'status': 'invalid', 'at': len(steps), 'action': name,
                    'unmet': missing(state, a.pre), 'missing_grants': a.denied}
        if a.probe:
            return {'status': 'observe_and_replan', 'at': len(steps), 'observe': a.probe,
                    'unchecked_suffix': len(route) - len(steps) - 1}
        steps.append({'action': name, 'matched': a.pre, 'predicts': a.effects, 'cost': a.cost})
        total += a.cost
        before, state = state, a.after(state, dependents)
        lost = [k for k in forgotten(before, state) if k not in a.effects]
        if lost:
            steps[-1]['invalidates'] = lost
    gap = missing(state, goal)
    return {'status': 'incomplete' if gap else 'valid', 'steps': steps, 'cost': total,
            'predicted': state, 'predicted_gap': gap}


def trace(parent, end):
    route = []
    while end in parent:
        end, name = parent[end]
        route.append(name)
    return route[::-1]


class Work:
    """One request's search allowance, shared by the direct route and every probe outcome."""

    def __init__(self, limit):
        self.limit = limit
        self.expanded = 0
        self.states = 0

    def stopped(self, bound):
        return {'status': 'limit', 'bound': bound, 'expanded': self.expanded}


def search(state, goal, actions, dependents, work):
    if work.states >= MAX_STATES:
        return work.stopped('states')
    start = key(state)
    serial = count()
    queue = [(0, next(serial), start)]
    best = {start: 0}
    work.states += 1
    parent = {}
    moves = [a for a in actions.values() if not a.probe and not a.denied]
    while queue:
        cost, _, current = heapq.heappop(queue)
        if best[current] != cost:
            continue
        here = dict(current)
        if not missing(here, goal):
            route = trace(parent, current)
            if len(route) > 64:
                return work.stopped('steps')
            return replay(state, goal, actions, dependents, route) | {'status': 'planned', 'expanded': work.expanded}
        if work.expanded >= work.limit:
            return work.stopped('expansions')
        work.expanded += 1
        for move in moves:
            if not move.applies(here):
                continue
            target = key(move.after(here, dependents))
            candidate = cost + move.cost
            if candidate >= best.get(target, float('inf')):
                continue
            if target not in best:
                if work.states >= MAX_STATES:
                    return work.stopped('states')
                work.states += 1
            best[target] = candidate
            parent[target] = current, move.name
            heapq.heappush(queue, (candidate, next(serial), target))
    return {'status': 'exhausted_model', 'expanded': work.expanded}


def summary(result):
    if result['status'] == 'planned':
        return {'status': 'planned', 'cost': result['cost'], 'route': [s['action'] for s in result['steps']]}
    return {k: result[k] for k in ('status', 'bound') if k in result}


def compare_probes(state, goal, actions, dependents, work):
    """Weigh the direct route against one observation followed by the dearer of its two outcomes.

    Neither outcome is assumed to have happened. The caller observes, then asks again.
    """
    direct = search(state, goal, actions, dependents, work)
    rows = []
    comparison = {'direct': summary(direct), 'probes': rows, 'complete': direct['status'] != 'limit'}
    if direct['status'] == 'limit':  # without a settled direct route there is nothing to beat
        return direct | {'comparison': comparison}
    lowest, choice, stopped = direct.get('cost', float('inf')), None, None
    for probe in available_probes(state, actions.values()):
        row = {'action': probe.name, 'observe': probe.probe, 'cost': probe.cost}
        rows.append(row)
        if probe.cost >= lowest:
            row['skipped'] = 'the probe alone costs at least the best total so far'
            continue
        outcomes = [search(state | {probe.probe: value}, goal, actions, dependents, work)
                    for value in (True, False)]
        row['if_true'], row['if_false'] = map(summary, outcomes)
        stopped = next((r for r in outcomes if r['status'] == 'limit'), stopped)
        if all(r['status'] == 'planned' for r in outcomes):
            row['worst_total'] = probe.cost + max(r['cost'] for r in outcomes)
            if row['worst_total'] < lowest:
                lowest, choice = row['worst_total'], row
    comparison['complete'] = stopped is None
    if choice:
        result = {'status': 'observe_first', 'action': choice['action'], 'observe': choice['observe'],
                  'worst_total': lowest}
    elif stopped and direct['status'] == 'exhausted_model':
        result = stopped  # an unchecked outcome could still reach the goal
    else:
        result = direct
    return result | {'expanded': work.expanded, 'comparison': comparison}


def load_actions(problem, known):
    """Parse actions and dependencies; `known` holds the fact names already in use."""
    specs, inputs = combine(problem)
    grants = set(names(problem.get('grants', [])))
    actions = {}
    vocabulary = known.union(inputs, *inputs.values())
    for item in specs:
        a = action(item, grants)
        check(a.name not in actions, 'duplicate action: ' + a.name)
        actions[a.name] = a
        vocabulary.update(a.pre, a.effects, [a.probe] if a.probe else [])
    check(len(vocabulary) <= 64, 'maximum 64 distinct facts')
    for a in actions.values():
        check(vocabulary.issuperset(a.changes), a.name + ' changes an unknown fact')
    return actions, downstream(inputs)


def solve(problem: dict) -> dict:
    """Plan or validate against a fresh snapshot; never promote a prediction to evidence."""
    fields(problem, 'state goal actions packs depends grants revision evidence changed limit validate compare_probes')
    goal = facts(problem.get('goal'))
    check(goal and None not in goal.values(), 'need a nonempty goal of known values')
    comparing = problem.get('compare_probes', False)
    check(type(comparing) is bool, 'use true or false for compare_probes')
    check(not (comparing and 'validate' in problem), 'compare_probes applies to search, not validate')
    actions, dependents = load_actions(problem, set(goal).union(facts(problem.get('state', {}))))
    state, stale, invalidated = snapshot(problem, dependents)
    work = Work(integer(problem.get('limit', 1000), MAX_STATES))
    info = {'advisory': True, 'stale': stale, **explain(state, goal, actions.values())}
    if dependents:
        info['invalidated'] = invalidated
    if 'validate' in problem:
        result = replay(state, goal, actions, dependents, names(problem['validate']))
    else:
        result = (compare_probes if comparing else search)(state, goal, actions, dependents, work)
    return info | result


def answer(problem):
    try:
        return solve(problem)
    except ValueError as exc:
        return {'status': 'bad_input', 'error': str(exc)}


def unique(pairs):
    obj = dict(pairs)
    check(len(pairs) == len(obj), 'duplicate JSON field')
    return obj


if __name__ == '__main__':
    try:
        raw = sys.stdin.buffer.read(65537)
        check(len(raw) <= 65536, 'request exceeds 65536 bytes')
        output = answer(json.loads(raw, object_pairs_hook=unique))
    except (ValueError, RecursionError) as exc:
        output = {'status': 'bad_input', 'error': str(exc)}
    print(json.dumps(output, sort_keys=True))
    sys.exit(2 if output['status'] == 'bad_input' else 0)
