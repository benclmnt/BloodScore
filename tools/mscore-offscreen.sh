#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The reference MuseScore without a window server: Qt's "offscreen" platform instead of "cocoa". It works while no one is logged in
# (where MuseScore otherwise aborts at its start) and can't disturb the user's session. Everything else is the same program.
#
#   MSCORE=tools/mscore-offscreen.sh tools/compare.sh drawdata SCORE...      or tools/imports.py, saves.py, ...
#
# Its draw data of the 838 vtest scores has the same primitives as that made with "cocoa" (834 the same bytes, 4 in another order).
# The plugin isn't part of MuseScore: PySide6 of the same Qt (6.10.2) has it. It is kept in reference/offscreen/platforms.
# Of 2094 other test files, 2092 have the same draw data. Chinese text comes in another font (Dawn.mscx, cond-*.ove), so don't keep such SVG,
# PDF or PNG files; Japanese and the fonts Finale and Sibelius files name are the same. Don't take timings with it.
set -euo pipefail
unset MSCORE   # env.sh sets it to the program itself
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
PLUGINS="$REFERENCE/offscreen/platforms"
[ -f "$PLUGINS/libqoffscreen.dylib" ] || { echo "no $PLUGINS/libqoffscreen.dylib: copy it from PySide6 6.10.2 (Qt/plugins/platforms)" >&2; exit 2; }
export QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORM_PLUGIN_PATH="$PLUGINS" DYLD_FRAMEWORK_PATH="$(dirname "$(dirname "$MSCORE")")/Frameworks"
exec "$MSCORE" "$@"
