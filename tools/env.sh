# SPDX-License-Identifier: MIT
# Shared settings for tools/*.sh: `. "$(dirname "${BASH_SOURCE[0]}")/env.sh"`
ROOT="$(cd "$(dirname "${BASH_SOURCE[1]}")/.." && pwd)"                       # this checkout (main or a worktree)
MAIN="$(cd "$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"   # the main checkout
REFERENCE="${REFERENCE:-$MAIN/reference}"   # MuseScore app, source, corpora, cached reference outputs (main only)
MSCORE="${MSCORE:-$REFERENCE/MuseScore 4.app/Contents/MacOS/mscore}"
BSCORE="${BSCORE:-$ROOT/app/bscore/bscore}"
WT_ROOT="$(dirname "$MAIN")/muse-wt"         # worker worktrees and logs
export PATH="$HOME/.blood/bin:$PATH"
export QT_HASH_SEED=0                        # MuseScore (Qt) is otherwise nondeterministic, e.g. font order in PDFs
