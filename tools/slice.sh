#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# tools/slice.sh CORPUS [N] [K]: prints a folder holding the K-th of N slices of CORPUS (every N-th score, by name), as
# symlinks, for a quick tools/parity.sh run. K defaults to the next slice after the last one taken, so successive runs
# rotate through the whole corpus (state in out/slice-NAME.next). parity.sh labels the run NAME-sliceK.
set -euo pipefail
corpus="${1:?usage: tools/slice.sh CORPUS [N] [K]}"; n="${2:-8}"
root="$(cd "$(dirname "$0")/.." && pwd)"; name="$(basename "$corpus")"; state="$root/out/slice-$name.next"
k="${3:-$(cat "$state" 2>/dev/null || echo 0)}"; k=$((k % n))
dir="$root/out/$name-slice$k"; rm -rf "$dir"; mkdir -p "$dir"
find "$corpus" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \) | LC_ALL=C sort | awk -v n="$n" -v k="$k" 'NR % n == k' |
  while IFS= read -r s; do ln -s "$(cd "$(dirname "$s")" && pwd -P)/$(basename "$s")" "$dir/"; done
echo $(( (k + 1) % n )) > "$state"
echo "$dir"
