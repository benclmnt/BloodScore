# SPDX-License-Identifier: MIT
# Shared settings for tools/*.sh: `. "$(dirname "${BASH_SOURCE[0]}")/env.sh"`
ROOT="$(cd "$(dirname "${BASH_SOURCE[1]}")/.." && pwd)"                       # this checkout (main or a worktree)
MAIN="$(cd "$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"   # the main checkout
REFERENCE="${REFERENCE:-$MAIN/reference}"   # MuseScore app, source, corpora, cached reference outputs (main only)
MSCORE="${MSCORE:-$REFERENCE/MuseScore 4.app/Contents/MacOS/mscore}"
BSCORE="${BSCORE:-$ROOT/app/bscore/bscore}"
REPORTS="${REPORTS:-$ROOT/reports}"         # where parity.sh and roundtrip.sh write their reports
export PATH="$HOME/.blood/bin:$PATH"
PYTHON="${PYTHON:-python3}"                # with numpy, for tools/pixdiff.py
# Fetched packages live apart from the default cache, which `blood cache prune` trims (it deleted them mid-build for everyone):
# prune only with this unset (`env -u BLOOD_PKG_CACHE blood cache prune`), so it never touches these.
export BLOOD_PKG_CACHE="${BLOOD_PKG_CACHE:-$HOME/.cache/bloodscore-pkgs}"
export QT_HASH_SEED=0                        # MuseScore (Qt) is otherwise nondeterministic, e.g. font order in PDFs
