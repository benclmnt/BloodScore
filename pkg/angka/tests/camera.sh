#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Produce eight different original exercises. Give only photos/ to the
# reader. Keep keys/ closed until both readings have been written down.
set -euo pipefail
export LC_ALL=C
root="$(cd "$(dirname "$0")/../../.." && pwd)"
bin="${BSCORE:-$root/app/bscore/bscore}"
sheet=
source_format=png
if [[ ${1:-} == --sheet || ${1:-} == --pdf-sheet ]]; then
    if [[ $1 == --pdf-sheet ]]; then source_format=pdf; fi
    sheet=--sheet
    shift
fi
drafts=
# Freeze the original mixed deck for replay. The varied deck also
# samples the single-difficulty exercises without naming them.
deck=()
decks='mixed|varied'
ones='high-one|low-one'
sections="split|$ones"
pairs='low-pairs|high-fours'
triple="$sections|$pairs"
extra_four='sparse-stops|joins'
singles="pickup|$triple|$extra_four|short-lines"
deck_profiles='2|3|4|sustain|hymnal|melisma|parallel|arcs|fine|phrases|coda|octaves'
deck_four='echoes|endings|elisions|punctuation'
profiles="$deck_profiles|unison|strokes|refrain|syncopation|fermatas|two-slurs|short-rests|$deck_four"
four_attacks="$deck_four|$pairs|$extra_four"
rhythms='syncopation|short-rests|short-lines'
if [[ $# == 3 && $2 == --readings ]]; then
    drafts="$(cd "$3" && pwd)"
elif [[ $# -lt 2 || $# -gt 3 || ! $2 =~ ^[1-9][0-9]{0,8}$ || ! ${3-4} =~ ^($decks|$profiles|$singles)$ ]]; then
    echo "usage: camera.sh [--sheet|--pdf-sheet] NEW-DIRECTORY SEED [$decks|$profiles|$singles] (seed has 1 to 9 digits)" >&2
    echo "       camera.sh [--sheet|--pdf-sheet] NEW-DIRECTORY --readings DRAFT-DIRECTORY" >&2
    exit 2
elif [[ ${3-4} =~ ^($decks)$ ]]; then
    # Draw without replacement. A clean sheet must not give away the
    # rhythm, repeat boundaries or verse count of a harder sheet.
    # Shuffle independently so the single-profile seeds stay reproducible.
    if [[ $3 == varied ]]; then deck_profiles=$profiles; fi
    IFS='|' read -r -a deck <<< "$deck_profiles"
    state=$2
    for ((i=${#deck[@]}-1; i>0; i--)); do
        state=$((16807 * state % 2147483647))
        j=$((state % (i+1)))
        swap=${deck[i]}
        deck[i]=${deck[j]}
        deck[j]=$swap
    done
fi
mkdir "$1"
out="$(cd "$1" && pwd)"
mkdir "$out"/{photos,retakes,print}
if [[ -z $drafts ]]; then mkdir "$out/keys"; fi
cd "$root"
blood build --frozen angkacamera.main -o "$out/angkacamera"
# The image package ships with Blood. Its JPEG rounding and the PDF
# rasterizer can both change between releases.
blood --version > "$out/versions.txt"
if [[ $source_format == pdf ]]; then
    pdftoppm -v 2>&1 | sed -n '1p' >> "$out/versions.txt"
fi

# Use a fixed integer generator instead of awk rand(), which varies by
# host. Count attacks after joining the bars. A tie across a barline
# takes a slot at its start and leaves the next bar's first column blank.
exercise() {
    awk -v seed="$1" -v meter="$2" -v beats="$beats" -v profile="$profile" \
        -v four="^($four_attacks)$" -v divided="^($sections)$" -v ones="^($ones)$" -v pairs="^($pairs)$" \
        -v four_slots="^(unison|strokes|fermatas|$rhythms)$" '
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
        if ((i==1 && v==pickupVerse) || (tied!="" && profile!="sustain")) {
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
    # Vary both repeat boundaries independently of breaths and keep
    # each word inside one two-beat bar.
    function repeats(    start,stop,j,a,b,k,row) {
        row=d()
        # Both ends have one syllable. Vary them independently: the
        # pickup need not supply the time missing from the last bar.
        if (profile=="pickup") {
            k=pick("1 2 3 4")
            if (k<=2) row="[" row ":]"
            if (k==3) row="[[0" row "]:]"
        }
        # The opening dots can fall on either side of Refrein.
        # Do not let the system boundary give away the destination.
        start=pick(profile=="refrain" ? "2 3 4 5 6" : "2 3 4")
        stop=pick(start>=5 ? "6 7" : "5 6 7")
        for (j=1; j<=8; j++) {
            if (profile=="refrain" && j==5) print "Refrein"
            if (j==8) {
                row=d() "@"
                if (profile=="pickup") {
                    k=pick("1 2 3 4")
                    if (k==1) row=row " [.:]"
                    if (k==2) row="0 [" row ":]"
                    if (k==3) row="[" row ":]"
                }
            }
            else if (j>1) {
                k=pick("1 2 3 4")
                if (k==4) { a=single(); b=single() }
                else { a=d(); b=d() }
                if (k==1) row=a " [." b "]"
                else if (k==2) row="[" a b "] 0"
                else row=a " " b
            }
            if (j<8 && pick("1 2 3")==1) sub(/[]:]*$/, "\047&", row)
            print (j==start ? "|: " : "| ") row (j==stop ? " :|" : " |")
            print "w1: " verse(j==1 || j==8 ? 1 : 2)
            if (profile!="refrain" && j==4) print "Break"
        }
    }
    # A 3/4 measure shared between the last line of one section and
    # the pickup to the next. The outer bars are independent. Every
    # split fits the same words, so the chart cannot supply the rhythm.
    function sections(    first,j,lead,k,row,a,b,c,n,marked,choices) {
        first=pick("1 5")
        if (profile~ones) marked=(profile=="high-one" ? "1^" : "1_")
        choices=(marked!="" ? "1 2" : "1 2 3")
        lead=pick(choices)
        for (j=1; j<=8; j++) {
            if (j==first) print "Refrein"
            a=d(); b=d(); c=d()
            k=(j==4 || j==5 ? lead : pick(choices))
            # Compare isolated 1s with both a quarter and a beamed
            # eighth at the same octave. Neither the words nor the
            # number of attacks gives away the length of a short bar.
            if (marked!="") {
                c=pick("1 " marked " " marked)
                if (j==1 || j==5) {
                    row=(k==1 ? "[" c ":]" : c)
                    n=1
                } else if (j==4 || j==8) {
                    row=a " " (k==1 ? b " [" c ":]" : "[" b c "]")
                    n=3
                } else {
                    row=(k==1 ? marked " [" marked a "] 1" : "1 [" a marked "] " marked)
                    n=4
                }
            } else if (j==1 || j==5) {
                row=(k==1 ? "[" a ":]" : k==2 ? a : pick("1 2")==1 ? a " [.:]" : "0 [" a ":]")
                n=1
            } else if (j==4 || j==8) {
                b=b "@"
                row=a " " (k==1 ? b " [.:]" : k==2 ? b : "[" b ":]")
                n=2
            } else {
                row=(k==1 ? a " [." b "] " c : k==2 ? "[" a b "] " c " ." : a " " b " " single())
                n=3
            }
            print "| " row " |"
            if (n==4) print "w1: " two_syllables() " " two_syllables()
            else if (n==3) print "w1: " two_syllables() " " pick("pun la na ku")
            else print "w1: " verse(n)
            if (first==1 && j==4) print "Fine: " pick("Tamat Akhir")
            if (first==1 && j==8) print "D.C. al Fine: " pick("Refrain Kembali")
        }
    }
    # Compare each end of a shared line with an unlined copy. A
    # rising stroke on 4 can disappear into the diagonal of the digit.
    # Vary the dot independently so line height cannot settle pitch.
    function pair_digit(x,    a) {
        if (profile!="high-fours") return pick(x " " x "_")
        a=pick("4 4/ 4\\")
        return pick(a " " a "^")
    }
    function marked_pair(    x,y,pair,left,right,k) {
        if (profile=="low-pairs") {
            x=pick("6 7"); y=pick("1 6 7")
            if (pick("1 2")==1) { k=x; x=y; y=k }
        }
        left=pair_digit(x); right=pair_digit(y)
        pair="[" pair_digit(x)
        pair=pair pair_digit(y) "]"
        k=pick("1 2 3")
        if (k==1) return pair " " left " " right
        if (k==2) return left " " pair " " right
        return left " " right " " pair
    }
    function ending(    mark) {
        if (profile=="endings") return pick(", .")
        if (profile!="sparse-stops") return pick(", . ! ?")
        # A speck on the baseline could be a period or just paper.
        mark=pick(", . -")
        return mark=="-" ? "" : mark
    }
    # Almost identical rows. Read the differing syllable even when
    # both verses have the same joins and punctuation. The refrain
    # prints just one of the two alternatives. A zero can shift the
    # written position without moving the syllable to another beat.
    function echo_bar(j,    k,v,stop,row,a,b,c,e) {
        if (profile~pairs) row=marked_pair()
        else {
            a=d(); b=d(); c=d(); e=d()
            k=pick("1 2 3 4")
            if (k==1) row="[0" a "] " b " " c " " e
            if (k==2) row=a " [0" b "] " c " " e
            if (k==3) row=a " [" b "0] " c " " e
            if (k==4) row=a " " b " " c " [" e "0]"
        }
        if (pick("1 2")==1) sub(/]*$/, "\047&", row)
        print "| " row " |"
        k=pick(indices)
        v=pick("0 1")
        # In endings, compare the same final syllable on two baselines.
        # A comma and a period fit the same space. Either can repeat.
        stop=ending()
        print "w1: " phrases[k+v] stop
        if (j<=4 && (profile=="endings" || profile=="sparse-stops")) stop=ending()
        if (j<=4) print "w2: " phrases[k+1-v] stop
    }
    # Identical vocal syllables in both rows. Only the three printed
    # gaps vary, independently even when the baselines are close.
    function joins(    row,i) {
        row="La"
        for (i=1; i<=3; i++) row=row (pick("1 2")==1 ? "-" : " ") "la"
        return row
    }
    # Four attacks. Compare almost identical verses, vary which two
    # words share a note, or vary written stops independently of breaths.
    function four_attacks(    j,a,b,c,e,k,row,v,t,n,words,count,syllables,p,stops,echoes) {
        stops=(profile=="punctuation")
        echoes=(!stops && profile!="elisions" && profile!="joins")
        if (echoes) n=split("A-wan la-lu|A-ngin la-lu|Bu-lan te-rang|Ja-lan te-rang|" \
            "Bu-mi da-mai|Ka-mi da-mai|Ha-ri i-ni|Ha-ti i-ni|" \
            "Ku ber-nya-nyi|Kau ber-nya-nyi|Di ta-man-ku|Di ta-nah-ku",phrases,/[|]/)
        else if (stops) n=split("Pa-gi ti-ba|T\047lah ke-ma-ri|T\047lah ku-li-hat|Ku-de-ngar pun|" \
            "A-wan la-lu|T\047lah ber-si-nar|S\047la-lu ri-ang|Di si-ni pun|" \
            "A-ngin la-lu|S\047la-lu da-tang|Bu-nga me-kar|Da-un ja-tuh",phrases,/[|]/)
        else if (profile=="elisions") n=split("Di pa-gi i-ni|Di ta-man i-ni|Ku li-hat a-wan|Ku de-ngar ki-cau|" \
            "Bu-rung pun tu-run|Da-un pun ja-tuh|A-wan pun la-lu|Pa-gi pun ti-ba|" \
            "Ku dan kau ri-ang|Kau dan a-ku pun|Di si-ni ku pun|Ku sam-but pa-gi",phrases,/[|]/)
        indices=" "
        for (j=1; j<=n; j+=(echoes ? 2 : 1)) indices=indices j " "
        for (j=1; j<=8; j++) {
            if (j==3 || j==7) print "Break"
            if (j==5) print "Refrein"
            if (echoes) { echo_bar(j); continue }
            a=d(); b=d(); c=d(); e=d()
            k=pick("1 2 3")
            if (k==1) row=a " " b " " c " " e
            if (k==2) row="[" a b "] " c " . " e
            if (k==3) row=a " " b " . [" c e "]"
            if (stops && pick("1 2")==1) sub(/]*$/, "\047&", row)
            print "| " row " |"
            for (v=1; v<=(j<=4 ? 2 : 1); v++) {
                if (profile=="joins") {
                    print "w" v ": " joins()
                    continue
                }
                words=phrase()
                if (stops) {
                    print "w" v ": " words pick(", . ! ?")
                    continue
                }
                count=split(words,t," ")
                if (split(words,syllables,/[- ]/)!=5) exit 1
                k=pick(count==3 ? "1 2" : "1 2 3")
                row=t[1]
                for (p=1; p<count; p++) row=row (p==k ? "~" : " ") t[p+1]
                print "w" v ": " row
            }
        }
    }
    # One tie takes the whole next bar. The other leaves room
    # for a new syllable after two beats.
    function sustain(    a,b,k) {
        a=d(); b=d()
        if (i==8) return a (pickup==1 ? " . ." : " .")
        if (i==verseTie || i==refrainTie) {
            tied=a
            return pair() " " tied "~ ."
        }
        if (incoming!="") {
            if (i==longTie+1) return incoming " . . ."
            return incoming " . " pair()
        }
        if (i>=5) return "0 0 0 0"
        k=pick("1 2 3")
        if (k==1) return a " . . [." b "]"
        if (k==2) return a " . . " b
        return b " " a " . ."
    }
    # Draw original lines without replacement so that
    # similar openings and endings must be read separately on each page.
    function phrase(    j) {
        j=pick(indices)
        sub(" " j " ", " ", indices)
        return phrases[j]
    }
    # Extend one syllable over a barline and another within a different
    # bar. In the Fine exercise the slur reaches two notes into the
    # next bar, so fit sixteen syllables to nineteen notes.
    function plan(first,counts,rows,    j,cross,inside,v) {
        for (j=first; j<first+3; j++) slots[j]=substr(counts,j-first+1,1)+0
        cross=first+pick("0 1")
        # The second verse crosses the other barline. Only the first
        # verse determines the printed slurs over the shared melody.
        for (v=1; v<=rows; v++) {
            inside=(cross==first ? first+2 : first)
            extend[v,cross]=slots[cross]
            incomingHolds[v,cross+1]=(profile=="fine" ? 2 : 1)
            extend[v,inside]=pick("1 2 3")
            cross=(cross==first ? first+1 : first)
        }
    }
    # Two disjoint pairs among five attacks. Both verses sing four
    # syllables, but they hold opposite pairs. The shared refrain
    # still prints both arcs, so its single row must choose too.
    function two_slurs(    j,a,b,shape,v) {
        for (j=1; j<=8; j++) {
            slots[j]=5
            shape=pick("1 2 3")
            a=(shape==1 ? 2 : 1)
            b=(shape==3 ? 3 : 4)
            v=pick("1 2")
            extend[v,j]=a
            extend[3-v,j]=b
        }
    }
    function held(v,j,k) {
        return k<=incomingHolds[v,j] || (k>1 && extend[v,j]==k-1)
    }
    function sung(j,    positions,k,b,m,r,row,mark,both) {
        both=(profile=="two-slurs")
        positions=" 1 2 3 4 "
        for (k=4; k<slots[j]; k++) {
            b=pick(positions)
            sub(" " b " "," ",positions)
        }
        k=0
        for (b=1; b<=4; b++) {
            m=index(positions," " b " ") ? 1 : 2
            if (b>1) row=row " "
            if (m==2) row=row "["
            for (r=1; r<=m; r++) {
                k++
                # Same-pitch slurs keep the second lyric slot. Split
                # other quarters into tied eighths without adding one.
                if (profile=="arcs" && held(1,j,k)) mark=previous
                else mark=d()
                while (both && mark==previous) mark=d()
                previous=mark
                if (profile=="fine" && j==4 && k==slots[j]) mark=mark "@"
                if (k==extend[1,j] || (both && k==extend[2,j])) mark="(" mark
                else if ((held(1,j,k) && k>=incomingHolds[1,j]) || (both && held(2,j,k))) mark=mark ")"
                else if (profile=="arcs" && m==1 && pick("1 2")==1) mark="[" mark "~" mark "]"
                row=row mark
            }
            if (m==2) row=row "]"
        }
        return row
    }
    function align(first,v,    words,t,total,n,j,k,row) {
        words=phrase() ", "
        words=words phrase()
        words=words pick(". !")
        gsub(/-/, "- ", words)
        total=split(words,t," ")
        for (j=first; j<first+4; j++) {
            row=""
            for (k=1; k<=slots[j]; k++) {
                if (v==1 && profile!="two-slurs" && held(v,j,k)) continue
                row=row " " (held(v,j,k) ? "_" : t[++n])
            }
            gsub(/- /,"-",row)
            lines[v,j]="w" v ":" row
        }
        if (n!=total) {
            print "used " n " of " total " syllables starting at bar " first > "/dev/stderr"
            exit 1
        }
    }
    # Isolate the arc: same register, rhythm and syllable count for
    # either reading. Only the curve distinguishes a new attack.
    function unison(    beat,k,row,a) {
        beat=pick("1 2 3 4")
        for (k=1; k<=4; k++) {
            a=d()
            if (k==beat) a=(pick("1 2")==1 ? "[" a "~" a "]" : "[(" a a ")]")
            row=row (k==1 ? "" : " ") a
        }
        return row
    }
    # Every reading has four sung attacks. Only the line endpoints
    # and dots say which of the three quick notes falls on a beat.
    function syncopation(    a,b,c,slow,k,quick) {
        a=d(); b=d(); c=d(); slow=d() " ."
        k=pick("1 2 3 4 5 6 7")
        if (k==1) quick="[" a b "] [." c "]"
        if (k==2) quick="[" a b "] " c
        if (k==3) quick=a " [" b c "]"
        if (k==4) quick="[" a "[." b "]] " c
        if (k==5) quick="[[" a b "].] " c
        if (k==6) quick=a " [" b "[." c "]]"
        if (k==7) quick=a " [[" b c "].]"
        return pick("1 2")==1 ? slow " " quick : quick " " slow
    }
    # The third digit immediately precedes a shared line. Trade an
    # eighth with its left neighbor without changing any lyric slot.
    # Low dots and repeated 4s on both sides vary independently.
    function short_lines(    a,b,c,next_four,e,k) {
        a=d(); e=d()
        if (pick("1 2")==1) a="0"
        else e="0"
        b=pick("6 6_ 7 7_")
        c=pick("4 4_ 4/ 4/_")
        next_four=pick("4 4_ 4/ 4/_")
        k=pick("1 2")
        return "[" a b "] " (k==1 ? "[." c "]" : c) " [" next_four e "] 0"
    }
    # Two beats each split between a note and a rest. Moving the dot
    # or reversing the order changes the silence but not the words.
    function short_rests(    at,k,a,b,shape,row) {
        at=pick("12 13 14 23 24 34")
        for (k=1; k<=4; k++) {
            if (k>1) row=row " "
            a=d()
            if (!index(at,k)) { row=row a; continue }
            b="0"
            if (pick("1 2")==1) { b=a; a="0" }
            shape=pick("1 2 3")
            if (shape==1) row=row "[" a b "]"
            if (shape==2) row=row "[[" a b "].]"
            if (shape==3) row=row "[" a "[." b "]]"
        }
        return row
    }
    # Keep four attacks whether a fermata belongs to a rest, a note,
    # both or neither. Check its dot against octave dots on the pair.
    function fermatas(    a,b,c,e,r,k) {
        a=d(); b=d(); c=d(); e=d(); r="0"
        if (pick("1 2")==1) r=r "@"
        k=pick("1 2 3 4")
        if (k==1) b=b "@"
        if (k==2) c=c "@"
        if (k==3) e=e "@"
        k=pick("1 2 3 4")
        if (k==1) return a " [" b c "] " e " " r
        if (k==2) return "[" a b "] " r " " c " " e
        if (k==3) return a " [" b r "] " c " " e
        return a " " b " " c " [" r e "]"
    }
    # A repeated digit does not inherit the previous stroke. Mix plain,
    # raised and lowered copies in the same register, with four attacks
    # per bar even when the pair shares a duration line.
    function strokes(    x,octave,a,b,c,e,k) {
        x=pick("1 2 3 4 5 6 7")
        octave=pick("- - ^ _")
        if (octave=="-") octave=""
        a=pick(x " " x "/ " x "\\") octave
        b=pick(x " " x "/ " x "\\") octave
        c=d(); e=d()
        k=pick("1 2 3 4")
        if (k==1) return a " " b " [" c e "] 0"
        if (k==2) return c " . [" a b "] " e
        if (k==3) return "[" c e "] " a " [." b "] 0"
        return c " " e " . [" a b "]"
    }
    # Compare neighboring copies of a digit with independent octave dots.
    # Six syllables lead into a two-syllable ending on each system.
    function octaves(j,    a,b,c,x,y,z,k) {
        a=d(); b=d(); c=d()
        x=pick("1 2 3 4/")
        y=pick(x " " x "^")
        z=pick(x " " x "^")
        if (j%2==0) {
            if (pick("1 2")==1) return a " . . [(" y b ")]"
            return "0 " y " [." z "] 0"
        }
        k=pick("1 2 3 4")
        if (k==1) return "[" a b "] " c " " d() " [" y z "]"
        if (k==2) return a " . [[" y z "]" b "] [" c d() "]"
        if (k==3) return a " [." b "] " c " [" d() "[" y z "]]"
        return "[" a "[" y z "]] " b " " c " " d()
    }
    function hymnal(    j,n,row,t,a,b,c,e,f,g,v,rows,aligned,breath) {
        n=split("Pa-gi me-nya-pa du-ni-a|Bu-rung ber-nya-nyi di da-han|" \
            "Em-bun me-ne-tes per-la-han|Men-ta-ri mu-lai ber-si-nar|" \
            "A-wan ber-a-rak di la-ngit|A-ngin ber-em-bus di ta-man|" \
            "Da-un me-na-ri di da-han|Su-ngai me-nga-lir per-la-han|" \
            "La-ngit bi-ru te-rang ki-ni|Bu-nga me-kar di ha-la-man|" \
            "Ma-ri ber-nya-nyi ber-sa-ma|Ma-ri me-na-ri ber-sa-ma|" \
            "Ki-ta sam-but pa-gi i-ni|Ki-ta sam-but ha-ri ba-ru", phrases, /[|]/)
        indices=" "
        for (j=1; j<=n; j++) {
            if (split(phrases[j],t,/[- ]/)!=8) {
                print "expected eight syllables in " phrases[j] > "/dev/stderr"
                exit 1
            }
            indices=indices j " "
        }
        split("1 6 4 5 5 4 4 3", slots, " ")
        aligned=(profile=="parallel" || profile=="arcs" ? 2 : 1)
        if (profile=="two-slurs") {
            aligned=2
            two_slurs()
        } else if (profile~four_slots) {
            for (j=1; j<=8; j++) slots[j]=4
        } else if (profile=="octaves") {
            split("6 2 6 2 6 2 6 2", slots, " ")
        } else if (profile=="coda") {
            # One eight-syllable phrase per system. No divided word
            # or slur may cross either end of the return path.
            split("1 7 5 5 5 5 6 3", slots, " ")
            for (j=3; j<=7; j++) extend[1,j]=pick("1 2 3 4")
        } else if (profile=="fine") {
            plan(2,pick("666 756 675 567 747 657"),1)
            plan(5,pick("655 646 565 556 745 574"),1)
        } else if (profile!="hymnal") {
            plan(2,pick("656 746 575 665 647 566"),aligned)
            plan(5,pick("456 645 555 564 654 465"),1)
        }
        for (j=1; j<=8; j++) {
            if (j==1 || j==5) {
                if (profile!="coda" && j==(profile=="fine" ? 1 : 5)) print "Refrein"
                rows=(j==1 ? aligned : 1)
                for (v=1; v<=rows; v++) align(j,v)
            }
            if (profile=="coda" && j==3) print "Segno"
            if (profile=="coda" && j==7) print "Coda"
            if (profile=="unison") row=unison()
            else if (profile=="fermatas") row=fermatas()
            else if (profile=="strokes") row=strokes()
            else if (profile=="syncopation") row=syncopation()
            else if (profile=="short-rests") row=short_rests()
            else if (profile=="short-lines") row=short_lines()
            else if (profile=="octaves") row=octaves(j)
            else if (profile=="two-slurs" || (profile!="hymnal" && j>1 && j<8)) row=sung(j)
            else {
                a=d(); b=d(); c=d(); e=d(); f=d(); g=d()
                if (slots[j]==1) row=a
                if (slots[j]==6) row="[" a b "] " c " [" e f "] " g
                if (slots[j]==4) row=pick("1 2")==1 ? a " [." b "] " c " " e : "[" a b "] " c "~ " c " " e
                if (slots[j]==5) row="(" a " [" b c ")] " e " " f
                if (slots[j]==3) row=a " " b " " c
            }
            if (profile=="fine" && j==8) row=row "@"
            breath=(profile=="octaves" || profile=="fermatas" ? pick("1 2")==1 : (j==4 && profile!="fine") || j==7)
            if (breath) sub(/[] .]*$/, "\047&", row)
            print "| " row " |"
            for (v=1; v<=rows; v++) print lines[v,j]
            if (profile=="coda") {
                if (j==4) print "To Coda: " pick("Lanjut Ke Menuju") " Coda"
                if (j==6) print "D.S. al Coda: " pick("Kembali Ulang") " dari tanda"
                if (j==2 || j==4 || j==6) print "Break"
            }
            if ((phrased || profile=="octaves") && (j==2 || j==6)) print "Break"
            if (profile=="fine" && j==4) print (phrased ? "Fine: " pick("Selesai Tamat Akhir") : "Fine")
            if (profile=="fine" && j==8) print (phrased ? "D.C. al Fine: " pick("Refrain Kembali Ulang") : "D.C. al Fine")
        }
        print ""
        for (j=aligned+1; j<=4; j++) {
            row=phrase() ","
            gsub(/-/,"",row)
            print "V " j ". " row
            row=phrase()
            gsub(/-/,"",row)
            print "V    " row pick(". !")
        }
    }
    BEGIN {
        print "do = " pick("g d bes es fis f")
        print meter
        print "Nomor " pick("12 21 32 43 56 67 72 89")
        print "Judul " pick("Senja Pagi Petang") " " pick("Cerah Baru")
        print "Kredit " pick("Syair Lagu") " dan " pick("nada angka")
        # Two lines of credits, a printed return and a forced break
        # inside each section, sometimes crossing a three-note slur.
        phrased=(profile=="phrases")
        if (phrased) {
            profile="fine"
            print "Kredit " pick("Terj. Arr.") " " pick("A. D. R.") " " pick("Sari Rini Rani") ", " pick("1986 1968 1988")
        }
        print ""
        if (profile~divided) { sections(); exit }
        if (beats==2) { repeats(); exit }
        if (profile~four) { four_attacks(); exit }
        if (profile!~/^([34]|sustain)$/) { hymnal(); exit }
        pickup=pick("1 2")
        pickupVerse=pick("1 2")
        verseTie=pick("2 3")
        refrainTie=pick("5 6")
        if (profile=="sustain") longTie=pick(verseTie " " refrainTie)
        for (i=1; i<=8; i++) {
            if (i==5) print "Refrein"
            incoming=tied
            tied=""
            if (i==1) line=(pickup==1 ? d() : pair())
            else if (profile=="sustain") line=sustain()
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
            if (tied=="" && pick("1 2 3")==1) sub(/(]|( [.])+)?$/, "\047&", line)
            print (i==5 ? "|: " : "| ") line (i==7 ? " :|" : " |")
            attacks=gsub(/[1-7]/,"",line)
            attacks-=gsub(/~/,"",line)
            attacks+=(tied!="")-(incoming!="")
            if (!attacks) continue
            print "w1: " lyrics(1,attacks)
            if (i<5) print "w2: " lyrics(2,attacks)
        }
        print "\nV 3. " pick("Air Utara Awan") " " pick("senja pagi malam")
        print "V    " pick("Langit Laut Bukit") " " pick("biru hijau luas")
    }'
}

# Studio's MusicXML reader can change a hold to a skip mid-word or
# prolong a final hold into the refrain. Compare syllable starts in
# that exercise, but keep the full check for the four-attack pages.
lyric_rows() {
    if [[ $profile == two-slurs ]]; then "$bin" --lyrics "$1" | tr _ '*'
    else "$bin" --lyrics "$1"; fi
}

n=0
for condition in clean glare curved small; do
    case "$condition" in
        clean)  face=Edwin     size=11 dpi=350 ;;
        glare)  face=FreeSans  size=10 dpi=290 ;;
        curved) face=FreeSerif size=11 dpi=260 ;;
        small)  face=Edwin     size=9  dpi=155 ;;
    esac
    if [[ -n $sheet ]]; then
        dpi=300
        if [[ $condition == small ]]; then size=11; fi
    fi
    for style in angka jianpu; do
        name="$style-$condition"
        base="$out/print/$name"
        if [[ -n $drafts ]]; then
            # Render only supplied readings. No seed or answer key is
            # needed to recover the type, scale and lighting of a shot.
            input="$drafts/$name.angka"
            [[ -f $input ]] || continue
            source=$input
        else
            input="$out/keys/$name.angka"
            profile=${deck[n]:-${3-4}}
            beats=4
            if [[ $profile == 2 || $profile == 3 ]]; then beats=$profile; fi
            if [[ $profile == refrain || $profile == pickup ]]; then beats=2; fi
            if [[ $profile =~ ^($triple)$ ]]; then beats=3; fi
            meter="$beats ketuk"
            if [[ $style == jianpu ]]; then meter="$beats/4"; fi
            # A generated hold can coincide with a slur. Use the
            # writer's compact lyric spelling for the key, but check
            # the original slots against the actual print input below.
            source="$base-source.angka"
            exercise "$(($2+n+1))" "$meter" > "$source"
            "$bin" -o "$input" "$source"
            grep -v '^w[0-9]*:' "$source" > "$base.written"
            grep -v '^w[0-9]*:' "$input" | diff -u "$base.written" -
            "$bin" -o "$base.mscz" "$input"
            "$bin" -o "$base.angka" "$base.mscz"
            cmp "$input" "$base.angka"
        fi
        n=$((n+1))
        "$bin" -o "$base.mscx" "$input"
        if [[ -z $drafts ]]; then
            if [[ $profile == coda ]]; then
                test "$(pkg/angka/tests/proof.sh --route "$base.angka")" = '1 2 3 4 5 6 3 4 7 8'
            elif [[ $profile =~ ^($four_attacks|two-slurs|$sections|$rhythms)$ ]]; then
                # Check words and placement on readback. For two slurs,
                # check all twelve holds on export too.
                "$bin" -o "$base.musicxml" "$input"
                if [[ $profile == two-slurs ]]; then
                    test "$(grep -c '<extend/>' "$base.musicxml")" -eq 12
                elif [[ $profile == joins ]]; then
                    # Every column starts the same syllable. The proof
                    # must recover the original gaps, not just the count.
                    grep '^w' "$source" > "$base.joins"
                    pkg/angka/tests/proof.sh --positions "$input" |
                        awk '{ for (i=2; i<=NF; i++) print $i }' |
                        sed -E 's/:1([,-])2([,-])3([,-])4$/: La\1la\2la\3la/; s/,/ /g' |
                        diff -u "$base.joins" -
                elif [[ $profile =~ ^($ones|$pairs|$rhythms)$ ]]; then
                    # Compare the spelled pitches and their syllables
                    # through MusicXML, which has no numbered display.
                    sed 's/ bloodscoreNumbered="angka"//' "$base.mscx" > "$base-staff.mscx"
                    "$bin" --lyrics-check "$base-staff.mscx" > "$base-staff.chart"
                    "$bin" --lyrics-check "$base.musicxml" | diff -u "$base-staff.chart" -
                    # Onsets alone check neither the last duration nor
                    # which side of a short line is silent. Check both
                    # playback length and the written type and dot.
                    pkg/angka/tests/proof.sh --rhythm jianpu "$input" > "$base.rhythm"
                    awk -F '[<>]' '
                        /<measure / { row=++bar }
                        /<divisions>/ { quarter=$3 }
                        /<note[ >]/ { mark="x"; length16=dots=0; type="" }
                        /<rest[ \/>]/ { mark="r" }
                        /<duration>/ { if (!quarter) exit 1; length16=4*$3/quarter }
                        /<type>/ { type=$3 }
                        /<dot[ \/>]/ { dots++ }
                        /<\/note>/ {
                            if (type=="half" && !dots && length16==8 && mark=="x") suffix=" -"
                            else if (type=="quarter" && !dots && length16==4) suffix=""
                            else if (type=="eighth" && dots<=1 && length16==2+dots) suffix=(dots ? "1." : "1")
                            else if (type=="16th" && !dots && length16==1) suffix="2"
                            else exit 1
                            row=row " " mark suffix
                        }
                        /<\/measure>/ { print row }' "$base.musicxml" | diff -u "$base.rhythm" -
                fi
                lyric_rows "$input" > "$base.rows"
                lyric_rows "$base.musicxml" | diff -u "$base.rows" -
            elif [[ $profile == fermatas ]]; then
                # Obscure the pitched digits under fermatas but keep
                # the zeros. A short lyric row must still be detected
                # in every bar, even just after a hidden final note.
                awk '/^[|]/ { gsub(/[1-7][\/\\^_]*@/, "?@") }
                     /^w1:/ { $0="w1: * * *" }
                     { print }' "$input" > "$base-gaps.angka"
                status=0
                "$bin" --lyrics-check "$base-gaps.angka" > "$base-gaps.chart" 2> "$base-gaps.log" || status=$?
                test "$status" -eq 1
                test ! -s "$base-gaps.chart"
                awk '/verse 1: 4 sung notes, 3 slots/ { if (!index($0, "bar " (++n) ",")) exit 1 }
                    END { if (n!=8) exit 1 }' "$base-gaps.log"
            elif [[ $profile == unison ]]; then
                pkg/angka/tests/proof.sh --unison "$base.angka" |
                    awk -F '[: ]' '$2 != NR || $4 != NR || $5 != $3+1 { bad=1 } END { exit bad || NR!=8 }'
            fi
        fi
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
        "$bin" --lyrics-check "$source" > "$base.chart"
        "$bin" --lyrics-check "$base-print.mscx" > "$base-print.chart"
        cmp "$base.chart" "$base-print.chart"
        # Automatic wraps depend on the typeface, size and notation.
        # Record the actual print, not the default layout of the key.
        "$bin" -o "$base.mpos" "$base-print.mscx"
        awk -v scan=systems -f pkg/angka/tests/mpos.awk "$input" "$base.mpos" > "$base.systems"
        if [[ -z $drafts && $profile =~ ^($rhythms)$ ]]; then
            # The chart is identical for every rhythm on these four
            # pitches. Check every onset (including rests) against the
            # proof scan in sixteenths (125 ms at the default tempo).
            "$bin" -o "$base.spos" "$base-print.mscx"
            awk '
            BEGIN { len["x"]=4; len["x1"]=2; len["x1."]=3; len["x2"]=1; len["-"]=4 }
            {
                for (i=2; i<=NF; i++) {
                    sub(/^r/, "x", $i)
                    if (!($i in len)) exit 1
                    if ($i!="-") print at*125
                    at+=len[$i]
                }
                if (at!=16*NR) exit 1
            }' "$base.rhythm" > "$base.onsets"
            awk -F'"' '/<event elid=/ {print $4}' "$base.spos" | diff -u "$base.onsets" -
        fi
        "$bin" -o "$base.pdf" "$base-print.mscx"
        if [[ $source_format == pdf ]]; then
            # Exercise the same file a reader sends to the printer. Use
            # --sheet for independent proofs from the native PNG renderer.
            pdftoppm -r "$dpi" -png "$base.pdf" "$base"
        elif [[ -n $sheet ]]; then
            "$bin" -r "$dpi" -o "$base.png" "$base-print.mscx"
        else
            "$bin" -T 56 -r "$dpi" -o "$base.png" "$base-print.mscx"
        fi
        test ! -e "$base-2.png"
        "$out/angkacamera" ${sheet:+"$sheet"} "$condition" "$base-1.png" > "$out/photos/$name.jpg"
        if [[ $condition == glare ]]; then
            "$out/angkacamera" ${sheet:+"$sheet"} retake "$base-1.png" > "$out/retakes/$name.jpg"
        fi
    done
done
if (( !n )); then
    echo "no readings found (expected names such as angka-clean.angka)" >&2
    exit 2
fi
