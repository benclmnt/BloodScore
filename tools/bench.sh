#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Wall time and peak RSS of bscore vs MuseScore for the same job.
#
#   tools/bench.sh [-n RUNS] EXT SCORE...    e.g. tools/bench.sh pdf reference/src/demos/*.mscx
#   EXT: any `-o` extension (pdf svg png mid musicxml mxl mscx), or `load` (open + layout, no export: --score-meta)
#   MusicXML: bench.sh musicxml SCORE.mscz, bench.sh mxl SCORE.mscz (checks both members),
#             bench.sh mscx SCORE.musicxml (import).
#
# Targets: bscore loads a score in < 0.5 s and is >= 100x faster than MuseScore, with far less memory.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/compare.sh"  # same: format-specific comparison, without running either program
runs=3; [ "${1:-}" = "-n" ] && { runs=${2:-}; shift 2; }
[[ "$runs" =~ ^[1-9][0-9]*$ ]] || { echo 'bench.sh: expected a positive run count' >&2; exit 2; }
EXT="${1:?usage: bench.sh [-n RUNS] EXT SCORE...}"; shift
[ $# -gt 0 ] || { echo 'bench.sh: expected a score' >&2; exit 2; }
TMP="$(mktemp -d)" || exit 1
trap 'rm -rf "$TMP"' EXIT
REF="$TMP/ref"  # also holds pdf_same's private raster cache

# Save the first timed MuseScore result. Every later run, including MuseScore's,
# must produce the same full set of nonempty pages or single output. A fresh
# directory prevents an earlier run's pages or sidecars from filling a gap.
verify() {
  local dir=$1 suffix=$EXT f name files expected
  [ "$EXT" = load ] && suffix=json
  files=("$dir"/o*."$suffix")
  for f in "${files[@]}"; do
    [ -f "$f" ] && [ -s "$f" ] || return 1
    name=${f##*/}
    case "$suffix" in
      svg|png) [[ "$name" =~ ^o-[0-9]+\.$suffix$ ]] || return 1 ;;
      *) [ "$name" = "o.$suffix" ] || return 1 ;;
    esac
  done
  if [ ! -d "$REF" ]; then mv "$dir" "$REF"; return; fi
  expected=("$REF"/o*."$suffix")
  [ "${#files[@]}" = "${#expected[@]}" ] || return 1
  for f in "${files[@]}"; do
    name=${f##*/}
    [ -s "$REF/$name" ] && same "$REF/$name" "$f" || return 1
  done
  rm -rf "$dir"
}

# measure TOOL SCORE -> "best_seconds peak_rss_mb" over verified runs only
measure() {
  local best=999999 rss=0 t r i dir="$TMP/run"
  for ((i=0; i<runs; i++)); do
    mkdir "$dir" || return 1
    if [ "$EXT" = load ]; then
      /usr/bin/time -l "$1" -F -t --score-meta "$2" >"$dir/o.json" 2>"$TMP/t" || return 1
    else
      /usr/bin/time -l "$1" -F -t -o "$dir/o.$EXT" "$2" >/dev/null 2>"$TMP/t" || return 1
    fi
    verify "$dir" || return 1
    t=$(awk '/ real /{print $1}' "$TMP/t"); r=$(awk '/maximum resident set size/{print $1}' "$TMP/t")
    [[ "$t" =~ ^[0-9]+([.][0-9]+)?$ && "$r" =~ ^[0-9]+$ ]] || return 1
    best=$(awk -v a="$best" -v b="$t" 'BEGIN{print (b<a)?b:a}'); [ "$r" -gt "$rss" ] && rss=$r
  done
  awk -v t="$best" -v r="$rss" 'BEGIN{printf "%.3f %.1f\n", t, r/1048576}'
}

status=0
printf '%-28s %10s %10s %10s %10s %8s %8s  %s\n' score ms_s ms_MB ours_s ours_MB speedup memx output
for s in "$@"; do
  rm -rf "$REF" "$TMP/run" || exit 1
  ref=$(measure "$MSCORE" "$s") && ours=$(measure "$BSCORE" "$s") || {
    echo "$s: WRONG (failed run, missing or different output); not timed" >&2
    status=1
    continue
  }
  read -r mt mr <<<"$ref"
  read -r bt br <<<"$ours"
  awk -v n="$(basename "$s")" -v mt="$mt" -v mr="$mr" -v bt="$bt" -v br="$br" 'BEGIN{
    printf "%-28s %10.3f %10.1f %10.3f %10.1f %8s %8s  matches\n", n, mt, mr, bt, br,
      (bt>0?sprintf("%.0fx",mt/bt):"-"), (br>0?sprintf("%.0fx",mr/br):"-") }'
done
exit "$status"
