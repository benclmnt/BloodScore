#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare two readings or score a frozen draft against a printed fixture.
set -euo pipefail
if (( $# < 2 )); then
    echo 'usage: proof.sh first.angka second.angka [uncertain-bar ...]' >&2
    exit 2
fi
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# Normalize optional spaces and lyric checkpoints through the checked writer.
"$bin" -o "$tmp/key.angka" "$1"
"$bin" -o "$tmp/read.angka" "$2"
shift 2
for n in "$@"; do
    [[ "$n" =~ ^[1-9][0-9]*$ ]] || { echo "bad bar number: $n" >&2; exit 2; }
done
awk -v uncertain="$*" '
function compare(label, a, b) {
    if (a "" != b "") printf "  %s  <%s> vs <%s>\n", label, a, b
}
function notation(bar,    a,b,n,m,j) {
    # The checked writer separates beats with spaces even for nested groups.
    n = split(notes[1,bar], a, " ")
    m = split(notes[2,bar], b, " ")
    compare("start", a[1], b[1])
    for (j = 2; j < n || j < m; j++)
        compare("beat " (j-1), j < n ? a[j] : "", j < m ? b[j] : "")
    compare("end", a[n], b[m])
}
BEGIN {
    n = split(uncertain, list, " ")
    for (i = 1; i <= n; i++) unsure[list[i]] = 1
}
FNR == 1 { file++ }
/^Refrein$/ { refrain = $0; next }
/^[|]/ {
    b = ++bars[file]
    notes[file,b] = refrain $0
    refrain = ""
    next
}
/^w[0-9]+:/ {
    verse = substr($1, 2) + 0
    if (verse > verses[b]) verses[b] = verse
    row[file,b,verse] = substr($0, length($1) + 2)
    next
}
/^V / { stanzas[file,++lines[file]] = $0; next }
NF { header[file] = header[file] $0 "\n" }
END {
    for (i in unsure) if (i > bars[1]) { print "unknown bar", i; exit 2 }
    for (i = 1; i <= bars[1]; i++) {
        if (i in unsure) print "bar", i, "unverified"
        else if (i > bars[2]) print "bar", i, "missing"
        else {
            music = notes[1,i] != notes[2,i]
            lyrics = 0
            for (j = 1; j <= verses[i]; j++) if (row[1,i,j] "" != row[2,i,j] "") lyrics = 1
            if (!music && !lyrics) { exact++; continue }
            print "bar", i, "differs in" (music ? " notation" : "") (lyrics ? " lyrics" : "")
            if (music) notation(i)
            for (j = 1; j <= verses[i]; j++) compare("verse " j, row[1,i,j], row[2,i,j])
        }
    }
    if (bars[2] > bars[1]) print bars[2]-bars[1], "extra bars"
    for (i = 1; i <= lines[1]; i++) {
        if (stanzas[1,i] == stanzas[2,i]) matched++
        else print "stanza line", i, "differs"
    }
    if (lines[2] > lines[1]) print lines[2]-lines[1], "extra stanza lines"
    same = header[1] == header[2]
    printf "bars %d/%d, header %s, stanza lines %d/%d\n", exact, bars[1], same ? "exact" : "differs", matched, lines[1]
    exit !(same && exact+0 == bars[1] && bars[1] == bars[2] && matched+0 == lines[1]+0 && lines[1]+0 == lines[2]+0)
}' "$tmp/key.angka" "$tmp/read.angka"
