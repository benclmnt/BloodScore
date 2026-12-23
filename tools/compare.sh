#!/usr/bin/env bash
# Compare bscore (ours) against the MuseScore 4.7.8 reference, with identical CLI args.
#
#   tools/compare.sh FORMAT [SCORE|DIR ...]
#
# FORMAT: drawdata | mscx | musicxml | mid | svg | png | pdf | meta
# Default corpus: reference/src/vtest/scores. Reference outputs are cached in reference/cache/ (shared by all worktrees).
# Exit 0 only if every score matches. Report: out/report-FORMAT.txt. Scores run in parallel (JOBS, default: all cores).
# Byte-identical outputs pass without launching MuseScore's comparator; any difference goes to the comparator
# (drawdata) or a diff (other formats), so the fast path never changes a verdict.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"

# run TOOL NAME OUTDIR SCORE: produce OUTDIR/NAME.<ext> for this format.
run() {
  local tool="$1" name="$2" dir="$3" score="$4"
  case "$FMT" in
    drawdata)
      local stage; stage="$(mktemp -d)"; ln -s "$score" "$stage/$(basename "$score")"
      "$tool" -F -t --diagnostic-gen-drawdata "$stage" --diagnostic-output "$dir" >/dev/null 2>&1
      rm -rf "$stage" ;;
    meta) "$tool" -F -t --score-meta "$score" > "$dir/$name.json" 2>/dev/null ;;
    *) "$tool" -F -t -o "$dir/$name.$FMT" "$score" >/dev/null 2>&1 ;;   # svg/png write NAME-<page>.FMT
  esac
}

# PDFs carry dates, UUIDs and /ID: drop those before comparing.
norm() { case "$1" in *.pdf) LC_ALL=C sed -E '/CreationDate|ModDate|CreateDate|DocumentID|InstanceID|^\/ID /d' "$1" ;; *) cat "$1" ;; esac; }
same() { cmp -s "$1" "$2" || cmp -s <(norm "$1") <(norm "$2"); }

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

# produce TOOL NAME DEST SCORE: run TOOL in a private dir (exports also write sidecar files such as audiosettings.json
# and META-INF/ next to the output, which parallel runs would clobber), then move only NAME's outputs into DEST.
produce() {
  local tmp f; tmp="$(mktemp -d "$3/.run.XXXXXX")"
  timeout 300 bash -c "$(declare -f run); FMT=$FMT; run '$1' '$2' '$tmp' '$4'"
  while IFS= read -r f; do mv -f "$f" "$3/"; done < <(outputs "$tmp" "$2")
  rm -rf "$tmp"
}

# one SCORE: print "PASS name", or "FAIL name (why)"
one() {
  local s="$1" name; name="$(basename "${s%.*}")"
  [ -n "$(outputs "$REF" "$name")" ] || produce "$MSCORE" "$name" "$REF" "$s"   # warm the shared cache
  [ -n "$(outputs "$REF" "$name")" ] || { echo "FAIL $name (no reference output)"; return; }
  produce "$BSCORE" "$name" "$CUR" "$s"
  [ -n "$(outputs "$CUR" "$name")" ] || { echo "FAIL $name (no output)"; return; }
  [ "$(outputs "$REF" "$name" | xargs -n1 basename)" = "$(outputs "$CUR" "$name" | xargs -n1 basename)" ] ||
    { echo "FAIL $name (different output files, e.g. page count)"; return; }
  local ok=1 r c
  case "$FMT" in
    drawdata)
      if ! cmp -s "$REF/$name.json" "$CUR/$name.json"; then
        "$MSCORE" -F --diagnostic-com-drawdata "$REF/$name.json" "$CUR/$name.json" \
          --diagnostic-output "$DIFF/$name.json" >/dev/null 2>&1 || ok=0
      fi ;;
    *)
      while IFS= read -r r; do
        c="$CUR/$(basename "$r")"
        [ -f "$c" ] && same "$r" "$c" || { ok=0; [ -f "$c" ] && diff "$r" "$c" > "$DIFF/$(basename "$r").diff" 2>/dev/null; }
      done < <(outputs "$REF" "$name") ;;
  esac
  if [ $ok = 1 ]; then echo "PASS $name"; else echo "FAIL $name"; fi
}

main() {
  if [ "${1:-}" = --one ]; then FMT="$2"; shift 2; set_dirs; one "$1"; return; fi
  FMT="${1:?usage: compare.sh FORMAT [SCORE|DIR ...]}"; shift
  [ $# -gt 0 ] || set -- "$REFERENCE/src/vtest/scores"
  set_dirs; mkdir -p "$REF" "$CUR" "$DIFF"; rm -rf "${CUR:?}"/* "${DIFF:?}"/*
  local report="$ROOT/out/report-$FMT.txt" a
  for a in "$@"; do
    if [ -d "$a" ]; then find "$a" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \); else echo "$a"; fi
  done | sort | tr '\n' '\0' |
    xargs -0 -n 1 -P "${JOBS:-$(sysctl -n hw.ncpu)}" "$ROOT/tools/compare.sh" --one "$FMT" | sort -k2 > "$report"
  local pass fail; pass=$(grep -c '^PASS' "$report"); fail=$(grep -c '^FAIL' "$report")
  echo "$FMT: $pass passed, $fail failed of $((pass + fail)) (report: ${report#$ROOT/})"
  [ "$fail" = 0 ]
}
set_dirs() { REF="$REFERENCE/cache/$FMT"; CUR="$ROOT/out/cur/$FMT"; DIFF="$ROOT/out/diff/$FMT"; }
main "$@"; exit
