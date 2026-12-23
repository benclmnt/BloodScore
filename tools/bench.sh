#!/usr/bin/env bash
# Wall time and peak RSS of bscore vs MuseScore for the same job.
#
#   tools/bench.sh [-n RUNS] EXT SCORE...    e.g. tools/bench.sh pdf reference/src/demos/*.mscx
#   EXT: any `-o` extension (pdf svg png mid musicxml mscx), or `load` (open + layout, no export: --score-meta)
#
# Targets: bscore loads a score in < 0.5 s and is >= 100x faster than MuseScore, with far less memory.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# reference/ (MuseScore app, source, cached reference outputs) lives only in the main checkout.
REFERENCE="${REFERENCE:-$(cd "$(git -C "$ROOT" rev-parse --git-common-dir)/.." && pwd)/reference}"
MSCORE="${MSCORE:-$REFERENCE/MuseScore 4.app/Contents/MacOS/mscore}"
BSCORE="${BSCORE:-$ROOT/app/bscore/bscore}"
RUNS=3; [ "${1:-}" = "-n" ] && { RUNS=$2; shift 2; }
EXT="${1:?usage: bench.sh [-n RUNS] EXT SCORE...}"; shift
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

# measure TOOL SCORE -> "best_seconds peak_rss_mb" over RUNS runs
measure() {
  local best=999999 rss=0 t r
  for _ in $(seq "$RUNS"); do
    if [ "$EXT" = load ]; then
      /usr/bin/time -l "$1" -F -t --score-meta "$2" >/dev/null 2>"$TMP/t" || true
    else
      /usr/bin/time -l "$1" -F -t -o "$TMP/o.$EXT" "$2" >/dev/null 2>"$TMP/t" || true
    fi
    t=$(awk '/ real /{print $1}' "$TMP/t"); r=$(awk '/maximum resident set size/{print $1}' "$TMP/t")
    best=$(awk -v a="$best" -v b="$t" 'BEGIN{print (b<a)?b:a}'); [ "${r:-0}" -gt "$rss" ] && rss=$r
  done
  awk -v t="$best" -v r="$rss" 'BEGIN{printf "%.3f %.1f\n", t, r/1048576}'
}

printf '%-28s %10s %10s %10s %10s %8s %8s\n' score ms_s ms_MB ours_s ours_MB speedup memx
for s in "$@"; do
  read -r mt mr <<<"$(measure "$MSCORE" "$s")"
  read -r bt br <<<"$(measure "$BSCORE" "$s")"
  awk -v n="$(basename "$s")" -v mt="$mt" -v mr="$mr" -v bt="$bt" -v br="$br" 'BEGIN{
    printf "%-28s %10.3f %10.1f %10.3f %10.1f %7.0fx %7.0fx\n", n, mt, mr, bt, br, (bt>0?mt/bt:0), (br>0?mr/br:0) }'
done
