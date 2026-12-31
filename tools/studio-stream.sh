#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The macOS adapter mutes this run. Use an isolated instrument folder.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$ROOT"
dir="${1:-$REFERENCE/samples/VSCO-2-CE/Keys/Organ}"
if [ "$(uname -s)" != Darwin ] || [ ! -d "$dir" ]; then
    echo "Skipped the Studio device test. Requires macOS and the VSCO CE organ."
    exit 0
fi
dir="$(cd "$dir" && pwd)"
mkdir -p out
scratch="$(mktemp -d "$ROOT/out/studio-stream.XXXXXX")"
trap 'rm -rf "$scratch"' EXIT
# Route the stress bank through a real library entry. Keep the loaded
# level and key order identical to streambench and streammac.
export LC_ALL=C
key=60
{
    echo '<global> volume=-38'
    for layer in Loud Quiet; do
        ln -s "$dir/$layer" "$scratch/$layer"
        for file in "$dir/$layer/"*.wav; do
            printf '<region> key=%d sample=%s/%s\n' "$key" "$layer" "${file##*/}"
            key=$((key+1))
        done
    done
} >"$scratch/FluteSusVib.sfz"
[ "$key" -eq 124 ]
BLOODSCORE_SFZ_PROBE="$scratch" BLOOD_NO_VERDICT_CACHE=1 blood test --frozen --release --timeout 180 --show-output app/studio/sampled_tests.blood 2>&1 | tee "$scratch/device.log"
for block in 128 256; do
    grep -Eq "Studio frames=$block pulls=[1-9][0-9]* dry=0 missing=0 jumps=0 .*lead_p99_ns=[1-9]" "$scratch/device.log"
done
