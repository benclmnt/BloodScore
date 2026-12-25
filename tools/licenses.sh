#!/usr/bin/env bash
# tools/licenses.sh [PATH...]: every source file we wrote says its licence in its first five lines:
#   SPDX-License-Identifier: MIT            written by us from public specs or from scratch
#   SPDX-License-Identifier: GPL-3.0-only   translated from MuseScore Studio (its code, tests or data files), like MuseScore itself
# Prints the count per licence and every file without one; exit 1 if any is missing or unknown. Fonts, scores and
# other data keep their own licences (NOTICE, pkg/draw/fonts/licenses) and are not checked.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
src='\.(blood|py|sh|m|h|c|js|mjs|inc|html|css)$'
missing=0; mit=0; gpl=0
while IFS= read -r f; do
  l="$(head -5 "$f" | grep -oE 'SPDX-License-Identifier: [A-Za-z0-9.+-]+' | head -1 | sed 's/.*: //')"
  case "$l" in
    MIT) mit=$((mit+1)) ;;
    GPL-3.0-only) gpl=$((gpl+1)) ;;
    '') echo "no licence: $f"; missing=$((missing+1)) ;;
    *) echo "unknown licence $l: $f"; missing=$((missing+1)) ;;
  esac
done < <(git ls-files -- "${@:-.}" | grep -E "$src")
echo "MIT $mit, GPL-3.0-only $gpl, missing or unknown $missing"
[ "$missing" = 0 ]
