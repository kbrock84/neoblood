#!/usr/bin/env bash
# Run from experiments/worker on Linux after building the executable.
set -eu
if [ "$(id -u)" = 0 ]; then echo "Run as a non-root user" >&2; exit 1; fi
data=$(mktemp -d)
trap 'rm -f "$data/worker.db" "$data/worker.db-wal" "$data/worker.db-shm"; rmdir "$data"' EXIT
step() {
    expected=$1
    shift
    result=$(docker run --rm --pull=never --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
        -v "$PWD/.blood/worker:/worker:ro" -v "$data:/data" -w /data \
        ubuntu:26.04 /worker "$@" normal 2>&1) || { echo "$result"; exit 1; }
    echo "$result"
    test "$result" = "$expected"
}
step 'start 0'    start    task 0  0 plan-a
step 'dispatch 1' dispatch task 0  0 -
step 'inspect 2'  inspect  task 10 0 -
step 'finish 2'   finish   task 11 2 receipt
step 'rejected'   dispatch task 12 0 -
