#!/usr/bin/env bash
# Compare bscore (ours) against the MuseScore 4.7.8 reference, with identical CLI args.
#
#   tools/compare.sh FORMAT [SCORE|DIR ...]
#
# FORMAT: drawdata | mscx | musicxml | mid | svg | png | pdf | meta
# Default corpus: reference/src/vtest/scores. Reference outputs are cached in reference/cache/ (shared by all worktrees).
# Exit 0 only if every score matches. Report: out/report-FORMAT.txt
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
FMT="${1:?usage: compare.sh FORMAT [SCORE|DIR ...]}"; shift
[ $# -gt 0 ] || set -- "$REFERENCE/src/vtest/scores"

scores=()
for a in "$@"; do
  if [ -d "$a" ]; then while IFS= read -r f; do scores+=("$f"); done < <(find "$a" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \) | sort)
  else scores+=("$a"); fi
done

REF="$REFERENCE/cache/$FMT"; CUR="$ROOT/out/cur/$FMT"; DIFF="$ROOT/out/diff/$FMT"
mkdir -p "$REF" "$CUR" "$DIFF"; rm -f "$CUR"/* "$DIFF"/*
REPORT="$ROOT/out/report-$FMT.txt"; : > "$REPORT"

# run TOOL NAME OUTDIR SCORE: produce OUTDIR/NAME.<ext> for this format.
run() {
  local tool="$1" name="$2" dir="$3" score="$4"
  case "$FMT" in
    drawdata)
      local stage; stage="$(mktemp -d)"; ln -s "$score" "$stage/$(basename "$score")"
      "$tool" -F -t --diagnostic-gen-drawdata "$stage" --diagnostic-output "$dir" >/dev/null 2>&1
      rm -rf "$stage" ;;
    meta) "$tool" -F -t --score-meta "$score" > "$dir/$name.json" 2>/dev/null ;;
    svg|png) "$tool" -F -t -o "$dir/$name.$FMT" "$score" >/dev/null 2>&1 ;;   # writes NAME-<page>.FMT
    *) "$tool" -F -t -o "$dir/$name.$FMT" "$score" >/dev/null 2>&1 ;;
  esac
}

# PDFs carry dates, UUIDs and /ID: drop those before comparing.
norm() { case "$1" in *.pdf) LC_ALL=C sed -E '/CreationDate|ModDate|CreateDate|DocumentID|InstanceID|^\/ID /d' "$1" ;; *) cat "$1" ;; esac; }
same() { cmp -s <(norm "$1") <(norm "$2"); }

# outputs DIR NAME: the files a score produced, and no other's ("beam-1.svg" is page 1 of "beam"; "beam-1-1.svg" is not).
outputs() {
  local f rest
  for f in "$1/$2".* "$1/$2"-*; do
    rest="${f#"$1/$2"}"
    case "$FMT" in
      svg|png) [[ "$rest" =~ ^-[0-9]+\.$FMT$ ]] || continue ;;
      *) [[ "$rest" =~ ^\.[a-z]+$ ]] || continue ;;
    esac
    [ -e "$f" ] && echo "$f"
  done
}

pass=0; fail=0
for s in "${scores[@]}"; do
  name="$(basename "${s%.*}")"
  if [ -z "$(outputs "$REF" "$name")" ]; then run "$MSCORE" "$name" "$REF" "$s"; fi
  timeout 120 bash -c "$(declare -f run); FMT=$FMT; run '$BSCORE' '$name' '$CUR' '$s'" || true
  ok=1
  case "$FMT" in
    drawdata)
      if [ -f "$CUR/$name.json" ]; then
        "$MSCORE" -F --diagnostic-com-drawdata "$REF/$name.json" "$CUR/$name.json" \
          --diagnostic-output "$DIFF/$name.json" >/dev/null 2>&1 || ok=0
      else ok=0; fi ;;
    *)
      while IFS= read -r r; do
        c="$CUR/$(basename "$r")"
        [ -f "$c" ] && same "$r" "$c" || { ok=0; [ -f "$c" ] && diff "$r" "$c" > "$DIFF/$(basename "$r").diff" 2>/dev/null; }
      done < <(outputs "$REF" "$name") ;;
  esac
  if [ $ok = 1 ]; then pass=$((pass+1)); echo "PASS $name" >> "$REPORT"; else fail=$((fail+1)); echo "FAIL $name" >> "$REPORT"; fi
done
echo "$FMT: $pass passed, $fail failed of ${#scores[@]} (report: ${REPORT#$ROOT/})"
[ $fail = 0 ]
