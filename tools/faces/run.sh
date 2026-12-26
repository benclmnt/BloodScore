#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# tools/faces/run.sh: whether the studio draws every sign of its fonts also where macOS doesn't take them, as while nobody is logged in.
# Seconds; needs neither a window nor a GPU.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d "${TMPDIR:-/tmp}/faces.XXXXXX")"; trap 'rm -rf "$work"' EXIT
for how in "" -DBROKEN=1 -DBROKEN=2; do
  clang -fobjc-arc -O1 $how -I "$ROOT/app/studio/mac" -framework AppKit -framework CoreText -framework Metal "$ROOT/tools/faces/faces_test.m" -o "$work/t"
  "$work/t" "$ROOT/pkg/draw/fonts" "$ROOT/app/studio/assets" > "$work/out$how"
done
grep -q '^boxes: 0$' "$work/out" && [ "$(grep -c 'tf: 1$' "$work/out")" = 5 ] || { echo "FAILED: a font is missing" >&2; tail -6 "$work/out" >&2; exit 1; }
for how in -DBROKEN=1 -DBROKEN=2; do diff "$work/out" "$work/out$how" >&2 || { echo "FAILED: $how draws something else" >&2; exit 1; }; done
echo "ok: $(wc -l < "$work/out" | tr -d ' ') lines, the same three ways"
