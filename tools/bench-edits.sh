#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Edit benchmark: apply an edit spec to each score with MuseScore and with bscore, compare per-command time,
# whole-run time and peak RSS, and whether the edited scores match.
#
#   tools/bench-edits.sh [-s SPEC] SCORE...     (default spec: tools/edits/standard.edit)
#   e.g. tools/bench-edits.sh reference/big/Beethoven_Op.125_4.mscz reference/src/demos/goldberg.mscz
#
# MuseScore runs the spec through tools/edits/runner.js as a macros extension (copied, not linked: MuseScore
# skips symlinked extensions) in its profile's extensions/musebench. bscore runs `--edit-script SPEC`.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
SPEC="$ROOT/tools/edits/standard.edit"; [ "${1:-}" = "-s" ] && { SPEC=$2; shift 2; }
[ $# -gt 0 ] || { echo "usage: bench-edits.sh [-s SPEC] SCORE..." >&2; exit 2; }
PROFILE="$HOME/Library/Application Support/MuseScore/MuseScore4"
EXT="$PROFILE/extensions/musebench"; OUT="$ROOT/out/edits"
# Apart, as MuseScore writes an .mscx with the rest of its project around it, and bscore won't add a score to that.
mkdir -p "$EXT" "$OUT/ref" "$OUT/cur"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

cat > "$EXT/manifest.json" <<'EOF'
{ "uri": "musescore://extensions/musebench", "type": "macros", "title": "muse bench edits", "version": "1",
  "apiversion": 1, "actions": [ { "code": "run", "path": "main.js" } ] }
EOF
js() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }
{ printf 'var SPEC = %s;\n' "$(js "$(cat "$SPEC")")"; cat "$ROOT/tools/edits/runner.js"; } > "$EXT/main.js"

# timed TOOL OUT ARGS... -> prints "seconds peak_mb" for one run, or "FAILED <exit>"; OUT is removed first, so a
# failed run can never leave an earlier run's file behind to be compared
timed() {
  local tool="$1" out="$2" rc; shift 2
  rm -f "$out"
  /usr/bin/time -l "$tool" -F -t "$@" -o "$out" > "$TMP/stdout" 2> "$TMP/time"; rc=$?
  [ $rc = 0 ] && [ -s "$out" ] || { echo "FAILED $rc"; return; }
  awk '/ real /{t=$1} /maximum resident set size/{r=$1} END{printf "%.3f %.1f\n", t, r/1048576}' "$TMP/time"
}

for s in "$@"; do
  name="$(basename "${s%.*}")"
  touch "$TMP/start"
  read -r mt mr <<<"$(timed "$MSCORE" "$OUT/ref/$name.mscx" --extension "musescore://extensions/musebench?action=run" "$s")"
  # this run's log: the newest one written since the start that holds BENCH lines (other tools write logs too)
  log="$(find "$PROFILE/logs" -newer "$TMP/start" -name '*.log' -exec grep -l 'BENCH ' {} + 2>/dev/null | sort | tail -1)"
  grep -ah 'BENCH ' "$log" 2>/dev/null | sed -E 's/.*"BENCH ([^ ]+) ([0-9]+|n\/a).*/\1 \2/' > "$TMP/ref"
  read -r bt br <<<"$(timed "$BSCORE" "$OUT/cur/$name.mscx" --edit-script "$SPEC" "$s")"
  grep -ah '^BENCH ' "$TMP/time" "$TMP/stdout" | awk '{print $2, $3}' > "$TMP/cur"
  if [ "$mt" = FAILED ] || [ "$bt" = FAILED ]; then same="not compared (a run failed)"
  elif cmp -s "$OUT/ref/$name.mscx" "$OUT/cur/$name.mscx"; then same=identical; else same=DIFFERENT; fi
  echo "== $name  mscore ${mt}s ${mr}MB | bscore ${bt}s ${br}MB | edited score: $same"
  awk 'FILENAME==ARGV[1]{c[$1]=$2; next} {printf "  %-18s %8s ms %8s ms %8s\n", $1, $2, (($1 in c)?c[$1]:"-"), (($1 in c) && c[$1]>0 ? sprintf("%.0fx", $2/c[$1]) : "")}' \
    "$TMP/cur" "$TMP/ref" | sed '1i\
  command               mscore     bscore   speedup'
done
