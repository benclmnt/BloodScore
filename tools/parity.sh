#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# tools/parity.sh [CORPUS]: the parity scoreboard. Builds bscore from this checkout (a failed build stops it: never
# measure a stale binary), runs tools/compare.sh for every format over CORPUS (default: the vtest scores) and writes
# $REPORTS/parity-LABEL-YYYYMMDD-HHMM.md (default reports/) (LABEL: vtest, or the corpus folder's name): passes per format, the change
# since that corpus's last report, and every failing score. Corpora: reference/corpus/fixtures (MuseScore's unit-test
# scores) and reference/corpus/big (large and demo scores).
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"

# Drawdata verdicts come from app/ddcomp (MuseScore's comparator, ported); COMPARATOR=mscore tools/parity.sh
# re-checks with MuseScore itself (slow on big scores), e.g. before calling a corpus done.
# Runs beside ten workers: one score at a time (compare.sh's default), at the lowest priority.
main() {
  local corpus="${1:-$REFERENCE/src/vtest/scores}" stamp prev out f label
  label="$(basename "$corpus")"; [ "$corpus" = "$REFERENCE/src/vtest/scores" ] && label=vtest
  cd "$ROOT" || exit 1
  rm -f "$BSCORE"
  blood build bscore.main -o "$BSCORE" >/dev/null 2>&1 || { echo "build failed: no report" >&2; exit 1; }
  local n; n=$(find "$corpus" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \) | wc -l)
  stamp="$(date +%Y%m%d-%H%M)"; mkdir -p "$REPORTS"; out="$REPORTS/parity-$label-$stamp.md"
  prev="$(ls "$REPORTS"/parity-"$label"-*.md 2>/dev/null | grep -v "$out" | tail -1)"
  {
    echo "# Parity $stamp ($(git rev-parse --short HEAD), $(find "$corpus" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \) | wc -l | tr -d ' ') scores in ${corpus#$REFERENCE/})"
    echo
    echo "| format | owner | passed | of | change |"
    echo "|---|---|---|---|---|"
  } > "$out"
  for f in meta mscx musicxml mid drawdata svg pdf png; do
    rm -f "out/report-$f.txt"
    FLAGS= nice -n 19 "$ROOT/tools/compare.sh" "$f" "$corpus" >/dev/null 2>&1   # the standard scoreboard: no extra flags
    [ -s "out/report-$f.txt" ] || { echo "compare.sh $f wrote no report: no scoreboard" >&2; exit 1; }
    [ "$(wc -l < "out/report-$f.txt")" -eq "$n" ] || { echo "compare.sh $f: not one result per score" >&2; exit 1; }
    cp "out/report-$f.txt" "out/parity-$label-$f.txt"
    local pass total was
    pass=$(grep -c '^PASS' "out/parity-$label-$f.txt"); total=$(grep -c '^PASS\|^FAIL' "out/parity-$label-$f.txt")
    was=$( [ -n "$prev" ] && awk -F'|' -v f=" $f " '$2==f{gsub(/ /,"",$4); print $4}' "$prev")
    echo "| $f | $(owner $f) | $pass | $total | $( [ -n "$was" ] && printf '%+d' $((pass - was)) ) |" >> "$out"
  done
  local skipped; skipped="$(grep -h '^SKIP' out/parity-$label-*.txt | sort -u | sed 's/^SKIP /- /')"
  [ -z "$skipped" ] || printf '\nNot counted, MuseScore defects where the user approved our difference (tools/known-defects.txt; the pending ones count as failures):\n\n%s\n' "$skipped" >> "$out"
  for f in meta mscx musicxml mid drawdata svg pdf png; do
    grep -q '^FAIL' "out/parity-$label-$f.txt" || continue
    printf '\n## %s failures (%s; diffs in out/diff/%s)\n\n' "$f" "$(owner $f)" "$f" >> "$out"
    grep '^FAIL' "out/parity-$label-$f.txt" | sed 's/^FAIL /- /' >> "$out"
  done
  echo "$out"
}

# Who owns a format's failures. Engraving (drawdata) is layout's: W4 for spacing, systems and pages, W5 for elements.
# svg/pdf/png failing where drawdata passes are W3's.
owner() {
  case "$1" in meta) echo W8 ;; mscx) echo W2 ;; musicxml) echo W6 ;; mid) echo W7 ;; drawdata) echo "W4/W5" ;; *) echo W3 ;; esac
}
main "$@"; exit
