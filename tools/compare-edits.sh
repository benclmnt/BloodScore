#!/usr/bin/env bash
# Check edits against MuseScore: runs each case of a spec alone on each score, with MuseScore and with bscore, and
# compares the edited scores as saved (.mscx, byte for byte).
#
#   tools/compare-edits.sh [-s SPEC] [-c CASE] [SCORE|DIR ...]
#   (default spec: tools/edits/cases.edit; default scores: every 8th of reference/src/vtest/scores, EVERY=1 for all)
#
# A case is all lines of the spec with the same NAME. Scores whose *unedited* save already differs are skipped: that
# is for `compare.sh mscx`. References are cached in reference/cache/edits by what the case does and by runner.js.
# Exit 0 only if every pair matches. Report: out/report-edits.txt; diffs: out/diff/edits/CASE/NAME.diff
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
CACHE="$REFERENCE/cache/edits"; CUR="$ROOT/out/cur/edits"; DIFF="$ROOT/out/diff/edits"; RUNNER="$ROOT/tools/edits/runner.js"

key() { local b; b="$(basename "$1")"; echo "${b%.*}_${b##*.}_$(shasum "$1" | cut -c1-10)"; }   # as in compare.sh

# save TOOL OUT ARGS...: write OUT only if TOOL succeeds, from a folder of its own (exports write files next to theirs)
save() {
  local tool="$1" out="$2" tmp rc; shift 2; tmp="$(mktemp -d "$(dirname "$out")/.run.XXXXXX")"
  timeout 120 "$tool" -F -t "$@" -o "$tmp/x.mscx" >/dev/null 2>"$tmp/err"; rc=$?
  [ $rc = 0 ] && [ -s "$tmp/x.mscx" ] && mv -f "$tmp/x.mscx" "$out" || { [ $rc != 0 ] || rc=1; }
  rm -rf "$tmp"; return $rc
}

# plain SCORE: whether bscore saves it as MuseScore does, unedited
plain() {
  local n; n="$(key "$1")"
  [ -s "$REFERENCE/cache/mscx/$n.mscx" ] || save "$MSCORE" "$REFERENCE/cache/mscx/$n.mscx" "$1" || return 1
  save "$BSCORE" "$CUR/plain/$n.mscx" "$1" && cmp -s "$REFERENCE/cache/mscx/$n.mscx" "$CUR/plain/$n.mscx"
}

one() {
  local case="$1" s="$2" n rc; n="$(key "$s")"
  local ref="$CACHE/$(cat "$SPECS/$case.id")/$n.mscx" cur="$CUR/$case/$n.mscx"
  [ -s "$ref" ] || save "$MSCORE" "$ref" --extension "musescore://extensions/$EXT?action=$case" "$s" ||
    { echo "FAIL $case $n (the reference failed)"; return; }
  if grep -q 'BENCH_ERROR' "$ref"; then echo "FAIL $case $n (error in runner.js: $(grep -o 'BENCH_ERROR[^<]*' "$ref" | head -1))"; return; fi
  save "$BSCORE" "$cur" --edit-script "$SPECS/$case.edit" "$s"; rc=$?
  [ $rc = 0 ] || { echo "FAIL $case $n (bscore exit $rc)"; return; }
  cmp -s "$ref" "$cur" && { echo "PASS $case $n"; return; }
  diff "$ref" "$cur" > "$DIFF/$case/$n.diff"; echo "FAIL $case $n ($(grep -c '^[<>]' "$DIFF/$case/$n.diff") lines)"
}

main() {
  if [ "${1:-}" = --plain ]; then plain "$2" && echo "$2"; return 0; fi
  if [ "${1:-}" = --one ]; then one "$2" "$3"; return; fi
  local spec="$ROOT/tools/edits/cases.edit" only="" c a
  while getopts s:c: a; do case $a in s) spec="$OPTARG" ;; c) only="$OPTARG" ;; *) exit 2 ;; esac; done; shift $((OPTIND - 1))
  SPECS="$(mktemp -d)"; EXT="musecases$$"; export SPECS EXT
  PROFILE="$HOME/Library/Application Support/MuseScore/MuseScore4/extensions/$EXT"
  trap 'rm -rf "$SPECS" "$PROFILE"' EXIT
  # A build during the run changes nothing.
  cp "$BSCORE" "$SPECS/bscore"; export BSCORE="$SPECS/bscore"
  mkdir -p "$PROFILE" "$CUR/plain" "$DIFF" "$REFERENCE/cache/mscx"; rm -rf "${CUR:?}"/* "${DIFF:?}"/*; mkdir -p "$CUR/plain"
  grep -vE '^[[:space:]]*(#|$)' "$spec" | awk -v d="$SPECS" -v only="$only" 'only == "" || $1 == only {print > (d "/" $1 ".edit")}'
  local actions=""
  for a in "$SPECS"/*.edit; do
    c="$(basename "$a" .edit)"
    # The name of a case doesn't change what it does.
    { sed -E 's/^[^[:space:]]+[[:space:]]+//' "$a"; cat "$RUNNER"; } | shasum | cut -c1-16 > "$SPECS/$c.id"
    mkdir -p "$CACHE/$(cat "$SPECS/$c.id")" "$CUR/$c" "$DIFF/$c"
    { printf 'var SPEC = %s;\n' "$(python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))' < "$a")"; cat "$RUNNER"; } > "$PROFILE/$c.js"
    actions="$actions${actions:+, }{ \"code\": \"$c\", \"path\": \"$c.js\" }"
  done
  printf '{ "uri": "musescore://extensions/%s", "type": "macros", "title": "muse edit cases", "version": "1", "apiversion": 1, "actions": [ %s ] }\n' \
    "$EXT" "$actions" > "$PROFILE/manifest.json"
  local jobs="${JOBS:-$(sysctl -n hw.ncpu)}" report="$ROOT/out/report-edits.txt" every=1
  [ $# -gt 0 ] || { set -- "$REFERENCE/src/vtest/scores"; every="${EVERY:-8}"; }
  for a in "$@"; do
    if [ -d "$a" ]; then find "$a" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \); else echo "$a"; fi
  done | sort | awk -v n="$every" 'NR % n == 0' > "$SPECS/asked"
  tr '\n' '\0' < "$SPECS/asked" | xargs -0 -n 1 -P "$jobs" "$0" --plain | sort > "$SPECS/scores"
  for a in "$SPECS"/*.edit; do while IFS= read -r c; do printf '%s\0%s\0' "$(basename "$a" .edit)" "$c"; done < "$SPECS/scores"; done |
    xargs -0 -n 2 -P "$jobs" "$0" --one | sort -k2,3 > "$report"
  awk '{t[$2]++; if ($1 == "PASS") p[$2]++} END {for (c in t) printf "%-22s %4d of %4d\n", c, p[c], t[c]}' "$report" | sort
  local fail; fail="$(grep -c ^FAIL "$report")"
  echo "edits: $(grep -c ^PASS "$report") passed, $fail failed; $(($(wc -l < "$SPECS/asked") - $(wc -l < "$SPECS/scores"))) scores skipped, as their unedited save differs (report: ${report#"$ROOT/"})"
  [ -s "$report" ] && [ "$fail" = 0 ]
}
main "$@"
