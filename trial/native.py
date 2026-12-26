"""Disposable-home integration exercise; invoke only in the isolated test image."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

from hermes_cli.plugins import PluginManager
from hermes_constants import set_hermes_home_override, reset_hermes_home_override
from tools.registry import registry


def exercise():
    model = json.loads(Path('examples/export.json').read_text())
    states = {'build': {'engine': True}, 'reuse': {'csv': True, 'verified': True, 'notes': True},
              'unknown': {}, 'recovery': {'engine': False, 'csv': True, 'verified': False, 'notes': True},
              'detected': {'engine': False}}
    for case, state in states.items():
        request = model | {'state': state}
        result = json.loads(registry.dispatch('compass_plan', request))
        assert result['status'] == 'planned', result
        route = [s['action'] for s in result['steps']]
        assert json.loads(registry.dispatch('compass_plan', request | {'validate': route}))['status'] == 'valid'
        print(json.dumps({'case': case, 'prediction': route, 'cost': result['cost'],
                          'can_investigate': result['investigate_now']}))
    bad = json.loads(registry.dispatch('compass_plan', model | {'validate': ['upload']}))
    assert bad['status'] == 'invalid' and bad['missing_grants'] == ['publish']
    # The registered schema must admit each optional field, not only the handler.
    compared = json.loads(registry.dispatch('compass_plan', model | {'state': {}, 'compare_probes': True}))
    assert (compared['status'], compared['action'], compared['worst_total']) == ('observe_first', 'detect', 9), compared
    changed = json.loads(registry.dispatch('compass_plan', model | {
        'state': states['reuse'], 'depends': {'verified': ['csv']}, 'changed': ['csv']}))
    assert changed['invalidated'] == ['verified'] and changed['status'] == 'planned', changed
    pack = json.loads(Path('examples/packs/recovery.json').read_text())
    packed = json.loads(registry.dispatch('compass_plan', {
        'goal': {'data_verified': True}, 'grants': ['restore'], 'actions': [], 'packs': [pack]}))
    assert packed['cost'] == 14, packed
    print(json.dumps({'compare_probes': compared['worst_total'], 'invalidated': changed['invalidated'],
                      'pack_cost': packed['cost']}))
    if '--stdin' in sys.argv:
        print(registry.dispatch('compass_plan', json.load(sys.stdin)))


with tempfile.TemporaryDirectory() as scratch:
    home = Path(scratch)
    dest = home / 'plugins' / 'hermes-compass'
    dest.mkdir(parents=True)
    for name in ['__init__.py', 'plugin.yaml', 'compass.py']:
        shutil.copyfile(name, dest / name)
    (home / 'config.yaml').write_text('plugins:\n  enabled: [hermes-compass]\n')
    token = set_hermes_home_override(home)
    manager = PluginManager(scope_key=str(home))
    # Tools are registered in the overlay of the manager that loaded them. Look there both times:
    # a lookup in whichever profile is active could miss a registration left behind by unload.
    scope = manager.scope_key
    try:
        manager.discover_and_load()
        assert registry.get_entry('compass_plan', scope=scope) is not None, manager.list_plugins()
        exercise()
    finally:
        try:
            manager.unload()
            # Unloading must remove the tool; a stale registration would outlive the profile.
            assert registry.get_entry('compass_plan', scope=scope) is None, \
                'compass_plan still registered after unload'
        finally:
            reset_hermes_home_override(token)
    print(json.dumps({'unloaded': True}))
