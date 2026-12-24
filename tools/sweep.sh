#!/usr/bin/env bash
# Audited runs of tools/monkey.py over every 9th vtest score. Exit 1 if a run failed.
#   tools/sweep.sh SEED [RUNS=200] [LENGTH=30] [SLICE=0..8]     (needs app/studio/studio; logs in out/sweep.N)
# One run at a time, as the machine is shared; SHARDS=4 does RUNS in each of four at once.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$ROOT" && mkdir -p out
seed="${1:?usage: tools/sweep.sh SEED [RUNS] [LENGTH] [SLICE]}"; runs="${2:-200}"; length="${3:-30}"; slice="${4:-0}"
shards="${SHARDS:-1}"
ls "$REFERENCE"/src/vtest/scores/*.msc[xz] | awk -v s="$slice" 'NR % 9 == s' >out/sweep.scores
for ((k = 0; k < shards; k++)); do
  first=$((seed + k * 10000))
  # shellcheck disable=SC2046
  (python3 tools/monkey.py $first $((first + runs)) "$length" --audit $(cat out/sweep.scores) >out/sweep.$k 2>&1; echo "exit $?" >>out/sweep.$k) &
done
wait
bad=0
for ((k = 0; k < shards; k++)); do tail -20 out/sweep.$k; grep -q '^exit 0' out/sweep.$k || bad=1; done
exit $bad
