#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Produce eight different original exercises. Give only photos/ to the
# reader. Keep keys/ closed until both readings have been written down.
set -euo pipefail
export LC_ALL=C
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
if [[ $# != 2 || ! $2 =~ ^[1-9][0-9]{0,8}$ ]]; then
    echo "usage: camera.sh NEW-DIRECTORY SEED (1 to 9 digits)" >&2
    exit 2
fi
mkdir "$1"
out="$(cd "$1" && pwd)"
mkdir "$out"/{photos,retakes,keys,print}
cd "$root"
blood build angkacamera.main -o "$out/angkacamera"

# Use a fixed integer generator instead of awk rand(), which varies by
# host. Combine two independent half-bars. Count sung notes from the
# finished music so that rests, dots and ties can vary freely.
exercise() {
    awk -v seed="$1" -v meter="$2" '
    function pick(values,   n,a) {
        seed = (16807 * seed) % 2147483647
        n = split(values,a," ")
        return a[1 + seed % n]
    }
    function d() { return pick("1 2 3 4 5 6 7 1^ 2^ 6_ 7_ 4/ 7\\") }
    function pair(    a,b,c,e,k) {
        a=d(); b=d(); c=d(); e=d()
        k=pick("1 2 3 4 5 6 7 8 9 10")
        if (k==1) return a " ."
        if (k==2) return "0 " a
        if (k==3) return a " [." b "]"
        if (k==4) return "(" a " " b ")"
        if (k==5) return "[" a "~" a "] " b
        if (k==6) return "[" a b "] [." c "]"
        if (k==7) return "[" a "[" b c "]] 0"
        if (k==8) return "[[" a b "][." c "]] " e
        if (k==9) return "[" a b "] [" c e "]"
        return a " [" b c "]"
    }
    function verse(line,    n,row,word) {
        n=gsub(/[1-7]/,"",line)
        n-=gsub(/~/,"",line)
        row=pick("Pa-gi Sa-tu Da-un Bu-mi")
        n-=2
        while (n>0) {
            word=(n==1 ? pick("pun la na ku _") : pick("bi-ru te-rang se-juk du-a dan~ku _"))
            row=row " " word
            n-=(index(word,"-") ? 2 : 1)
        }
        return row
    }
    BEGIN {
        print "do = " pick("g d bes es fis f")
        print meter
        print "Nomor " pick("12 21 32 43 56 67 72 89")
        print "Judul " pick("Senja Pagi Petang") " " pick("Cerah Baru")
        print "Kredit " pick("Syair Lagu") " dan " pick("nada angka")
        print ""
        for (i=1; i<=8; i++) {
            if (i==5) print "Refrein"
            first=pair()
            line=first " " pair()
            # Attach a breath to the last note or rest, before a closing
            # bracket or continuation dot.
            if (pick("1 2 3 4")==1) sub(/(]| [.])?$/, "\047&", line)
            print (i==5 ? "|: " : "| ") line (i==8 ? " :|" : " |")
            print "w1: " verse(line)
            if (i<5) print "w2: " verse(line)
        }
        print "\nV 3. " pick("Air Utara Awan") " " pick("senja pagi malam")
        print "V    " pick("Langit Laut Bukit") " " pick("biru hijau luas")
    }'
}

n=0
for condition in clean glare curved small; do
    case "$condition" in
        clean)  face=Edwin     size=11 dpi=350 ;;
        glare)  face=FreeSans  size=10 dpi=290 ;;
        curved) face=FreeSerif size=11 dpi=260 ;;
        small)  face=Edwin     size=9  dpi=155 ;;
    esac
    for style in angka jianpu; do
        n=$((n+1))
        name="$style-$condition"
        base="$out/print/$name"
        key="$out/keys/$name.angka"
        meter="4 ketuk"
        if [[ $style == jianpu ]]; then meter="4/4"; fi
        exercise "$(($2+n))" "$meter" > "$key"
        "$bin" -o "$base.mscz" "$key"
        "$bin" -o "$base.angka" "$base.mscz"
        cmp "$key" "$base.angka"
        "$bin" -o "$base.mscx" "$key"
        sed -E "s/bloodscoreNumbered=\"angka\"/bloodscoreNumbered=\"$style\"/;
            s/(<lyrics(Odd|Even)FontFace>)Edwin/\\1$face/;
            s/(<lyrics(Odd|Even)FontSize>)10/\\1$size/" "$base.mscx" > "$base-print.mscx"
        grep -q "bloodscoreNumbered=\"$style\"" "$base-print.mscx"
        for row in Odd Even; do
            grep -q "<lyrics${row}FontFace>$face<" "$base-print.mscx"
            grep -q "<lyrics${row}FontSize>$size<" "$base-print.mscx"
        done
        # Jianpu is a display choice. Check the digits, octave dots,
        # accidentals and lyric slots again on the actual print input.
        "$bin" --lyrics-check "$key" > "$base.chart"
        "$bin" --lyrics-check "$base-print.mscx" > "$base-print.chart"
        cmp "$base.chart" "$base-print.chart"
        "$bin" -o "$base.pdf" "$base-print.mscx"
        "$bin" -T 56 -r "$dpi" -o "$base.png" "$base-print.mscx"
        test ! -e "$base-2.png"
        "$out/angkacamera" "$condition" "$base-1.png" > "$out/photos/$name.jpg"
        if [[ $condition == glare ]]; then
            "$out/angkacamera" retake "$base-1.png" > "$out/retakes/$name.jpg"
        fi
    done
done
