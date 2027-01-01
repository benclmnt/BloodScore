#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Render the installed library and check the floating-point mix before
# any conversion to integer PCM. The limiter must keep every sample in range.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
score=${1:-"$REFERENCE/big/Beethoven_Op.125_4.mscz"}
output=${2:-"$ROOT/out/orchestra.wav"}
library=${3:-"$REFERENCE/samples"}
export MS_BASIC_SF3="${MS_BASIC_SF3:-$REFERENCE/MuseScore 4.app/Contents/Resources/sound/MS Basic.sf3}"
log=$(mktemp)
trap 'rm -f "$log"' EXIT
mkdir -p "$(dirname "$output")"
BLOODSCORE_SFZ_STATS=1 "${BSCORE:-$ROOT/app/bscore/bscore}" "$score" -o "$output" --sfz "$library" 2>&1 | tee "$log"
grep -Eq 'sfz_sections=[1-9][0-9]* .* clips=0$' "$log" || {
    echo "Expected a mapped WAV with zero clipped samples." >&2
    exit 1
}
