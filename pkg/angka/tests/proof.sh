#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare two readings or score a frozen draft against a printed fixture.
set -euo pipefail
usage() {
    echo 'usage: proof.sh [--readings] first second [uncertain-bar ...]' >&2
    echo '       proof.sh --photo [--print page.systems] key draft [uncertain-bar ...]' >&2
    echo '       proof.sh --breaks draft.angka' >&2
    echo '       proof.sh --marks|--arcs|--unison|--positions|--syllables|--punctuation|--blanks|--cues|--route|--systems complete.angka' >&2
    echo '       proof.sh --rhythm angka|jianpu complete.angka' >&2
    exit 2
}
readings=0
photo=0
print_map=
scan=
case ${1:-} in
    --readings) readings=1; shift ;;
    --photo)
        photo=1; shift
        if [[ ${1:-} == --print ]]; then
            [[ $# -ge 4 && -f $2 ]] || usage
            print_map=$2; shift 2
        fi ;;
    --breaks)
        [[ $# == 2 ]] || usage
        # Inventory the line ends copied from the page before the notes
        # are readable. No import, layout or guesses about missing bars.
        # A proposed Fine alone is not a confirmed line ending.
        awk '
        { sub(/\r$/, "") }
        /^[|]/ {
            if (bar && boundary) printf "%d%s ", bar, (boundary == "maybe" ? "?" : "")
            bar++
            boundary = ""
        }
        /^(Break|Refrein|Fine(: .*)?)$/ { boundary = "yes" }
        /^[?] Fine(: .*)?$/ && !boundary { boundary = "maybe" }
        END {
            if (!bar) { print "no written bars" > "/dev/stderr"; exit 2 }
            print bar
        }' < "$2"
        exit ;;
    --marks|--arcs|--unison|--positions|--syllables|--punctuation|--blanks|--cues|--route|--systems) [[ $# == 2 ]] || usage; scan=${1#--}; shift ;;
    --rhythm) [[ $# == 3 && $2 =~ ^(angka|jianpu)$ ]] || usage; scan=$2; shift 2 ;;
esac
[[ -n $scan || ( $# -ge 2 && $1 != --* ) ]] || usage
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
notation="$root/pkg/angka/tests/notation.awk"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
if [[ -n $scan ]]; then
    # Compare with a separate scan of the marks on the photo. The lyric
    # chart validates the draft but skips rests and tied continuations.
    # Count every written digit so repeated digits stay distinguishable.
    cp "$1" "$tmp/draft.angka"
    "$bin" --lyrics-check "$tmp/draft.angka" > "$tmp/chart"
    if [[ $scan =~ ^(marks|angka|jianpu)$ ]]; then
        awk -v scan="$scan" -f "$notation" "$tmp/draft.angka"
        exit
    fi
    if [[ $scan =~ ^(positions|syllables|punctuation|blanks|cues|arcs|unison)$ ]]; then
        # Map attacks in the expanded chart back to written columns.
        # Only the importer decides which verses sing through a slur.
        awk -F '\t' -v scan="$scan" '
        # The chart quotes literal lyric controls. Read those as a
        # unit, ignoring unquoted hyphens, elisions, skips and holds.
        function punctuation(cell,    text,token) {
            while (match(cell, /\\.|[.,:;!?"\047()]|‘|’|“|”|…|。|，|、|？|！/)) {
                token = substr(cell,RSTART,RLENGTH)
                cell = substr(cell,RSTART+RLENGTH)
                sub(/^\\/, "", token)
                text = text token
            }
            return text
        }
        function neighbor(v, i) {
            return (v,i) in syllable ? syllable[v,i] : "-"
        }
        function arc(kind, start) {
            if (scan == "arcs") print kind, start, at
            # An arc between adjacent identical pitches might be either
            # kind. Do not suggest a second slur inside an existing one,
            # or a tie between digits already tied as well as slurred.
            if (scan != "unison" || start != prev) return
            # The importer checked both ends of each tie. For a slur
            # compare the strokes and dots once we reach the closing ).
            if (kind == "tie" && opened > closed) return
            if (kind == "slur" && (tied_in || previous_pitch != pitch)) return
            pair[++pairs] = kind " " start " " at
            ending[pairs] = at
        }
        NR == FNR {
            # The chart pads missing rows (e.g. verse 2 in a shared
            # refrain) with skips. They are not readings to check.
            if (/^w[0-9]+:/) {
                v = substr($0,2)+0
                written[bars,v] = 1
                if (v > last[bars]) last[bars] = v
            }
            if (!/^[|]/) next
            bars++
            digit = 0
            for (i = 1; i <= length($0); i++) {
                c = substr($0,i,1)
                if (c == "~") tied = 1
                if (c == "(") opening = 1
                if (c == ")") arc("slur", starts[++closed])
                if (index("/\\^_",c)) pitch = pitch c
                if (c !~ /[0-7]/) continue
                digit++
                prev = at
                at = bars ":" digit
                previous_pitch = pitch
                pitch = c
                tied_in = tied
                if (tied) arc("tie", prev)
                # A slur covers the last digit, not its first. A new
                # slur can start on that same last digit: (1 (2) 3).
                if (opened > closed) covered[bars,digit] = 1
                if (opening) { starts[++opened] = at; opening = 0 }
                if (c != "0" && !tied) column[bars,++attacks[bars]] = digit
                tied = 0
            }
            next
        }
        /^bar / { bar = substr($1,5) + 0; next }
        /^  / {
            if (scan == "arcs") next
            pos = column[bar,++seen[bar]]
            # Until a verse has its first syllable the chart has no
            # column for it. An explicit row can only skip those attacks.
            gaps = scan == "blanks" || scan == "cues"
            for (v = 1; v < NF || (gaps && v <= last[bar]); v++) {
                cell = v < NF ? $(v+1) : v "  *"
                if (cell !~ /^[0-9]+  .+/ || cell+0 != v) bad = 1
                sub(/^[0-9]+  /, "", cell)
                blank = cell == "_" || cell == "*"
                if (scan == "unison") {
                    if (!blank) sung[bar ":" pos] = 1
                    continue
                }
                if (scan == "syllables" || scan == "punctuation") {
                    if (blank) continue
                    # Keep the chart spelling, including hyphens and
                    # escaped lyric controls. A lone 0 is text too.
                    mark = scan == "syllables" ? cell : punctuation(cell)
                    if (mark == "") continue
                    if (v > verses[bar]) verses[bar] = v
                    cells[bar,v] = cells[bar,v] " " pos ":" mark
                    continue
                }
                if (gaps) {
                    if (scan == "cues" && !blank) {
                        syllable[v,++count[v]] = bar ":" pos " " cell
                    }
                    if (!blank || !written[bar,v] || covered[bar,pos]) continue
                    if (scan == "cues") {
                        # Neither a tie nor another gap advances the
                        # syllable index. Do not suggest a hold or skip.
                        note = $1
                        gsub(/[ ()~]/, "", note)
                        cue[++nc] = "w" v " " bar ":" pos " " note
                        verse[nc] = v
                        left[nc] = count[v]+0
                        continue
                    }
                    mark = cell
                } else {
                    if (blank) continue
                    # Mask escaped punctuation first. Repeat the digit
                    # for each word sung there, even before a hyphen.
                    gsub(/\\./, "x", cell)
                    mark = sub(/-$/, "", cell) ? "-" : ""
                    sub(/^~+/, "", cell)
                    sub(/~+$/, "", cell)
                    for (j = gsub(/~+/, "", cell); j > 0; j--) mark = "~" pos mark
                }
                if (v > verses[bar]) verses[bar] = v
                prior = cells[bar,v]
                cells[bar,v] = prior (prior && prior !~ /-$/ ? "," : "") pos mark
            }
        }
        END {
            if (scan == "arcs") exit !bars
            for (b = 1; b <= bars; b++) if (seen[b]+0 != attacks[b]+0) bad = 1
            if (!bars || bad) {
                print "cannot match lyric chart to written digits" > "/dev/stderr"
                exit 2
            }
            if (scan == "cues") {
                for (i = 1; i <= nc; i++) {
                    v = verse[i]
                    print cue[i], "|", neighbor(v,left[i]), "|", neighbor(v,left[i]+1)
                }
                exit
            }
            if (scan == "unison") {
                for (i = 1; i <= pairs; i++) if (!sung[ending[i]]) print pair[i]
                exit
            }
            for (b = 1; b <= bars; b++) {
                if (scan == "blanks" && !verses[b]) continue
                printf "%d", b
                for (v = 1; v <= verses[b]; v++) if (cells[b,v]) printf " w%d:%s", v, cells[b,v]
                print ""
            }
        }' "$tmp/draft.angka" "$tmp/chart"
        exit
    fi
    if [[ $scan == route || $scan == systems ]]; then
        "$bin" -o "$tmp/play.mpos" "$tmp/draft.angka"
        awk -v scan="$scan" -f "$root/pkg/angka/tests/mpos.awk" "$tmp/draft.angka" "$tmp/play.mpos"
        exit
    fi
    usage
fi
# Validate each reading and normalize lyric spacing and checkpoints. Keep
# the original beats too. Rebuilding a score turns [1.] into a plain 1.
cp "$1" "$tmp/first.angka"
cp "$2" "$tmp/second.angka"
key="$tmp/key.angka"
readback="$tmp/read.angka"
# Never treat a rejected answer key as a source of correct bars. Two
# independent readings can both have gaps, including in the same beat.
status=0
"$bin" -o "$key" "$tmp/first.angka" || status=$?
if (( status && (!readings || status != 40) )); then exit "$status"; fi
"$bin" -o "$readback" "$tmp/second.angka" || status=$?
if (( status == 40 )); then
    # An unreadable beat can prevent import of an entire page. Compare
    # both texts as written and keep the failed import status. Never fill
    # the gap with a guessed pitch, a rest or material from the key.
    key="$tmp/first.angka"
    readback="$tmp/second.angka"
elif (( status != 0 )); then
    exit "$status"
fi
# Scan the written rows, not a rewrite that may omit explicit skips.
# A missing row or arc must not earn more credit than a copied one.
confirm() {
    "$0" --blanks "$1"
    "$0" --unison "$1"
}
reports=(key_scan=0)
if [[ -n $print_map ]]; then
    # The reader sees line ends, not which of them were forced. Never
    # infer the source layout by reflowing either text at default size.
    "$0" --breaks "$tmp/first.angka" > "$tmp/required"
    "$0" --breaks "$tmp/second.angka" > "$tmp/copied"
    cp "$print_map" "$tmp/printed"
    reports+=(margin=1 "$tmp/required" margin=2 "$tmp/copied" margin=3 "$tmp/printed" margin=0)
fi
if (( photo )); then
    if (( status )); then
        # A partial draft has no chart. Withhold ambiguous bars of
        # the original without supplying any missing notes or words.
        if [[ $(grep -c '^[|]' "$key") != $(grep -c '^[|]' "$readback") ]]; then
            echo 'cannot match bars to the key; keep one row per bar, using | ? | for a gap' >&2
            exit "$status"
        fi
    else
        confirm "$tmp/second.angka" > "$tmp/draft.confirm"
        reports+=("$tmp/draft.confirm")
    fi
    confirm "$tmp/first.angka" > "$tmp/original.confirm"
    reports+=(key_scan=1 "$tmp/original.confirm" key_scan=0)
    # A gap blocks the chart, not a comparison of the other written
    # rows. Always use bracket depths, never infer the print style.
    awk -v scan=photo -f "$notation" "$tmp/first.angka" > "$tmp/original.notes"
    awk -v scan=photo -f "$notation" "$tmp/second.angka" > "$tmp/draft.notes"
    reports+=(side=1 "$tmp/original.notes" side=2 "$tmp/draft.notes" side=0)
    # The same lyric row can land on different digits after a rest
    # moves. Conversely a hold and a skip can look exactly alike.
    # Compare the printed syllables only when both charts exist.
    if (( !status )); then
        "$0" --syllables "$tmp/first.angka" > "$tmp/original.syllables"
        "$0" --syllables "$tmp/second.angka" > "$tmp/draft.syllables"
        reports+=(chart=1 "$tmp/original.syllables" chart=2 "$tmp/draft.syllables" chart=0)
    fi
fi
shift 2
for n in "$@"; do
    [[ "$n" =~ ^[1-9][0-9]*$ ]] || { echo "bad bar number: $n" >&2; exit 2; }
done
awk -v uncertain="$*" -v status="$status" -v readings="$readings" -v photo="$photo" '
function compare(label, a, b) {
    if (a "" != b "") printf "  %s  <%s> vs <%s>\n", label, a, b
}
# Compare by written position, even for zeros and the far end of a
# tie. A gap or a different digit count leaves the alignment unknown.
function mark(cell, pattern) {
    return match(cell, pattern) ? substr(cell,RSTART,RLENGTH) : ""
}
function differences(bar,    a,b,n,m,j,k) {
    if (missing[bar] || digits[1,bar] == digits[2,bar]) return
    n = split(digits[1,bar],a," ")
    m = split(digits[2,bar],b," ")
    if (n != m) {
        compare("digit count", n, m)
        return
    }
    for (j = 1; j <= n; j++) if (a[j] != b[j]) {
        for (k = 1; k <= types; k++)
            compare("digit " j " " kind[k], mark(a[j],pattern[k]), mark(b[j],pattern[k]))
    }
}
# One position per written bar, including silent bars. A gap counts
# against the scan but cannot tell us which mark was wrong.
function record(scan, grade) {
    strip[scan] = strip[scan] grade
    if (grade != "-") counted[scan]++
    if (grade == "✓") hits[scan]++
}
# With a gap elsewhere on the page, the writer cannot canonicalize
# Pa- _ gi to Pa-_ gi. Ignore spaces after a join here too, but keep
# the word boundary after a printed hyphen (Pa\- gi).
function close_joins(s,    out,i,c) {
    if (!index(s, "- ")) return s
    for (i = 1; i <= length(s); i++) {
        c = substr(s,i,1)
        out = out c
        if (c == "\\") out = out substr(s,++i,1)
        else if (c == "-" && substr(s,i+1,1) == " ") i++
    }
    return out
}
# A slur also prints on every whole bar between its endpoints. Resolve
# each run without endpoints from either side: a close after a gap can
# establish the slur even when its opening digit was unreadable.
function boundary(f,b,before,after,    state,i) {
    state = leaving[f]
    if (state == "?") state = before
    for (i = edge[f]+1; i < b; i++) through[f,i] = state
    edge[f] = b
    leaving[f] = after
}
function arcs(f,b,text,    note,start,stop) {
    while (match(text, /[(]?[0-7?][\/\\^_@]*[)]?~?\047?/)) {
        note = substr(text,RSTART,RLENGTH)
        text = substr(text,RSTART+RLENGTH)
        if (note == "?") boundary(f,b,"?","?")
        # At a shared endpoint (2) the old slur ends before the new one starts.
        start = index(note,"(")
        stop = index(note,")")
        if (start || stop) boundary(f,b,stop ? "yes" : "no",start ? "yes" : "no")
    }
    # Only the last digit can tie into the next bar, regardless of
    # continuation dots or a longer slur. Only a bare gap hides the tie.
    if (note != "?") incoming[f,b+1] = index(note,"~") ? "yes" : "no"
    else if (photo && f == 2 && incoming[1,b+1] == "yes") obscured[b+1] = pending_tie[b+1] = 1
}
function notation(bar,    a,b,n,m,j) {
    n = split(notes[1,bar], a, " ")
    m = split(notes[2,bar], b, " ")
    # A single placeholder can stand for the entire bar. There is
    # no evidence for aligning it to beat one and dropping the rest.
    if ((n == 3 && a[2] == "?") || (m == 3 && b[2] == "?")) {
        compare("music", notes[1,bar], notes[2,bar])
        return
    }
    compare("start", a[1], b[1])
    for (j = 2; j < n || j < m; j++) {
        if ((bar,j) in proposed) print "  beat " (j-1) " unverified"
        compare("beat " (j-1), j < n ? a[j] : "", j < m ? b[j] : "")
    }
    compare("end", a[n], b[m])
}
BEGIN {
    types = split("value accidental octave fermata breath", kind, " ")
    split("[0-7] [/\\\\]+ [_^]+ @ \047", pattern, " ")
    leaving[1] = leaving[2] = "no"
    if (readings) print "agreement between readings"
    if (status) print "draft failed to import, comparing written rows only"
    n = split(uncertain, list, " ")
    for (i = 1; i <= n; i++) unsure[list[i]] = 1
}
side {
    split($0, fields, "\t")
    digits[side,$1] = fields[2] ""
    rhythm[side,$1] = fields[3]
    next
}
chart {
    if (NF > 1) sung[chart,$1] = substr($0, length($1)+2)
    # --syllables quotes each sung cell as one digit:text field. Keep
    # the digit in the comparison too: 2:01 and 2:1 are different words.
    # Read the key first. A displaced cell is missing at its original
    # position and extra at the new one, not a match by reading order.
    for (i = 2; i <= NF; i++) {
        if ($i ~ /^w[0-9]+:$/) {
            v = substr($i,2)+0
            if (v > last_sung) last_sung = v
            continue
        }
        pos = $i+0
        if (chart == 1) {
            expected[$1,v,pos] = $i
            occupied[v]++
            absent[v]++
        } else if (($1,v,pos) in expected) {
            absent[v]--
            if (expected[$1,v,pos] == $i) correct[v]++
        } else added[v]++
    }
    next
}
margin {
    for (i = 1; i <= NF; i++) {
        if (margin == 1) required[$i] = grading_print = 1
        if (margin == 2) copied[$i+0] = ($i ~ /[?]$/ ? "?" : "yes")
        if (margin == 3) {
            if ($i !~ /^[1-9][0-9]*$/ || $i+0 <= last+0) invalid = 1
            last = $i+0
            printed[last] = "yes"
            ends++
        }
    }
    next
}
!file {
    if ($1 == "tie" || $1 == "slur") {
        # Both ends need confirmation when an arc crosses a barline.
        if (checked[$2,$3]++) next
        obscured[$2+0] = obscured[$3+0] = 1
        print (key_scan ? "key arc" : "confirm arc"), $0
    } else {
        # A hold and a skip ask about the same blank position.
        positions = $0
        gsub(/[_*]/, "", positions)
        if (checked_blanks[positions]++) next
        obscured[$1] = 1
        print (key_scan ? "key blanks in bar" : "confirm blanks in bar"), $0
    }
    next
}
{ sub(/\r$/, "") }
original {
    if (/^[|]/) {
        gsub(/ +/, " ")
        b = ++written[file]
        # Keep each proposed barline for comparison, even when the
        # repeat dots were on the other side of the line.
        if ($1 ~ /^[|]:?[?]$/) {
            pending_start[b] = 1
            sub(/[?]$/, "", $1)
        }
        if ($NF ~ /^:?[|][?]$/) {
            pending_end[b] = 1
            sub(/[?]$/, "", $NF)
        }
        # A trailing flag on a proposed beat occupies no time. Keep
        # every gap that stands for a digit, including (? and [1?].
        for (j = 2; j < NF; j++) {
            if ($j ~ /^[^?]+[?]$/ && $j != "(?") {
                proposed[b,j] = 1
                sub(/[?]$/, "", $j)
            }
        }
        # Remaining question marks stand for missing music, not flags.
        # A hidden digit must not disappear from either diagnostic.
        if (index($0, "?")) missing[b] = 1
        arcs(file,b,$0)
        notes[file,b] = $0
    }
    next
}
# Opening labels belong to the bar ahead. A return, stop or requested
# system break belongs to the previous bar, including its printed text.
/^Refrein$/ || /^([?] )?(Segno|Coda|Label .+)(: .*)?$/ {
    if (sub(/^[?] /, "")) obscured[bars[file]+1] = pending_open[bars[file]+1] = 1
    refrain[file] = (refrain[file] ? refrain[file] " / " : "") $0
    next
}
(/^Break$/ || /^([?] )?(Fine|To Coda|D[.][CS][.]( al (Fine|Coda))?|Ulang .+)(: .*)?$/) && bars[file] {
    if (ends && $0 == "Break") next
    b = bars[file]
    if (sub(/^[?] /, "")) obscured[b] = pending_close[b] = 1
    sign[file,b] = (sign[file,b] ? sign[file,b] " / " : "") $0
    next
}
/^[|]/ {
    b = ++bars[file]
    if (status && index($0, "?")) obscured[b] = 1
    lastverse = 0
    section[file,b] = refrain[file]
    refrain[file] = ""
    next
}
/^w/ && bars[file] {
    verse = substr($1, 2) + 0
    if (status) {
        if (/^w[0-9]+[?]: /) {
            obscured[b] = 1
            tentative[b,verse] = 1
            sub(/[?]: /, ": ")
        }
        if (verse <= lastverse || verse > 256 || $0 !~ /^w[0-9]+: /) {
            badrow[file,b] = 1
            next
        }
        lastverse = verse
        gsub(/[ \t]+/, " ")
        sub(/ +$/, "")
        $0 = close_joins($0)
        # Only an even number of backslashes leaves the final | free
        # to close the bar. The match includes the | itself.
        if (match($0, /\\*[|]$/) && RLENGTH % 2 == 1) sub(/ *[|]$/, "")
    }
    if (verse > verses[b]) verses[b] = verse
    # An explicit row with no new syllables can hold a verse through
    # the slur. Keep it distinct from silence after stripping the checkpoint.
    row[file,b,verse] = NF == 1 ? "|" : substr($0, length($1) + 2)
    next
}
/^V[?]? / {
    i = ++lines[file]
    if (sub(/^V[?] /, "V ")) pending_stanza[i] = 1
    stanzas[file,i] = $0
    next
}
NF {
    i = ++headings[file]
    if ($0 == "do = ?" || $0 == "? ketuk" || $0 == "?/4" || $0 == "?/8") pending_header[i] = 1
    if (/^(Nomor|Judul|Kredit)[?] /) {
        pending_header[i] = 1
        sub(/[?] /, " ")
    }
    header[file,i] = $0
}
END {
    for (i = 1; i <= 2; i++) {
        if (!bars[i] || written[i] != bars[i]) { print "cannot match written bars in reading", i; exit 2 }
        boundary(i,bars[i]+1,"no","no")
    }
    total = readings && bars[2] > bars[1] ? bars[2] : bars[1]
    if (grading_print) {
        for (i in required) if (!(i in printed)) invalid = 1
        if (invalid || last != bars[1] || bars[1] != bars[2]) {
            print "cannot match printed line ends to written bars" > "/dev/stderr"
            exit 2
        }
    }
    for (i in unsure) if (i+0 > total) { print "unknown bar", i; exit 2 }
    for (i = 1; i <= total; i++) {
        # Uncertainty prevents credit even for an exact guess. It must
        # not hide differences in readable beats or words in that bar.
        span = (1,i) in through && (2,i) in through && ((through[1,i] == "yes") != (through[2,i] == "yes"))
        unclear = span && (through[1,i] == "?" || through[2,i] == "?")
        unverified = (i in unsure || i in obscured || unclear)
        result[i] = unverified ? "?" : "×"
        label = "bar " i (unverified ? " unverified" : "")
        if (i > bars[1]) { print label, "missing from first reading"; continue }
        if (i > bars[2]) { print label, (readings ? "missing from second reading" : "missing"); continue }
        wrap = ends && printed[i] != copied[i]
        if (ends && printed[i] && !wrap) correct_ends++
        if (wrap && !printed[i]) extra_ends++
        tie = (1,i) in incoming && (2,i) in incoming && incoming[1,i] != incoming[2,i]
        music = tie || span || wrap || notes[1,i] != notes[2,i] || section[1,i] != section[2,i] || sign[1,i] != sign[2,i]
        # No alignment across a missing bar.
        shifted = 0
        if ((1,i) in digits && bars[1] == bars[2]) {
            record("marks", missing[i] ? "?" : digits[1,i] == digits[2,i] ? "✓" : "×")
            record("rhythm", missing[i] ? "?" : rhythm[1,i] == rhythm[2,i] ? "✓" : "×")
            if (!status) {
                words = (1,i) in sung || (2,i) in sung
                shifted = words && sung[1,i] != sung[2,i]
                record("words", !words ? "-" : shifted ? "×" : "✓")
            }
        }
        lyrics = shifted
        for (j = 1; j <= verses[i]; j++) if (row[1,i,j] "" != row[2,i,j] "") lyrics = 1
        if (badrow[1,i] || badrow[2,i]) print label, "invalid lyric row"
        else if (unverified) print label
        else if (!music && !lyrics) { result[i] = "✓"; exact++; continue }
        else print label, "differs in" (music ? " notation" : "") (lyrics ? " lyrics" : "")
        if (music || unverified) {
            if (i in pending_open) print "  opening sign unverified"
            if (i in pending_close) print "  closing sign unverified"
            if (i in pending_start) print "  opening barline unverified"
            if (i in pending_end) print "  closing barline unverified"
            compare("section", section[1,i], section[2,i])
            compare("sign", sign[1,i], sign[2,i])
            if (i in pending_tie) print "  incoming tie unverified"
            if (tie) compare("incoming tie", incoming[1,i], incoming[2,i])
            if (unclear) print "  slur through bar unverified"
            else if (span) compare("slur through bar", through[1,i], through[2,i])
            if (wrap) compare("line end", printed[i], copied[i])
            notation(i)
            if (photo && bars[1] == bars[2]) differences(i)
        }
        if (shifted) compare("syllables by digit", sung[1,i], sung[2,i])
        for (j = 1; j <= verses[i]; j++) {
            if ((i,j) in tentative) print "  verse " j " unverified"
            compare("verse " j, row[1,i,j], row[2,i,j])
        }
    }
    if (!readings && bars[2] > bars[1]) print bars[2]-bars[1], "extra bars"
    stanzas_total = readings && lines[2] > lines[1] ? lines[2] : lines[1]
    for (i = 1; i <= stanzas_total; i++) {
        if (i in pending_stanza) print "stanza line " i " unverified"
        else if (stanzas[1,i] == stanzas[2,i]) matched++
        compare("stanza line " i, stanzas[1,i], stanzas[2,i])
    }
    if (!readings && lines[2] > lines[1]) print lines[2]-lines[1], "extra stanza lines"
    same = 1
    for (i = 1; i <= headings[1] || i <= headings[2]; i++) {
        if (i in pending_header) {
            print "header line " i " unverified"
            pending = 1
        }
        if (header[1,i] != header[2,i]) same = 0
        compare("header line " i, header[1,i], header[2,i])
    }
    if (ends) printf "copied line ends %d/%d, %d extra (including unverified bars)\n", correct_ends, ends, extra_ends
    if (counted["marks"]) printf "digits and marks %d/%d, written rhythm %d/%d (including unverified bars)\n", hits["marks"], counted["marks"], hits["rhythm"], counted["rhythm"]
    if (counted["words"]) {
        printf "syllables by digit match in %d/%d bars with words (including unverified bars)\n", hits["words"], counted["words"]
        for (v = 1; v <= last_sung; v++) if (occupied[v] || added[v]) {
            changed = occupied[v] - correct[v] - absent[v]
            printf "  w%d lyric cells: %d of %d exact, %d changed, %d missing, %d extra\n", v, correct[v], occupied[v], changed, absent[v], added[v]
        }
    }
    if (counted["marks"]) {
        print "marks ", strip["marks"]
        print "rhythm", strip["rhythm"]
        if (counted["words"]) print "words ", strip["words"]
    }
    printf "by bar "
    for (i = 1; i <= total; i++) printf "%s", result[i]
    print ""
    printf "bars %d/%d, header %s, stanza lines %d/%d\n", exact, total, pending ? "unverified" : (same ? "exact" : "differs"), matched, stanzas_total
    if (status) exit status
    exit !(same && exact+0 == bars[1] && bars[1] == bars[2] && matched+0 == lines[1]+0 && lines[1]+0 == lines[2]+0)
}' "${reports[@]}" \
   file=1 original=1 "$tmp/first.angka" original=0 "$key" \
   file=2 original=1 "$tmp/second.angka" original=0 "$readback"
