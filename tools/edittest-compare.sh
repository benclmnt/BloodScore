#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare one replayable sequence on a batch. Only use scores whose
# unedited MuseScore save is already cached by compare.sh.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
if [ "$#" -lt 2 ]; then echo "usage: $0 SCRIPT SCORE..." >&2; exit 2; fi
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
spec="$tmp/edittest.edit"
awk '
    /^ *#/ || NF == 0 {next}
    $2 ~ /^(undo|redo|copy-paste|slurs|add-excerpt|selection-save|hide-voice|proof-lyrics|proof-dynamics|proof-fermata|part-staccato|delete-cue|mmrest-text|realtime)$/ || $NF ~ /^(add-slur|action:\/\/notation\/(undo|redo))$/ {exit 2}
    {$1="sequence"; print}
' "$1" > "$spec" || { echo "unsupported headless operation" >&2; exit 2; }
shift
scores=()
for s in "$@"; do
    b="$(basename "$s")"
    key="${b%.*}_${b##*.}_$(shasum "$s" | cut -c1-10)"
    if [ -s "$REFERENCE/cache/mscx/$key.mscx" ]; then
        scores+=("$(cd "$(dirname "$s")" && pwd)/$b")
    else
        echo "SKIP no cached baseline for $s" >&2
    fi
done
[ "${#scores[@]}" -gt 0 ] || exit 2
# compare-edits can retry on a crash. Permit exactly one -j invocation,
# no individual launches, even during its recovery checks.
export EDITTEST_ORACLE="$MSCORE" EDITTEST_ONCE="$tmp/once"
cat > "$tmp/oracle" <<'SH'
#!/usr/bin/env bash
case " $* " in *" -j "*) ;; *) exit 2 ;; esac
mkdir "$EDITTEST_ONCE" || exit 2
exec "$EDITTEST_ORACLE" "$@"
SH
chmod +x "$tmp/oracle"
if [ ! -x "$BSCORE" ]; then (cd "$ROOT" && blood build --frozen bscore.main -o "$BSCORE"); fi
JOBS=1 MSCORE="$tmp/oracle" "$ROOT/tools/compare-edits.sh" -s "$spec" -c sequence "${scores[@]}"
