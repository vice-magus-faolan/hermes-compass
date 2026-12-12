"""Advisory, bounded forward search. Nothing here runs an action."""
from __future__ import annotations

import heapq
import json
import sys
from dataclasses import dataclass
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

    def applies(self, state):
        return not self.denied and not missing(state, self.pre)


def action(item, grants):
    fields(item, 'name pre effects cost requires probe')
    effects = facts(item.get('effects', {}))
    probe = label(item['probe']) if 'probe' in item else None
    check(bool(effects) != bool(probe), 'choose nonempty effects OR an observation-only probe')
    return Action(label(item.get('name')), facts(item.get('pre', {})), effects,
                  integer(item.get('cost', 1), 1000000),
                  sorted(set(names(item.get('requires', []))) - grants), probe)


def snapshot(problem):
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
    return state, stale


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


def explain(state, goal, actions):
    needed = relevant(state, goal, actions)
    blocked = {a.name: {'unmet': missing(state, a.pre), 'missing_grants': a.denied}
               for a in actions if needed.intersection(a.effects.items()) and not a.applies(state)}
    probes = [a for a in actions if a.probe and state.get(a.probe) is None and a.applies(state)
              and any(k == a.probe and v is not None for k, v in needed)]
    return {'goal_gap': missing(state, goal), 'blocked_now': blocked,
            'investigate_now': [a.name for a in sorted(probes, key=lambda a: a.cost)]}


def replay(state, goal, actions, route):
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
        state = state | a.effects
    gap = missing(state, goal)
    return {'status': 'incomplete' if gap else 'valid', 'steps': steps, 'cost': total,
            'predicted': state, 'predicted_gap': gap}


def trace(parent, end):
    route = []
    while end in parent:
        end, name = parent[end]
        route.append(name)
    return route[::-1]


def search(state, goal, actions, limit):
    start = key(state)
    serial = count()
    queue = [(0, next(serial), start)]
    best = {start: 0}
    parent = {}
    expanded = 0
    moves = [a for a in actions.values() if not a.probe and not a.denied]
    while queue:
        cost, _, current = heapq.heappop(queue)
        if best[current] != cost:
            continue
        here = dict(current)
        if not missing(here, goal):
            route = trace(parent, current)
            if len(route) > 64:
                return {'status': 'limit', 'bound': 'steps', 'expanded': expanded}
            return replay(state, goal, actions, route) | {'status': 'planned', 'expanded': expanded}
        if expanded >= limit:
            return {'status': 'limit', 'bound': 'expansions', 'expanded': expanded}
        expanded += 1
        for move in moves:
            if not move.applies(here):
                continue
            target = key(here | move.effects)
            candidate = cost + move.cost
            if candidate >= best.get(target, float('inf')):
                continue
            if target not in best and len(best) >= MAX_STATES:
                return {'status': 'limit', 'bound': 'states', 'expanded': expanded}
            best[target] = candidate
            parent[target] = current, move.name
            heapq.heappush(queue, (candidate, next(serial), target))
    return {'status': 'exhausted_model', 'expanded': expanded}


def solve(problem: dict) -> dict:
    """Plan or validate against a fresh snapshot; never promote a prediction to evidence."""
    fields(problem, 'state goal actions grants revision evidence limit validate')
    state, stale = snapshot(problem)
    goal = facts(problem.get('goal'))
    check(goal and None not in goal.values(), 'need a nonempty goal of known values')
    grants = set(names(problem.get('grants', [])))
    specs = problem.get('actions')
    if not isinstance(specs, list) or len(specs) > 64:
        raise ValueError('expected up to 64 actions')
    actions = {a.name: a for a in (action(item, grants) for item in specs)}
    check(len(actions) == len(specs), 'duplicate action')
    vocabulary = set(state) | set(goal)
    for a in actions.values():
        vocabulary.update(a.pre, a.effects, [a.probe] if a.probe else [])
    check(len(vocabulary) <= 64, 'maximum 64 distinct facts')
    limit = integer(problem.get('limit', 1000), MAX_STATES)
    info = explain(state, goal, actions.values())
    if 'validate' in problem:
        result = replay(state, goal, actions, names(problem['validate']))
    else:
        result = search(state, goal, actions, limit)
    return {'advisory': True, 'stale': stale, **info, **result}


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
