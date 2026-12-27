#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Report only unless --file is supplied. Run corpus work serially.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export BLOOD_THREADS=1 BLOOD_JOBS=1 JOBS=1 REFERENCE
mkdir -p "$ROOT/out/edittest"
if [ -z "${EDITTEST_DRIVER:-}" ]; then
    export EDITTEST_DRIVER="$ROOT/out/edittest-driver"
    (cd "$ROOT" && blood build edittest.main --dev -o "$EDITTEST_DRIVER")
fi
exec python3 -IB "$ROOT/tools/edittest/batch.py" "$@"
