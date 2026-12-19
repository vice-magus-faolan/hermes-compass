#!/usr/bin/env bash
# Use checked-in bytes only; do not expose the host checkout, credentials or daemon.
set -euo pipefail
# Each tested Hermes release and the exact upstream commit its image must contain.
pin=${HERMES_PIN:-0.23.6}
case $pin in
    0.23.6) expected=a6d60eda2aa6d0bf59189a79647ca8e35600a141 ;;
    1.0.7) expected=364f6582025d4c9c85690e1030924699f175b02d ;;
    *) printf 'unsupported HERMES_PIN %s (tested: 0.23.6, 1.0.7)\n' "$pin" >&2; exit 2 ;;
esac
image=${COMPASS_IMAGE:-hermes-compass-tests:$pin}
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
        --tmpfs /source:rw,mode=1777 -e HERMES_EXPECTED="$expected" "$image" bash -ec '
        cd /source
        tar xf -
        actual=$(git -C /opt/hermes rev-parse HEAD)
        if [ "$actual" != "$HERMES_EXPECTED" ]; then
            echo "wrong Hermes runtime: expected $HERMES_EXPECTED, found $actual" >&2
            exit 3
        fi
        echo "Hermes runtime $actual"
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
