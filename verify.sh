#!/usr/bin/env bash
# Use checked-in bytes only; do not expose the host checkout, credentials or daemon.
set -euo pipefail
fail() { printf '%s\n' "$*" >&2; exit 2; }

releases=() commits=()
while read -r release commit extra || [[ -n $release ]]; do
    [[ -z $release || $release == \#* ]] && continue
    [[ $release =~ ^[0-9]+(\.[0-9]+)+$ && $commit =~ ^[0-9a-f]{40}$ && -z $extra ]] ||
        fail "hermes-pins.txt: expected 'RELEASE FULL_COMMIT', found '$release $commit $extra'"
    [[ " ${releases[*]} ${commits[*]} " != *" $release "* && " ${commits[*]} " != *" $commit "* ]] ||
        fail "hermes-pins.txt: duplicate entry for $release"
    releases+=("$release") commits+=("$commit")
done < "$(dirname "${BASH_SOURCE[0]}")/hermes-pins.txt"
# A second release is needed to prove that the wrong runtime is rejected.
((${#releases[@]} >= 2)) || fail 'hermes-pins.txt: need at least two releases'

pin=${HERMES_PIN:-${releases[0]}} expected=
for i in "${!releases[@]}"; do
    if [[ ${releases[i]} == "$pin" ]]; then expected=${commits[i]}; fi
done
[[ -n $expected ]] || fail "unsupported HERMES_PIN $pin (tested: ${releases[*]})"

case ${1:-} in
    '') ;;
    --pins)
        for i in "${!releases[@]}"; do printf '%s %s\n' "${releases[i]}" "${commits[i]}"; done
        exit ;;
    --build-args)
        printf -- '--build-arg HERMES_TAG=v%s --build-arg HERMES_COMMIT=%s\n' "$pin" "$expected"
        exit ;;
    --matrix)
        # Each image is also checked against the next release's pin, which must be refused.
        separator=
        printf '{"include":['
        for i in "${!releases[@]}"; do
            next=$(((i + 1) % ${#releases[@]}))
            printf '%s{"pin":"%s","commit":"%s","other":"%s","other_commit":"%s"}' "$separator" \
                "${releases[i]}" "${commits[i]}" "${releases[next]}" "${commits[next]}"
            separator=,
        done
        printf ']}\n'
        exit ;;
    *) fail 'usage: [HERMES_PIN=RELEASE] bash verify.sh [--pins | --build-args | --matrix]' ;;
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
        python trial/paired.py
    '
