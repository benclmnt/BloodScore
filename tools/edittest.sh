#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Report only unless --file is supplied. Run corpus work serially.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export BLOOD_THREADS=1 BLOOD_JOBS=1 JOBS=1 REFERENCE
mkdir -p "$ROOT/out/edittest"
export MSCORE BSCORE
case " $* " in
  *" --layout "*|*" --layout-replay "*)
    if [ ! -x "$BSCORE" ]; then (cd "$ROOT" && blood build bscore.main -o "$BSCORE"); fi
    ;;
  *)
    if [ -z "${EDITTEST_DRIVER:-}" ]; then
        export EDITTEST_DRIVER="$ROOT/out/edittest-driver"
        (cd "$ROOT" && blood build edittest.main --dev -o "$EDITTEST_DRIVER")
    fi
    ;;
esac
exec "$PYTHON" -IB "$ROOT/tools/edittest/batch.py" "$@"
