#!/usr/bin/env bash
# Use checked-in bytes only; do not expose the host checkout, credentials or daemon.
set -euo pipefail
image=${COMPASS_IMAGE:-hermes-compass-tests:0.23.6}
run=compass-$$-$RANDOM
check_cleanup() {
    local rc=$? ids
    ids=$(docker ps -aq --filter "label=compass.run=$run") || exit 1
    if [[ -n $ids ]]; then printf 'retained: %s\n' "$ids" >&2; exit 1; fi
    exit "$rc"
}
trap check_cleanup EXIT
# No working-tree or ignored data is ever mounted. Test the staged snapshot.
git archive "$(git write-tree)" -- compass.py __init__.py plugin.yaml test_compass.py examples trial |
    docker run --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --memory 1g --cpus 1 --label "compass.run=$run" --tmpfs /scratch:rw,mode=1777 \
        --tmpfs /source:rw,mode=1777 "$image" bash -ec '
        cd /source
        tar xf -
        test "$(git -C /opt/hermes rev-parse HEAD)" = a6d60eda2aa6d0bf59189a79647ca8e35600a141
        python -m unittest -v test_compass
        # Only the shipping adapter belongs in plugin discovery, not the test driver.
        mkdir -p /scratch/hermes-compass
        cp plugin.yaml __init__.py compass.py /scratch/hermes-compass/
        python -m hermes_cli.main plugins validate /scratch/hermes-compass
        python -m hermes_cli.main plugins doctor /scratch/hermes-compass --ci
        python trial/native.py
        python trial/validate.py
        python trial/replay.py trial/answers.json
        python trial/coverage.py trial/portfolios.json
        python trial/contrast.py
    '
