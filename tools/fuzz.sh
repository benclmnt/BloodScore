#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Report only. The driver and all corpus work run serially.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export BLOOD_THREADS=1 BLOOD_JOBS=1 JOBS=1 REFERENCE
mkdir -p "$ROOT/out/fuzz"
if [ -z "${FUZZ_DRIVER:-}" ]; then
    export FUZZ_DRIVER="$ROOT/out/fuzz-driver"
    (cd "$ROOT" && blood build fuzz.main --dev -o "$FUZZ_DRIVER")
fi
exec python3 -I "$ROOT/tools/fuzz/batch.py" "$@"
