#!/usr/bin/env bash
# tools/licenses.sh [PATH...]: every source file we wrote says its licence in its first five lines:
#   SPDX-License-Identifier: MIT            written by us from public specs or from scratch
#   SPDX-License-Identifier: GPL-3.0-only   translated from MuseScore Studio (its code, tests or data files), like MuseScore itself
#   SPDX-License-Identifier: OFL-1.1        the BloodScore Display typeface sources, design/font/ only
# Prints the count per licence and every file without one; exit 1 if any is missing or unknown. Fonts, scores and
# other data keep their own licences (NOTICE, pkg/draw/fonts/licenses) and are not checked.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
src='\.(blood|py|sh|m|h|c|js|mjs|inc|html|css)$'
missing=0; mit=0; gpl=0; ofl=0
while IFS= read -r f; do
  l="$(head -5 "$f" | grep -oE 'SPDX-License-Identifier: [A-Za-z0-9.+-]+' | head -1 | sed 's/.*: //')"
  case "$l" in
    MIT) mit=$((mit+1)) ;;
    GPL-3.0-only) gpl=$((gpl+1)) ;;
    OFL-1.1) case "$f" in design/font/*) ofl=$((ofl+1)) ;; *) echo "OFL-1.1 outside design/font: $f"; missing=$((missing+1)) ;; esac ;;
    '') echo "no licence: $f"; missing=$((missing+1)) ;;
    *) echo "unknown licence $l: $f"; missing=$((missing+1)) ;;
  esac
done < <(git ls-files -- "${@:-.}" | grep -E "$src")
echo "MIT $mit, GPL-3.0-only $gpl, OFL-1.1 (font) $ofl, missing or unknown $missing"
[ "$missing" = 0 ]
