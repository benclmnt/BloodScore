#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Check presentation order, line limits, slide size and output safety.
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
pagi="$root/pkg/angka/tests/pagi.angka"
senja="$root/pkg/angka/tests/senja.angka"

"$bin" --hymn words --order '1 R 2 R' -o words.png "$pagi"
file words-1.png | grep -q '1920 x 1080'
cmp words-2.png words-4.png
test ! -e words-5.png
# The printed refrain ends at Fine. Repeating it after each verse must
# include the pickup and stop before either aligned verse begins.
"$bin" --hymn words --order 'R 1 R 2 R 3 R' -o return.pdf "$root/pkg/angka/tests/kembali.angka"
pdftotext -layout return.pdf return.txt
awk 'BEGIN { RS="\f" }
    {
        gsub(/[[:space:]]+/, " ")
        sub(/^ /, "")
        sub(/ $/, "")
        print
    }' return.txt > pages
refrain='3. Pujilah Selalu · Refrein Latihan vokal Pujilah Tuhan selalu hati berseru'
cat > expected <<EOF
$refrain
3. Pujilah Selalu · Bait 1 Latihan vokal Pagi hingga malam tiba kasihNya tak putus
$refrain
3. Pujilah Selalu · Bait 2 Latihan vokal Dalam suka dan dukaku Tuhan menjagaku
$refrain
3. Pujilah Selalu · Bait 3 Latihan vokal Sampai akhir hidupku Ia tetap setia
$refrain
EOF
diff -u expected pages
"$bin" --hymn words --order '2' --lines 1 -o split.png "$pagi"
test -s split-2.png
test ! -e split-3.png
"$bin" --hymn slides --order '2 1' --font-size 32 -o verses.pdf "$senja"
pdfinfo verses.pdf > info
grep -Eq '^Pages: +2$' info
grep -Eq '^Page size: +1152 x 648 pts' info
"$bin" --hymn slides --order '1 R' -o numbered.png "$pagi"
test -s numbered-1.png
test -s numbered-2.png
# Same words, attacks and hyphen. Only a numbered slide shows
# whether the second word shares the first or the second note.
printf 'do = c\n4 ketuk\n| 1 2 3 4 |\nw1: Kau~dan a-ku pun\n' > first.angka
printf 'do = c\n4 ketuk\n| 1 2 3 4 |\nw1: Kau dan~a-ku pun\n' > second.angka
for layout in words slides; do
    for n in first second; do
        "$bin" --hymn "$layout" -o "$layout-$n.png" "$n.angka"
        test -s "$layout-$n-1.png"
    done
done
cmp words-first-1.png words-second-1.png
if cmp -s slides-first-1.png slides-second-1.png; then exit 1; fi
"$bin" --hymn sheet -o words.pdf "$pagi"
"$bin" --hymn hymnal -o stanzas.pdf "$senja"
"$bin" --hymn aligned -o aligned.pdf "$senja"
for f in words stanzas aligned; do pdfinfo "$f.pdf" > info; grep -Eq '^Pages: +1$' info; done
# Plain proofs and both hymn layouts must show both ends of a long
# attribution. Soft breaks within a heading never enter the source.
sed -e 's/^Judul .*/Judul Senja di tepi danau sambil memandang langit merah setelah hujan turun di pegunungan/' \
    -e '/^Judul /a\
Kredit Syair dan lagu oleh kelompok pemuda dan pemudi, dengan iringan gitar dan piano. Terjemahan oleh panitia kegiatan sekolah tahun 2014. Buku Biru 123
' "$senja" > credits.angka
"$bin" -o credits.mscz credits.angka
"$bin" -o reopened.angka credits.mscz
cmp credits.angka reopened.angka
"$bin" -o proof.pdf credits.angka
"$bin" -o native.pdf credits.mscz
for layout in aligned hymnal; do
    "$bin" --hymn "$layout" -o "$layout.pdf" credits.angka
done
for f in proof native aligned hymnal; do
    pdftotext -layout "$f.pdf" "$f.txt"
    grep -q 'Senja di' "$f.txt"
    grep -q 'pegunungan' "$f.txt"
    grep -q 'Syair dan' "$f.txt"
    grep -q 'Biru 123' "$f.txt"
done
# A stanza longer than the page width must continue on another line.
{
    head -4 "$senja"
    for _ in {1..8}; do tail -12 "$senja"; done
} > long.angka
"$bin" --hymn hymnal -o long.pdf long.angka
pdftotext -layout long.pdf long.txt
test "$(grep -o 'Bulan' long.txt | wc -l)" -eq 8
"$bin" --hymn slides --lines 1 --order 1 -o long-slides.pdf long.angka
pdfinfo long-slides.pdf > info
test "$(awk '/^Pages:/ {print $2}' info)" -gt 1
cp words.pdf keep.pdf
# Only a refrain-first D.C. al Fine is replaced by the slide order.
# Other returns need all of their printed signs, even across slides.
cat > coda.angka <<'EOF'
do = c
2 ketuk
Segno: Awal
| 1 2 |
w1: Pa-gi
To Coda: Lanjut
| 3 4 |
w1: Da-un
D.S. al Coda: Kembali
Coda: Akhir
| 5 6 |
w1: bi-ru
EOF
sed -e 's/To Coda: Lanjut/Fine: Tamat/' -e 's/D.S. al Coda/D.S. al Fine/' -e '/^Coda:/,$d' coda.angka > fine.angka
for src in coda fine; do
    "$bin" --hymn slides --lines 1 -o "$src.pdf" "$src.angka"
    pdftotext -layout "$src.pdf" "$src.txt"
    grep -q Awal "$src.txt"
    grep -q Kembali "$src.txt"
done
grep -q Lanjut coda.txt
grep -q Akhir coda.txt
grep -q Tamat fine.txt
sed '/^| 3 4 |/i\
Refrein
' coda.angka > cut.angka
if "$bin" --hymn slides -o keep.pdf cut.angka 2>diagnostic; then exit 1; fi
grep -q 'crosses into Refrein.*--hymn hymnal' diagnostic
cmp words.pdf keep.pdf
# Move the opening repeat of Cahaya Pagi back one bar. The closing
# repeat on the refrain slide would now point at the wrong syllable.
sed 's/^|: /| /;s/^| 3 /|: 3 /' "$pagi" > repeat.angka
for order in 1 R '1 R'; do
    if "$bin" --hymn slides --order "$order" -o keep.pdf repeat.angka 2>diagnostic; then exit 1; fi
    grep -q 'repeat crosses into Refrein.*--hymn hymnal' diagnostic
    cmp words.pdf keep.pdf
done
"$bin" --hymn hymnal -o repeat.pdf repeat.angka
"$bin" --hymn words --order '1 R' -o words-only.pdf repeat.angka
for layout in aligned slides; do
    if "$bin" --hymn "$layout" -o keep.pdf "$pagi" 2>diagnostic; then exit 1; fi
    grep -q 'align' diagnostic
    cmp words.pdf keep.pdf
done
if "$bin" --hymn words --order '1 R 3' -o keep.pdf "$pagi" 2>diagnostic; then exit 1; fi
grep -q 'unknown verse' diagnostic
cmp words.pdf keep.pdf
if "$bin" --hymn slides -o song.mscz "$senja" 2>diagnostic; then exit 1; fi
test ! -e song.mscz

# A word or extender crossing the cut is valid on a complete page.
# Neither half can be projected independently. Verse 2 still can.
printf 'do = c\n2/4\n| 1 2 |\nw1: Ya pa-\nw2: Ha-ri\nRefrein\n| 3 4 |\nw1: gi ini\n' > split.angka
sed 's/pa-/la/;s/gi ini/_ ini/' split.angka > held.angka
cp words-1.png keep-1.png
for src in split held; do
    "$bin" --lyrics-check "$src.angka" > chart
    "$bin" --hymn aligned -o "$src.pdf" "$src.angka"
    "$bin" --hymn slides --order 2 -o "$src-verse.pdf" "$src.angka"
    for layout in words sheet slides; do
        if "$bin" --hymn "$layout" --order '2 R' -o keep.pdf "$src.angka" 2>diagnostic; then exit 1; fi
        grep -q 'crosses into Refrein' diagnostic
        cmp words.pdf keep.pdf
        if "$bin" --hymn "$layout" --order 1 -o keep.png "$src.angka" 2>diagnostic; then exit 1; fi
        grep -q 'crosses into Refrein' diagnostic
        cmp words-1.png keep-1.png
    done
done
sed 's/Ha-ri/Ha-ri-/' split.angka > unfinished.angka
if "$bin" --hymn hymnal -o keep.pdf unfinished.angka 2>diagnostic; then exit 1; fi
grep -q 'bar 1, verse 2.*unfinished word' diagnostic
cmp words.pdf keep.pdf
# Two stacked credits start at the key and meter, before the section
# label. On a music slide the section name is already in the title.
for layout in aligned hymnal slides; do
    "$bin" --hymn "$layout" -o heading.pdf "$root/pkg/angka/tests/pulang.angka"
    pdftotext -f 1 -l 1 -layout heading.pdf heading.txt
    grep -Eq 'do = f +4 ketuk +Syair dan lagu untuk latihan' heading.txt
    test "$(grep -c 'Aransemen untuk paduan suara' heading.txt)" -eq 1
    if [[ $layout != slides ]]; then
        awk '/Jalan Pulang/ { title=NR }
             /do = f/ { key=NR }
             /Aransemen/ { author=NR }
             /Refrein/ { label=NR }
             END { exit !(title && title < key && key < author && author < label) }' heading.txt
    fi
done
echo 'hymn exports passed'
