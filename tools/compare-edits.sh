#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Check edits against MuseScore: runs each case of a spec alone on each score, with MuseScore and with bscore, and
# compares the edited scores as saved (.mscx, byte for byte).
#
#   tools/compare-edits.sh [-s SPEC] [-c CASE] [SCORE|DIR ...]
#   (default spec: tools/edits/cases.edit; default scores: every 8th of reference/src/vtest/scores, EVERY=1 for all)
#
# A case is all lines of the spec with the same NAME. Scores whose *unedited* save already differs are skipped: that
# is for `compare.sh mscx`. References are cached in reference/cache/edits by the case and the code of
# runner.js it runs.
# Edits MuseScore itself crashes on are skipped. Where an edit leaves MuseScore's score as it was, nobody says whether
# MuseScore refused it, did nothing or doesn't know it: if ours is unchanged too, or refused, the pair counts as NOOP
# and not as passed. Exit 0 only if there are passes, no failures and a verdict for every pair. Report: out/report-edits.txt (with -c, out/report-edits-CASE.txt; with another spec, its name comes first); diffs: out/diff/edits/CASE/NAME.diff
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

# refs CASE: make the references of a case that the cache doesn't have, all in one run of MuseScore. If it crashes, the
# first score without a result is the one to blame, and the next run goes on after it.
refs() {
  local case="$1" id tmp left s n rc; id="$(cat "$SPECS/$1.id")"; tmp="$(mktemp -d "$CACHE/$id/.run.XXXXXX")"
  while IFS=$'\t' read -r n s; do [ -s "$CACHE/$id/$n.mscx" ] || [ -e "$CACHE/$id/$n.fails" ] || printf '%s\t%s\n' "$n" "$s"; done < "$SPECS/scores" > "$tmp/todo"
  while [ -s "$tmp/todo" ]; do
    # An export writes files next to its own, so each has a folder.
    python3 -I - "$tmp" <<'PY'
import json, os, sys
tmp, jobs = sys.argv[1], []
for line in open(tmp + "/todo"):
    n, s = line.rstrip("\n").split("\t")
    os.makedirs(f"{tmp}/{n}", exist_ok=True)
    jobs.append({"in": s, "out": f"{tmp}/{n}/x.mscx"})
json.dump(jobs, open(tmp + "/jobs.json", "w"))
PY
    timeout 1800 "$MSCORE" -F -t --extension "musescore://extensions/$EXT?action=$case" -j "$tmp/jobs.json" >/dev/null 2>&1; rc=$?
    : > "$tmp/left"
    while IFS=$'\t' read -r n s; do
      # What was being written in a crash is not to be trusted, so only whole files count.
      if tail -c 20 "$tmp/$n/x.mscx" 2>/dev/null | grep -q '</museScore>'; then mv -f "$tmp/$n/x.mscx" "$CACHE/$id/$n.mscx"
      else printf '%s\t%s\n' "$n" "$s" >> "$tmp/left"; fi
    done < "$tmp/todo"
    left="$(($(wc -l < "$tmp/left")))"
    tail -n +2 "$tmp/left" > "$tmp/todo"
    [ "$left" -gt 0 ] || continue
    # Killed, the run took the cases with it, and MuseScore fails for want of them.
    [ -e "$SPECS/$case.id" ] || break
    # Only a score that MuseScore saves unedited, now, can be to blame: otherwise MuseScore doesn't run at all.
    IFS=$'\t' read -r n s < "$tmp/left"
    if [ $rc = 124 ] || ! save "$MSCORE" "$tmp/alive.mscx" "$s"; then
      echo "$case: MuseScore $([ $rc = 124 ] && echo "timed out" || echo "doesn't run (exit $rc)"), so $left references are missing" >&2; break
    fi
    : > "$CACHE/$id/$n.fails"
  done
  rm -rf "$tmp"
}

main() {
  if [ "${1:-}" = --plain ]; then plain "$2" && printf '%s\t%s\n' "$(key "$2")" "$2"; return 0; fi
  if [ "${1:-}" = --refs ]; then refs "$2"; return; fi
  local spec="$ROOT/tools/edits/cases.edit" only="" c a
  while getopts s:c: a; do case $a in s) spec="$OPTARG" ;; c) only="$OPTARG" ;; *) exit 2 ;; esac; done; shift $((OPTIND - 1))
  SPECS="$(mktemp -d)"; EXT="musecases$$"; export SPECS EXT
  PROFILE="$HOME/Library/Application Support/MuseScore/MuseScore4/extensions/$EXT"
  trap 'rm -rf "$SPECS" "$PROFILE"' EXIT
  # A build during the run changes nothing.
  cp "$BSCORE" "$SPECS/bscore"; export BSCORE="$SPECS/bscore"
  mkdir -p "$PROFILE" "$CUR/plain" "$DIFF" "$REFERENCE/cache/mscx"
  grep -vE '^[[:space:]]*(#|$)' "$spec" | awk -v d="$SPECS" -v only="$only" 'only == "" || $1 == only {print > (d "/" $1 ".edit")}'
  # Without this check, an unknown case would run MuseScore on each score for a case called "*".
  ls "$SPECS"/*.edit >/dev/null 2>&1 || { echo "compare-edits.sh: no case${only:+ $only} in $spec" >&2; exit 2; }
  local actions=""
  for a in "$SPECS"/*.edit; do
    c="$(basename "$a" .edit)"
    # Neither the name of a case, nor the ops that it doesn't use, nor the licence change what it does.
    { sed -E 's/^[^[:space:]]+[[:space:]]+//' "$a"
      awk 'FILENAME == ARGV[1] {used[$2] = 1; next}
        /SPDX-License-Identifier/ {next}
        /^var OPS/ {ops = 1} ops && /^}/ {ops = 0; skip = 0}
        ops && /^    "/ {split($0, q, "\""); skip = !(q[2] in used)} !skip' "$a" "$RUNNER"
    } | shasum | cut -c1-16 > "$SPECS/$c.id"
    # Only the cases of this run start afresh, so the diffs of the others stay.
    rm -rf "${CUR:?}/$c" "${DIFF:?}/$c"; mkdir -p "$CACHE/$(cat "$SPECS/$c.id")" "$CUR/$c" "$DIFF/$c"
    { printf 'var SPEC = %s;\n' "$(python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))' < "$a")"; cat "$RUNNER"; } > "$PROFILE/$c.js"
    actions="$actions${actions:+, }{ \"code\": \"$c\", \"path\": \"$c.js\" }"
  done
  printf '{ "uri": "musescore://extensions/%s", "type": "macros", "title": "muse edit cases", "version": "1", "apiversion": 1, "actions": [ %s ] }\n' \
    "$EXT" "$actions" > "$PROFILE/manifest.json"
  local jobs="${JOBS:-1}" part="$(basename "$spec" .edit)" report every=1
  # Specs with other cases can run side by side, as each has a report of its own.
  [ "$part" != cases ] || part=""; report="$ROOT/out/report-edits${part:+-$part}${only:+-$only}.txt"
  [ $# -gt 0 ] || { set -- "$REFERENCE/src/vtest/scores"; every="${EVERY:-8}"; }
  for a in "$@"; do
    if [ -d "$a" ]; then find "$a" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \); else echo "$a"; fi
  done | sort | awk -v n="$every" 'NR % n == 0' > "$SPECS/asked"
  tr '\n' '\0' < "$SPECS/asked" | xargs -0 -n 1 -P "$jobs" "$0" --plain | sort > "$SPECS/scores"
  for a in "$SPECS"/*.edit; do basename "$a" .edit; done | xargs -n 1 -P "$jobs" "$0" --refs
  # One verdict for each case and score, or the run says nothing.
  local judged=0 want got
  python3 -I "$ROOT/tools/edits/pairs.py" "$SPECS" "$CACHE" "$REFERENCE/cache/mscx" "$CUR" "$DIFF" "$jobs" > "$SPECS/verdicts" || judged=$?
  sort -k2,3 "$SPECS/verdicts" > "$report"
  want=$(($(ls "$SPECS"/*.edit | wc -l) * $(wc -l < "$SPECS/scores"))); got="$(($(grep -cE '^(PASS|FAIL|NOOP|SKIP) ' "$report")))"
  awk '{t[$2]++; if ($1 == "PASS") p[$2]++} END {for (c in t) printf "%-22s %4d of %4d\n", c, p[c], t[c]}' <(grep -vE '^(SKIP|NOOP)' "$report") | sort
  local fail pass; fail="$(grep -c ^FAIL "$report")"; pass="$(grep -c ^PASS "$report")"
  echo "edits: $pass passed, $fail failed, $(grep -c ^NOOP "$report") change nothing in either; $(($(wc -l < "$SPECS/asked") - $(wc -l < "$SPECS/scores"))) scores skipped, as their unedited save differs, and $(grep -c ^SKIP "$report") pairs MuseScore fails on (report: ${report#"$ROOT/"})"
  if [ "$judged" != 0 ] || [ "$got" != "$want" ]; then
    echo "compare-edits.sh: pairs.py ended with $judged after $got of $want pairs, so this is no result" >&2; return 1
  fi
  [ "$pass" -gt 0 ] && [ "$fail" = 0 ]
}
main "$@"
