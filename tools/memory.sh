#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# What a program's memory goes to over time, for any build: footprint and resident MB, MB of blocks in use, and of those of
# 32 KB and more; then blocks by size, in use at the peak and ever allocated. What is resident but not in use, macOS keeps:
# freed blocks of 2 MB or so and more aren't used again for smaller ones.
#
#   tools/memory.sh app/bscore/bscore -F -t --score-meta SCORE
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
clang -O2 -dynamiclib "$ROOT/tools/memory.c" -o "$TMP/memory.dylib"
MEM_OUT="$TMP/out" DYLD_INSERT_LIBRARIES="$TMP/memory.dylib" "$@" >/dev/null || echo "exit status $?" >&2
cat "$TMP/out"
