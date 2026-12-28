#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Blind test: which close-up belongs to the page with the reflection?
set -euo pipefail
export LC_ALL=C
if [[ $# != 3 || ! $2 =~ ^[1-9][0-9]{0,8}$ || ! $3 =~ ^[1-9][0-9]{0,8}$ ]]; then
    echo 'usage: retakes.sh NEW-DIRECTORY PAGE-SEED DEAL-SEED (1 to 9 digits each)' >&2
    exit 2
fi
here="$(cd "$(dirname "$0")" && pwd)"
mkdir "$1"
cd "$1"
mkdir alternate wide pairs wider keys
"$here/camera.sh" --pdf-sheet first "$2" fermatas

# Keep the same words, line breaks, rhythm and fermatas. Change the last
# sung degree under the reflection. In some pairs an octave dot at an
# adjacent barline distinguishes the settings in the visible overlap.
state=$3
for f in first/keys/*.angka; do
    state=$((state * 16807 % 2147483647))
    awk -v mark="$((state % 5))" '
    BEGIN { split("3 7 4 8",bars); mark=bars[mark] }
    /^[|]/ {
        bar++
        n=0
        for (i=1; i<=length($0); i++) if (substr($0,i,1) ~ /[1-7]/) pos[++n]=i
        if (n!=4) exit 1
        if (bar==8) {
            i=pos[4]
            $0=substr($0,1,i-1) (substr($0,i,1)%7+1) substr($0,i+1)
        }
        if (bar==mark) {
            i=pos[bar%2 ? 4 : 1]
            if (substr($0,i+1,1) ~ /[\\\/]/) i++
            if (substr($0,i+1,1) ~ /[_^]/) $0=substr($0,1,i) substr($0,i+2)
            else $0=substr($0,1,i) "^" substr($0,i+1)
        }
    }
    { print }' "$f" > "alternate/${f##*/}"
done
"$here/camera.sh" --pdf-sheet second --readings alternate

# Choose the target independently of which setting gets the first crop.
# Byte-identical wide shots prove a choice cannot be verified. Different
# bytes alone do not prove that a reader can distinguish the two.
for f in first/keys/*.angka; do
    name=${f##*/}
    name=${name%.angka}
    state=$((state * 16807 % 2147483647))
    target=first
    key=$f
    if (( state / 2 % 2 )); then target=second; key="alternate/$name.angka"; fi
    id=$((1 + state % 2))
    for setting in first second; do
        page="$setting/print/$name-1.png"
        first/angkacamera --sheet return "$page" > "$setting/$name.jpg"
        first/angkacamera --detail return "$page" > "pairs/$name-$id.jpg"
        first/angkacamera --sheet retake "$page" > "$setting/$name-wider.jpg"
        if [[ $setting == "$target" ]]; then answer=$id; fi
        id=$((3-id))
    done
    cp "$target/$name.jpg" "wide/$name.jpg"
    cp "$target/$name-wider.jpg" "wider/$name.jpg"
    cp "$key" "keys/$name.angka"
    if cmp -s "pairs/$name-1.jpg" "pairs/$name-2.jpg" || cmp -s "first/$name-wider.jpg" "second/$name-wider.jpg"; then
        echo "$name: a retake hides the difference" >&2
        exit 1
    fi
    if cmp -s "first/$name.jpg" "second/$name.jpg"; then answer='?'; fi
    echo "$name $answer" >> answers.txt
done
