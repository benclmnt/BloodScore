#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Produce eight different original exercises. Give only photos/ to the
# reader. Keep keys/ closed until both readings have been written down.
set -euo pipefail
export LC_ALL=C
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
beats=${3-4}
if [[ $# -lt 2 || $# -gt 3 || ! $2 =~ ^[1-9][0-9]{0,8}$ || ! $beats =~ ^[34]$ ]]; then
    echo "usage: camera.sh NEW-DIRECTORY SEED [3|4] (seed has 1 to 9 digits)" >&2
    exit 2
fi
mkdir "$1"
out="$(cd "$1" && pwd)"
mkdir "$out"/{photos,retakes,keys,print}
cd "$root"
blood build angkacamera.main -o "$out/angkacamera"

# Use a fixed integer generator instead of awk rand(), which varies by
# host. Count attacks after joining the bars. A tie across a barline
# takes a slot at its start and leaves the next bar's first column blank.
exercise() {
    awk -v seed="$1" -v meter="$2" -v beats="$beats" '
    function pick(values,   n,a) {
        seed = (16807 * seed) % 2147483647
        n = split(values,a," ")
        return a[1 + seed % n]
    }
    function d() { return pick("1 2 3 4 5 6 7 1^ 2^ 6_ 7_ 4/ 7\\") }
    # One sung attack, sometimes off the beat. A rest in the other
    # half of the beat takes no lyric slot in either verse.
    function single(    a,k) {
        a=d()
        k=pick("1 2 3")
        if (k==1) return "[0" a "]"
        if (k==2) return "[" a "0]"
        return a
    }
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
    function two_syllables() { return pick("Pa-gi Sa-tu Da-un Bu-mi") }
    function verse(n,    row,word) {
        if (n==0) return ""
        if (n==1) return pick("Di Ke Dan Pun")
        row=two_syllables()
        n-=2
        while (n>0) {
            word=(n==1 ? pick("pun la na ku _") : pick("bi-ru te-rang se-juk du-a dan~ku _"))
            row=row " " word
            n-=(index(word,"-") ? 2 : 1)
        }
        return row
    }
    # Split one verse at the pickup. At a tie, the next bar starts
    # with a blank column in every verse. Vary what follows that
    # column independently, including a hold on the first new attack.
    function lyrics(v,n,    start,end,kind,word,row) {
        start=carry[v]
        carry[v]=""
        if (start!="") n-=split(start,word," ")
        if ((i==1 && v==pickupVerse) || tied!="") {
            kind=(i==1 ? "join" : pick("join extend hold skip"))
            if (kind=="join" || kind=="extend") {
                split(two_syllables(),word,"-")
                end=word[1] "-"
                carry[v]=(kind=="extend" ? "_ " : "") word[2]
            } else {
                end=pick("ku pun la na")
                carry[v]=(kind=="hold" ? "_" : "*")
            }
            n--
        }
        row=start " " verse(n) " " end
        gsub(/^ +| +$/,"",row)
        gsub(/ +/," ",row)
        return row
    }
    BEGIN {
        print "do = " pick("g d bes es fis f")
        print meter
        print "Nomor " pick("12 21 32 43 56 67 72 89")
        print "Judul " pick("Senja Pagi Petang") " " pick("Cerah Baru")
        print "Kredit " pick("Syair Lagu") " dan " pick("nada angka")
        print ""
        pickup=pick("1 2")
        pickupVerse=pick("1 2")
        verseTie=pick("2 3")
        refrainTie=pick("5 6")
        for (i=1; i<=8; i++) {
            if (i==5) print "Refrein"
            incoming=tied
            tied=""
            if (i==1) line=(pickup==1 ? d() : pair())
            else if (i==8) {
                closing=beats-pickup
                line=(closing==1 ? single() : pair())
                if (closing==3) line=line " " d()
            } else if (i==verseTie || i==refrainTie) {
                tied=d()
                first=pair()
                if (beats==4) first=first " " d()
                line=first " " tied "~"
            } else if (incoming!="") {
                # Leave at least two attacks after the tie for a
                # divided word with a hold before its second syllable.
                first=(beats==3 ? single() : d())
                line=incoming " " first " " (beats==3 ? single() : pair())
            } else {
                first=(beats==3 ? single() : pair())
                line=first " " pair()
            }
            # Attach a breath to the last note or rest, before a closing
            # bracket or continuation dot.
            if (tied=="" && pick("1 2 3")==1) sub(/(]| [.])?$/, "\047&", line)
            print (i==5 ? "|: " : "| ") line (i==7 ? " :|" : " |")
            attacks=gsub(/[1-7]/,"",line)
            attacks-=gsub(/~/,"",line)
            attacks+=(tied!="")-(incoming!="")
            print "w1: " lyrics(1,attacks)
            if (i<5) print "w2: " lyrics(2,attacks)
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
        meter="$beats ketuk"
        if [[ $style == jianpu ]]; then meter="$beats/4"; fi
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
