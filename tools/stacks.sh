#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Where a program spends its CPU time, without a debugger: macOS's `sample`, lldb and `blood profile --lines` wait for an
# administrator while developer mode is off.
#
#   blood build --symbols stages.main -o out/stages
#   tools/stacks.sh out/stages 40l SCORE        self and inclusive time by function, self time by line
#   UNDER=App.step tools/stacks.sh ...          the same of what one function does
#   UNDER=lay_out_wide WITHOUT=par_ tools/stacks.sh ...   but not what another does: here, what runs on one thread only
#   CALLERS=Score.get tools/stacks.sh ...    who calls one function
#   KEEP=FILE tools/stacks.sh ...               keeps the samples, for `python3 -I tools/stacks.py PROGRAM FILE`
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
clang -O2 -fno-omit-frame-pointer -dynamiclib "$ROOT/tools/stacks.c" -o "$TMP/stacks.dylib"
STACKS_OUT="$TMP/stacks" DYLD_INSERT_LIBRARIES="$TMP/stacks.dylib" "$@" >/dev/null || echo "exit status $?" >&2
python3 -I "$ROOT/tools/stacks.py" "$1" "$TMP/stacks"
[ -z "${KEEP:-}" ] || cp "$TMP/stacks" "$KEEP"
