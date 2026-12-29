#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare bscore (ours) against the MuseScore 4.7.8 reference, with identical CLI args.
#
#   tools/compare.sh FORMAT [SCORE|DIR ...]
#
# FORMAT: drawdata | mscx | musicxml | mxl | mei | mid | svg | png | pdf | meta | elements
# Default corpus: reference/src/vtest/scores. Reference outputs are cached in reference/cache/ (shared by all worktrees).
# FLAGS="--gp-linked" passes more flags to both; such references and outputs have folders of their own.
# OURS="--raster gpu" passes more flags to bscore alone; the outputs have a folder of their own, the references are the usual ones.
# Exit 0 only if every score matches. Report: out/report-FORMAT.txt, or the file REPORT, for two sets at once (each with output folders of its own). One score at a time, in this one shell: the workers
# are the parallelism, and a process per score cost more than our own conversions.
# Byte-identical outputs pass directly. Otherwise DrawData must pass both MuseScore's comparator
# and a comparison in page coordinates (DrawDataComp ignores the state transforms).
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export FLAGS="${FLAGS:-}" OURS="${OURS:-}"

# run TOOL NAME OUTDIR SCORE: produce OUTDIR/NAME.<ext> for this format, in at most LIMIT (default 300) s; the tool's exit status is the
# result. drawdata reads a directory: OUTDIR/.stage holds the score behind a symlink named NAME.
run() {
  local tool="$1" name="$2" dir="$3" score="$4" t="timeout ${LIMIT:-300}" ours=""
  [ "$tool" = "$BSCORE" ] && ours="$OURS"
  case "$FMT" in
    drawdata)
      mkdir "$dir/.stage" && ln -s "$score" "$dir/.stage/$name.${score##*.}" &&
        $t "$tool" -F -t --diagnostic-gen-drawdata "$dir/.stage" --diagnostic-output "$dir" >/dev/null 2>&1 ;;
    meta) $t "$tool" -F -t --score-meta "$score" > "$dir/$name.json" 2>/dev/null ;;
    elements) $t "$tool" -F --score-elements "$score" > "$dir/$name.json" 2>/dev/null ;;
    *) $t "$tool" -F -t $FLAGS $ours -o "$dir/$name.$FMT" "$score" >/dev/null 2>&1 ;;   # svg/png write NAME-<page>.FMT
  esac
}

# key SCORE: what outputs and the cache are named by: file name, extension and a content hash, so x.mscx and x.mscz,
# or two different files with one name, never share a reference.
key() { local b; b="$(basename "$1")"; echo "${b%.*}_${b##*.}_$(shasum "$1" | cut -c1-10)"; }

# PDFs carry dates, UUIDs and /ID, MEI dates and random ids, MusicXML the day it was written: drop those before comparing.
norm() { case "$1" in *.mei) python3 -I "$ROOT/tools/mei_ids.py" "$1" ;; *.pdf) LC_ALL=C sed -E '/CreationDate|ModDate|CreateDate|DocumentID|InstanceID|^\/ID /d' "$1" ;;
  *.musicxml) musicxml_dates "$1" ;; *) cat "$1" ;; esac; }
# The encoding date is the day of the export. MuseScore writes a creation date the score lacks as that same day
# (exportmusicxml.cpp), so only a creation date equal to the encoding date was generated: a score's own date stays.
musicxml_dates() {
  local d; d="$(LC_ALL=C sed -nE 's/.*<encoding-date>([0-9]{4}-[0-9]{2}-[0-9]{2})<.*/\1/p' "$1" | head -1)"
  [ -n "$d" ] || { cat "$1"; return; }
  LC_ALL=C sed -E "s/<encoding-date>$d</<encoding-date></; s/(<miscellaneous-field name=\"creationDate\">)$d</\\1</" "$1"
}
# Studio's IODevice export writes exactly these two members. Compare their
# contents, not ZIP timestamps or deflate choices. Check unzip's status (CRC)
# before comparing so two failed extractions cannot count as a match.
mxl_members() {
  [ "$(unzip -Z1 "$1")" = $'META-INF/container.xml\nscore.xml' ] &&
    unzip -p "$1" META-INF/container.xml > "$2.container" && [ -s "$2.container" ] &&
    unzip -p "$1" score.xml > "$2.musicxml" && [ -s "$2.musicxml" ]
}
mxl_same() {
  local t ok=1; t="$(mktemp -d)" || return 1
  mxl_members "$1" "$t/ref" && mxl_members "$2" "$t/cur" &&
    cmp -s "$t/ref.container" "$t/cur.container" && same "$t/ref.musicxml" "$t/cur.musicxml" && ok=0
  rm -rf "$t"; return "$ok"
}
same() {
  case "$1" in *.mxl) mxl_same "$1" "$2"; return ;; esac
  cmp -s "$1" "$2" && return 0
  case "$1" in *.pdf) pdf_same "$1" "$2" ;; *) cmp -s <(norm "$1") <(norm "$2") ;; esac
}

# A PDF matches when its document info (title, author, creator, page count, sizes, version; not the producer or dates)
# is the same and every page renders pixel-identical: our PDF writer is not Qt's, so its bytes cannot be.
pdf_meta() {   # both PDFs open, with the same metadata, page count and page sizes
  local info='^(Title|Author|Creator|Pages|Page +[0-9]+ (size|rot)|PDF version|Encrypted|Tagged):' ri ci
  ri="$(pdfinfo -l -1 "$1")" && ci="$(pdfinfo -l -1 "$2")" || return 1
  [ "$(grep -cE "$info" <<<"$ri")" -ge 6 ] || return 1     # a filter that matches nothing would compare nothing
  [ "$(grep -E "$info" <<<"$ri")" = "$(grep -E "$info" <<<"$ci")" ]
}
pdf_same() {
  pdf_meta "$1" "$2" || return 1
  local r t ok=0; r="$(raster "$1")" || return 1; t="$(mktemp -d)"
  pdftoppm -r 200 -png "$2" "$t/p" && [ -n "$(ls "$r")" ] && diff -rq "$r" "$t" >/dev/null && ok=1
  rm -rf "$t"; [ $ok = 1 ]
}
# raster PDF: a folder of its pages rendered at 200 dpi, kept by content digest under the reference cache, so MuseScore's
# PDFs, which don't change, are rendered once (renamed into place whole, and a rename onto one another run made first fails: never half-written or nested).
raster() {
  local d; d="$REF/.raster/$(shasum "$1" | cut -c1-40)"
  [ -d "$d" ] || { local t; t="$(mktemp -d "$REF/.raster.XXXXXX")" && pdftoppm -r 200 -png "$1" "$t/p" &&
    mkdir -p "$REF/.raster" && { python3 -Ic 'import os,sys; os.rename(sys.argv[1], sys.argv[2])' "$t" "$d" 2>/dev/null || rm -rf "$t"; } || { rm -rf "$t"; return 1; }; }
  echo "$d"
}

# outputs DIR NAME: the nonempty files a score produced, and no other's ("x-1.svg" is page 1 of "x").
outputs() {
  local f rest
  for f in "$1/$2".* "$1/$2"-*; do
    rest="${f#"$1/$2"}"
    case "$FMT" in
      svg|png) [[ "$rest" =~ ^-[0-9]+\.$FMT$ ]] || continue ;;
      *) [[ "$rest" =~ ^\.[a-z][a-z0-9]*$ ]] || continue ;;
    esac
    [ -s "$f" ] && echo "$f"
  done
}

# produce TOOL NAME DEST SCORE: run TOOL in a private dir (exports also write sidecar files such as audiosettings.json
# and META-INF/ next to the output); only if it succeeds, move NAME's outputs into DEST. NAME's earlier outputs in DEST
# go first, so what DEST holds afterwards is this run's or nothing: a failed or timed-out run publishes nothing (never
# cached, never compared), and a score met twice (a repeated path, identical fixtures) is judged by its own run.
produce() {
  local tmp f rc
  while IFS= read -r f; do rm -f "$f"; done < <(outputs "$3" "$2")
  tmp="$(mktemp -d "$3/.run.XXXXXX")"
  run "$1" "$2" "$tmp" "$4"; rc=$?
  WROTE="$(outputs "$tmp" "$2")"   # what the run wrote, even if it failed: a refusal must write nothing
  [ $rc = 0 ] && while IFS= read -r f; do mv -f "$f" "$3/"; done <<< "$WROTE"
  rm -rf "$tmp"; return $rc
}

# show_diff REF CUR OUT: a diff for the worker to read (the verdict is already FAIL). Apple's diff takes 0.4 s on two
# 26 MB files but hours on the same bytes through pipes, so normalized copies go to temporary files, never <(...).
show_diff() {
  local t; t="$(mktemp -d)"
  norm "$1" > "$t/ref"; norm "$2" > "$t/cur"
  timeout 120 diff "$t/ref" "$t/cur" > "$3" 2>/dev/null
  [ $? = 124 ] && echo "(diff took over 120 s)" > "$3"
  rm -rf "$t"; return 0
}

# one SCORE: print "PASS name", or "FAIL name (why)"
one() {
  local s="$1" name rc ro co mrc=0; [ -f "$s" ] || { echo "FAIL $s (no such score)"; return; }
  [[ "$s" = /* ]] || s="$PWD/$s"   # absolute: drawdata stages it behind a symlink
  name="$(key "$s")"
  # A known MuseScore defect (tools/known-defects.txt) that the user approved: skipped, or compared with the one leeway its
  # entry names. One still pending is compared like any score, and its reason only explains the failure.
  local why relax="" pending=""; why="$(defect "${name##*_}")"
  if [ -n "$why" ]; then
    [ "${why%%$'\t'*}" = approved ] || pending=1
    why="${why#*$'\t'}"; relax="${why%%$'\t'*}"; why="${why#*$'\t'}"
    [ -n "$relax$pending" ] || { echo "SKIP $name (MuseScore defect: $why)"; return; }
  fi
  ro="$(outputs "$REF" "$name")"
  # Warm the shared cache. Rendering every page takes MuseScore long on big scores (goldberg's 119 PNG pages: 12 min), so
  # it gets 30 minutes for those; 5 for the rest, where only a hang (a corrupt file) runs that long.
  local lim=300; case "$FMT" in svg|pdf|png) lim=1800 ;; esac
  local mwrote=""
  [ -n "$ro" ] || { LIMIT=$lim produce "$MSCORE" "$name" "$REF" "$s"; mrc=$?; mwrote="$WROTE"; ro="$(outputs "$REF" "$name")"; }
  # MuseScore refuses the file: we match by refusing it the same way, an ordinary error status (1-123: not a timeout,
  # 124, a launch failure, 125-127, or a signal, 128+) that is the same, and neither run writing anything at all.
  [ -n "$ro" ] || {
    produce "$BSCORE" "$name" "$CUR" "$s"; rc=$?
    [ -n "$(outputs "$CUR" "$name")" ] && { echo "FAIL $name (only bscore gives output)"; return; }
    [ $mrc -ge 1 ] && [ $mrc -le 123 ] && [ $rc = $mrc ] && [ -z "$mwrote" ] && [ -z "$WROTE" ] &&
      { echo "PASS $name (both refuse, exit $rc)"; return; }
    echo "FAIL $name (neither gives output: MuseScore exit $mrc, bscore exit $rc)"; return; }
  produce "$BSCORE" "$name" "$CUR" "$s"; rc=$?
  [ $rc = 0 ] || { echo "FAIL $name (bscore exit $rc)"; return; }
  co="$(outputs "$CUR" "$name")"
  [ -n "$co" ] || { echo "FAIL $name (no output)"; return; }
  [ "${ro//"$REF/"/}" = "${co//"$CUR/"/}" ] || { echo "FAIL $name (different output files, e.g. page count)"; return; }
  local ok=1 r c
  case "$FMT" in
    drawdata)
      if ! cmp -s "$REF/$name.json" "$CUR/$name.json"; then
        # MuseScore's verdict: app/ddcomp is its comparator ported (same verdict on 1448 validated pairs, seconds
        # instead of 20 min on big scores); COMPARATOR=mscore asks MuseScore itself, for a final double check.
        if [ "${COMPARATOR:-ddcomp}" = mscore ]; then
          "$MSCORE" -F --diagnostic-com-drawdata "$REF/$name.json" "$CUR/$name.json" \
            --diagnostic-output "$DIFF/$name.json" >/dev/null 2>&1 || ok=0
        else
          "$DDCOMP" "$REF/$name.json" "$CUR/$name.json" --diff "$DIFF/$name.txt" >/dev/null 2>&1 || ok=0
        fi
        if [ $ok = 1 ]; then
          if python3 -I "$ROOT/tools/drawdiff.py" --check "$REF/$name.json" "$CUR/$name.json" > "$DIFF/$name.diff"; then
            rm -f "$DIFF/$name.diff"
          else
            ok=0
          fi
        fi
        # Last digits only (the user's choice: MuseScore takes macOS's sin/cos/atan, which round wrongly on 1-2% of
        # inputs; ours round correctly on every platform): passes, marked, so it never reads as exact.
        if [ $ok = 0 ] && python3 -I "$ROOT/tools/drawdiff.py" --within "$TOL" "$REF/$name.json" "$CUR/$name.json" > "$DIFF/$name.within"; then
          ok=2
        fi
      fi ;;
    *)
      while IFS= read -r r; do
        c="$CUR/$(basename "$r")"
        [ -f "$c" ] && same "$r" "$c" || { ok=0; [ -f "$c" ] && show_diff "$r" "$c" "$DIFF/$(basename "$r").diff"; }
      done <<< "$ro"
      [ $ok = 0 ] && [ -n "$relax" ] && relaxed "$relax" "$name" "$s" "$ro" && ok=3 ;;
  esac
  case $ok$pending in 01) echo "FAIL $name (difference without the user's approval${relax:+, and more than its leeway $relax}: $why)"; return ;;
    31) echo "FAIL $name (difference without the user's approval, $relax: $why)"; return ;; esac
  case $ok in 1) echo "PASS $name" ;; 2) echo "PASS $name (within $TOL)" ;; 3) echo "PASS $name (MuseScore defect, $relax: $why)" ;;
    *) echo "FAIL $name" ;; esac
}

# defect DIGEST: "DECISION<tab>LEEWAY<tab>REASON" if the list (tools/known-defects.txt) has the score for this format. DECISION is
# approved only for exactly "approved (user, YYYY-MM-DD)", else pending. LEEWAY empty: nothing of the format is compared once approved.
DEFECTS="${DEFECTS:-$ROOT/tools/known-defects.txt}"
defect() {
  awk -F'\t' -v h="$1" -v t="$FMT" '$1 == h { n = split($2, e, ","); for (i = 1; i <= n; i++) {
    split(e[i], f, ":"); if (f[1] == "*" || f[1] == t) {
    print ($4 ~ /^approved \(user, 20[0-9][0-9]-[01][0-9]-[0-3][0-9]\)$/ ? "approved" : "pending") "\t" f[2] "\t" $5; exit } } }' "$DEFECTS"
}

# relaxed LEEWAY NAME SCORE REF_OUTPUTS: the outputs match but for the one documented defect.
#   unordered=CLASS[+CLASS]  lines of those SVG classes may change places among their own class's slots (MuseScore writes them in a
#              different order each run); every other line must be where it is, and the moved lines the same set
#   anyrun     byte-identical (after norm) to one of RUNS MuseScore runs, kept in REF/.runs/NAME/K (MuseScore picks one of
#              several results per run; we must give exactly one of them)
RUNS=6
relaxed() {
  local r c k d ok
  case "$1" in
    unordered=*)   # lines of these classes may change places among themselves; every other line stays put
      [[ "${1#unordered=}" =~ ^[A-Za-z]+(\+[A-Za-z]+)*$ ]] || { echo "compare.sh: bad classes in leeway $1" >&2; return 1; }
      local re; re="class=\"(${1#unordered=})\""; re="${re//+/|}"
      while IFS= read -r r; do c="$CUR/$(basename "$r")"; [ -f "$c" ] || return 1
        cmp -s <(LC_ALL=C grep -E "$re" "$r" | LC_ALL=C sort) <(LC_ALL=C grep -E "$re" "$c" | LC_ALL=C sort) || return 1
        cmp -s <(LC_ALL=C sed -E "/$re/s/.*/@moved@/" "$r") <(LC_ALL=C sed -E "/$re/s/.*/@moved@/" "$c") || return 1
      done <<< "$4" ;;
    anyorder)      # drawn elements (lines with a class) the same set in any order; everything else (XML declaration, svg, title,
                   # desc, closing tags) in place: for files whose element order MuseScore varies in almost every class
      while IFS= read -r r; do c="$CUR/$(basename "$r")"; [ -f "$c" ] || return 1
        cmp -s <(LC_ALL=C grep ' class="' "$r" | LC_ALL=C sort) <(LC_ALL=C grep ' class="' "$c" | LC_ALL=C sort) || return 1
        cmp -s <(LC_ALL=C sed '/ class="/s/.*/@drawn@/' "$r") <(LC_ALL=C sed '/ class="/s/.*/@drawn@/' "$c") || return 1
      done <<< "$4" ;;
    innerbeams)    # MusicXML: which beams after the first break at a note (its <beam number="2"> and up) may differ
      while IFS= read -r r; do c="$CUR/$(basename "$r")"; [ -f "$c" ] || return 1
        cmp -s <(norm "$r" | sed -E '/^ *<beam number="[2-9]"/d') <(norm "$c" | sed -E '/^ *<beam number="[2-9]"/d') || return 1
      done <<< "$4" ;;
    anyrun)
      for k in $(seq 1 $RUNS); do
        d="$REF/.runs/$2/$k"
        [ -d "$d" ] || { mkdir -p "$REF/.runs/$2"; local t; t="$(mktemp -d "$REF/.runs/$2/.run.XXXXXX")"
          LIMIT=300 run "$MSCORE" "$2" "$t" "$3" && [ -n "$(outputs "$t" "$2")" ] &&
            python3 -Ic 'import os,sys; os.rename(sys.argv[1], sys.argv[2])' "$t" "$d" 2>/dev/null; rm -rf "$t"; }
        [ -d "$d" ] || continue
        ok=1; while IFS= read -r r; do c="$CUR/$(basename "$r")"; [ -f "$c" ] && same "$r" "$c" || ok=0; done < <(outputs "$d" "$2")
        [ "$(outputs "$d" "$2" | wc -l)" = "$(outputs "$CUR" "$2" | wc -l)" ] || ok=0
        [ $ok = 1 ] && return 0
      done; return 1 ;;
    drawdata)      # a PDF that differs only by drawing positions within the tolerance: valid, same pages and sizes, at most
                   # PIXELS (16) grey pixels apart in all at 200 dpi, and the drawn data passes on its own
      while IFS= read -r r; do c="$CUR/$(basename "$r")"; [ -f "$c" ] && pdf_meta "$r" "$c" || return 1
        local ta tb n; ta="$(mktemp -d)"; tb="$(mktemp -d)"
        pdftoppm -r 200 -gray "$r" "$ta/p" && pdftoppm -r 200 -gray "$c" "$tb/p" &&
          n="$("$PYTHON" -I "$ROOT/tools/pixdiff.py" "$ta" "$tb")"; local rc=$?; rm -rf "$ta" "$tb"
        [ $rc = 0 ] && [ -n "$n" ] && [ "$n" -le "${PIXELS:-16}" ] || return 1
      done <<< "$4"
      ( FMT=drawdata; set_dirs; one "$3" ) | grep -q '^PASS' ;;
    *) echo "compare.sh: unknown leeway $1 in tools/known-defects.txt" >&2; return 1 ;;
  esac
}

main() {
  if [ "${1:-}" = --one ]; then FMT="$2"; shift 2; set_dirs; one "$1"; return; fi
  FMT="${1:?usage: compare.sh FORMAT [SCORE|DIR ...]}"; shift
  [ $# -gt 0 ] || set -- "$REFERENCE/src/vtest/scores"
  set_dirs; mkdir -p "$REF" "$CUR" "$DIFF"; rm -rf "${CUR:?}"/* "${DIFF:?}"/*
  if [ "$FMT" = drawdata ] && [ "${COMPARATOR:-ddcomp}" != mscore ]; then
    (cd "$ROOT" && blood build ddcomp.main -o "$DDCOMP" >/dev/null 2>&1) || { echo "compare.sh: cannot build ddcomp" >&2; exit 1; }
  fi
  local report="${REPORT:-$ROOT/out/report-$FMT${FLAGS// /}${OURS// /}.txt}" a s
  for a in "$@"; do
    if [ -d "$a" ]; then find "$a" -maxdepth 1 \( -name '*.mscx' -o -name '*.mscz' \); else echo "$a"; fi
  done | sort | while IFS= read -r s; do one "$s" </dev/null; done | sort -k2 > "$report"
  local pass fail skip; pass=$(grep -c '^PASS' "$report"); fail=$(grep -c '^FAIL' "$report"); skip=$(grep -c '^SKIP' "$report")
  echo "$FMT: $pass passed, $fail failed of $((pass + fail))$( [ "$skip" = 0 ] || echo ", $skip skipped as MuseScore defects") (report: ${report#$ROOT/})"
  [ "$fail" = 0 ]
}
export DDCOMP="$ROOT/app/ddcomp/ddcomp" COMPARATOR="${COMPARATOR:-ddcomp}"
TOL=0.001   # drawdata: coordinates may differ by this much in page units (a page is ~3000 wide), see one()
set_dirs() { local d="$FMT${FLAGS// /}" o="$FMT${FLAGS// /}${OURS// /}"; [ -z "${REPORT:-}" ] || o="$o@$(basename "$REPORT" .txt)"; REF="$REFERENCE/cache/$d"; CUR="$ROOT/out/cur/$o"; DIFF="$ROOT/out/diff/$o"; }
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; exit; fi
