#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Report only unless --file is supplied. Run corpus work serially.
set -euo pipefail
binary="${BSCORE:-}"
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export BLOOD_THREADS=1 BLOOD_JOBS=1 JOBS=1 REFERENCE
mkdir -p "$ROOT/out/edittest"
export MSCORE BSCORE
export EDITTEST_ISSUE="${EDITTEST_ISSUE:-${OPS:-$MAIN-ops}/tools/issue.sh}"
case "${1:-}" in
  --plain|--nightly|--mix|--manual-beams|--brass|--bagpipes|--print-checks)
    if [ -z "$binary" ] || [ ! -x "$BSCORE" ]; then (cd "$ROOT" && blood build --frozen bscore.main -o "$BSCORE"); fi
    if [ "$1" = --bagpipes ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/bagpipes.py"; fi
    if [ "$1" = --print-checks ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/print_checks.py"; fi
    if [ "$1" = --brass ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/brass.py"; fi
    if [ "$1" = --manual-beams ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/manual_beams.py" "${@:2}"; fi
    if [ "$1" = --mix ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/mix.py"; fi
    exec "$PYTHON" -IB "$ROOT/tools/edittest/nightly.py" "$@"
    ;;
esac
case " $* " in
  *" --layout "*|*" --layout-replay "*)
    if [ ! -x "$BSCORE" ]; then (cd "$ROOT" && blood build --frozen bscore.main -o "$BSCORE"); fi
    ;;
  *)
    if [ -z "${EDITTEST_DRIVER:-}" ]; then
        export EDITTEST_DRIVER="$ROOT/out/edittest-driver"
        (cd "$ROOT" && blood build --frozen edittest.main --dev -o "$EDITTEST_DRIVER")
    fi
    ;;
esac
if [ "${1:-}" = --check-hymns ]; then exec "$EDITTEST_DRIVER" "$@"; fi
if [ "${1:-}" = --imports ] || [ "${1:-}" = --properties ]; then exec "$PYTHON" -IB "$ROOT/tools/edittest/nightly.py" "$@"; fi
if [ "${1:-}" = --marks ]; then
    if [ -z "$binary" ] || [ ! -x "$BSCORE" ]; then (cd "$ROOT" && blood build --frozen bscore.main -o "$BSCORE"); fi
    exec "$PYTHON" -B "$ROOT/tools/edittest/marks.py" "${@:2}"
fi
exec "$PYTHON" -IB "$ROOT/tools/edittest/batch.py" "$@"
