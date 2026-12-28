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
mkdir "$out"/{photos,keys,print}
cd "$root"
blood build angkacamera.main -o "$out/angkacamera"

# Use a fixed integer generator instead of awk rand(), which varies by
# host. Each rhythmic pattern has five attacks, even across a tie.
exercise() {
    awk -v seed="$1" -v meter="$2" '
    function pick(values,   n,a) {
        seed = (16807 * seed) % 2147483647
        n = split(values,a," ")
        return a[1 + seed % n]
    }
    function d() { return pick("1 2 3 4 5 6 7 1^ 2^ 6_ 7_ 4/ 7\\") }
    function verse() {
        return pick("Pa-gi Sa-tu Da-un Bu-mi") " " pick("bi-ru te-rang se-juk du-a") " " pick("pun la na ku _")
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
            a=d(); b=d(); c=d(); e=d(); f=d()
            k=pick("1 2 3 4 5 6")
            if (k==1) line="[" a b "] [." c "] " e " " f
            if (k==2) line=a " [." b "] [" c e "] " f
            if (k==3) line="[" a "[" b c "]] " e " " f " ."
            if (k==4) line="(" a " " b ") 0 [" c "[" e f "]]"
            if (k==5) line="[[" a b "][." c "]] " e " . " f
            if (k==6) line="[" a "~" a "] [" b c "] " e " " f
            print (i==5 ? "|: " : "| ") line (i==8 ? " :|" : " |")
            print "w1: " verse()
            if (i<5) print "w2: " verse()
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
    done
done
