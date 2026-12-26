# Hermes Compass • experimental

A small, dependency-free plan checker and least-cost search tool. It returns advice. It never launches work, changes permissions, stores a mission, or certifies execution. See [results](FINDINGS.md) and [alternatives](RESEARCH.md).

## Run locally

Clone the repository or extract a source ZIP, then enter the directory containing `compass.py`. Use Python 3.10+ (tested on 3.14). No installation, API key, model, Hermes or daemon needed. The following commands use a POSIX shell:

```sh
python3 compass.py < examples/change.json
python3 -m unittest -v test_compass
python3 trial/validate.py
python3 trial/replay.py trial/answers.json
python3 trial/coverage.py trial/portfolios.json
python3 trial/contrast.py
```

The first command searches a change workflow. `validate.py` exposes omitted tests in two actual proposals. The next two commands replay recorded choices against an in-memory CSV/ZIP task and real tests. `contrast.py` compares simple set subtraction with validation and exercises a recovery using a fresh snapshot. They never evaluate model-generated code. Intentionally incomplete and failed samples in those reports are data; a zero process exit means the runner finished, **not** that every assignment succeeded.

```python
from compass import solve
p = {"state": {"implementation": True}, "goal": {"tested": True},
     "actions": [{"name": "inspect", "effects": {"read": True}},
                 {"name": "test", "pre": {"implementation": True},
                  "effects": {"tested": True}, "cost": 2}]}
print(solve(p | {"validate": ["inspect"]}))  # incomplete: still need tested
print(solve(p))                                # planned: test, cost 2
```

## Contract

- `state` is a fresh snapshot. Boolean facts are exact. Null or missing means unknown, **not** false. In a precondition, null asks for unknown explicitly. Omit a key for “don't care”. In an effect, null forgets the old value. `goal` is a nonempty conjunction of booleans. Use a separate fact for an observed runtime check; a source read must not predict it.
- Actions have unique `name`, optional `pre`, either nonempty `effects` or `probe` naming a single observed fact, optional integer `cost` (default 1, 0–1,000,000) and optional `requires` listing permissions already present in snapshot-level `grants`. The search cannot grant itself authority. Caller-supplied grants have **no** enforcement power. Native authorization still applies. Do not model a preference as a permission.
- To validate, add `validate` with a list of action names. No list means search. `valid` means the simulated suffix reaches the goal; `incomplete` exposes the gap, `invalid` the first blocked or unknown step. `observe_and_replan` stops at a probe, not an endorsed suffix. Search returns `planned`, with a zero-length route if already satisfied. Each step explains its matched facts and predictions. `blocked_now` is a backward slice of obstacles at the input, not a mandatory checklist. `investigate_now` names applicable probes in that slice, not an expected-value calculation. Only explicit effects enter search.
- On an observation, supply a new snapshot and call again. Never feed a prediction back as proof. Example: `"revision":"B","state":{"tested":true},"evidence":{"tested":{"source":"ci","revision":"A"}}` makes `tested` unknown. The caller must retract contradicted facts, scope each receipt, flag conflicts as unknown and verify sources. Unannotated facts are taken as supplied. No event log, automatic clock expiry, causal inference or trust verification.
- Uniform-cost graph search, cheapest visit per state, deterministic action order for ties. With nonnegative additive costs, the first goal popped is cheapest for the modeled transitions. `exhausted_model` means no route among the supplied deterministic actions and grants; experiments, new capabilities or another approach can still work. `limit` is inconclusive: default 1,000 expansions, configurable 0–4,096, independent cap of 4,096 distinct states and 64 steps. Up to 64 actions and distinct fact names, names up to 80 characters. Not for large grounded or adversarial models. The CLI also limits input to 65,536 bytes and rejects duplicate JSON keys. `bad_input` exits 2, other structured results exit 0. Library `solve` raises ValueError for malformed JSON-shaped input; `answer` returns a structured error.

## Optional Hermes tool

The entire shipping plugin is `plugin.yaml`, `__init__.py` and `compass.py` together in a directory named `hermes-compass`, plus `LICENSE` for distribution. Use `compass_plan` with exactly the request above; validation is an optional field, not a second tool. Use native skills and judgment to choose the domain. Replan from evidence after a failure or useful discovery. No hooks, live activation or profile edits required for the demonstration.

To reproduce the isolated Hermes smoke, use Docker, Bash and Git. From a source ZIP, initialize a **new disposable** Git repository in the extracted directory and stage the supplied inputs (`git init` then `git add -- compass.py __init__.py plugin.yaml test_compass.py examples trial`). In an existing checkout the verifier reads the index, not unstaged edits. Network is used for image build, not tests:

```sh
docker build $(bash verify.sh --build-args) -t hermes-compass-tests:0.23.6 - < Dockerfile
bash verify.sh
```

The plugin is tested on the stock Hermes releases in [`hermes-pins.txt`](hermes-pins.txt), the only place that lists them. `bash verify.sh --pins` prints them. The first, 0.23.6, is the default. To check another one, set `HERMES_PIN` for both steps:

```sh
export HERMES_PIN=1.1.1
docker build $(bash verify.sh --build-args) -t hermes-compass-tests:$HERMES_PIN - < Dockerfile
bash verify.sh
```

`verify.sh` first checks that the image contains the exact upstream commit for `HERMES_PIN` and stops on any other runtime or an untested pin. `COMPASS_IMAGE` selects a different image for the same pin. The script then runs unit tests, native validation and Doctor, loads the adapter into a temporary profile, dispatches through the real registry, unloads it and runs offline replays. No host home, config, credentials, socket or repository mount. `trial/native.py` is a test driver tied to Hermes internals on the tested releases; it is not part of the plugin. Other releases are untested, not known failures. The core planner uses no Hermes imports. See [the replication notes](FINDINGS.md#replicate) for live comparisons, which consume provider resources and are deliberately not run by tests.

## Contributing and security

See [Contributing](CONTRIBUTING.md) for the development checks and pull request process. For a suspected vulnerability, follow the [security policy](SECURITY.md) before sharing any details.

Licensed under [GPL-3.0-or-later](LICENSE). Experimental source, not a default installation.
