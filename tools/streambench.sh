#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare independent bounces before timing the same input with a live reader.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$ROOT"
dir="${1:-$REFERENCE/samples/VSCO-2-CE/Keys/Organ}"
if [ ! -d "$dir" ]; then
    echo "Skipped the disk test. See app/streambench/README.md for VSCO CE."
    exit 0
fi
mkdir -p out
scratch="$(mktemp -d out/streambench.XXXXXX)"
trap 'rm -rf "$scratch"' EXIT
blood build --frozen streambench.main -o out/streambench
out/streambench wav "$dir" >"$scratch/first.wav"
out/streambench wav "$dir" >"$scratch/second.wav"
cmp "$scratch/first.wav" "$scratch/second.wav"
if [ "$(uname -s)" = Darwin ]; then
    /usr/bin/time -l out/streambench stress "$dir"
else
    out/streambench stress "$dir"
fi
