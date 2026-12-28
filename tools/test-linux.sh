#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# From the unpacked archive or a checkout. A baseline is a previous run's drawdata directory.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [[ -d $root/bin ]]; then
  cli=$root/bin/bscore
  studio=$root/bin/bloodscore
else
  cli=$root/../app/bscore/bscore
  studio=$root/../app/studio/studio
  # Linked checkouts share the reference tree in the main checkout.
  if [[ -z ${MS_BASIC_SF3:-} && -e $root/../.git ]]; then
    . "$root/env.sh"
    bank="$REFERENCE/src/share/sound/MS Basic.sf3"
    if [[ -f $bank ]]; then export MS_BASIC_SF3="$bank"; fi
  fi
fi
cli=${BSCORE:-$cli}
studio=${STUDIO:-$studio}
only=false
if [[ ${1:-} == --cli ]]; then only=true; shift; fi
if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "usage: test-linux.sh [--cli] SCORES NEW-DIRECTORY [BASELINE-DRAWDATA]" >&2
  exit 2
fi
scores=$(cd "$1" && pwd)
mkdir -- "$2"
out=$(cd "$2" && pwd)
mkdir "$out/input" "$out/drawdata"
export LC_ALL=C
shopt -s nullglob
inputs=("$scores"/*.mscx "$scores"/*.mscz)
if [[ ${#inputs[@]} == 0 ]]; then echo "No scores in $scores" >&2; exit 1; fi
# Keep both extensions in the key. The vtest corpus has duplicate stems.
for path in "${inputs[@]}"; do
  ln -s "$path" "$out/input/${path##*/}.${path##*.}"
done
"$cli" -F -t --diagnostic-gen-drawdata "$out/input" --diagnostic-output "$out/drawdata"
for path in "${inputs[@]}"; do
  [[ -s "$out/drawdata/${path##*/}.json" ]] || { echo "No drawing for $path" >&2; exit 1; }
done
echo "Drew ${#inputs[@]} scores"
if [[ $# == 3 ]]; then
  diff -qr "$3" "$out/drawdata"
  echo 'DrawData matches the baseline byte for byte'
fi

# Work only on private copies. The open descriptor must still see the old bytes after replacement.
score=${inputs[0]}
file="$out/Étude 1.mscz"
cp "$score" "$file.old"
cp "$file.old" "$file"
ln -s "${file##*/}" "$out/link.mscz"
exec 3< "$file"
"$cli" -F -t -o "$out/link.mscz" "$score"
[[ -L "$out/link.mscz" && -s "$file" && ! "$file" -ef /dev/fd/3 ]]
cmp "$file.old" - <&3
exec 3<&-
"$cli" -F -t --score-meta "$file" > "$out/reopened.json"
[[ -s "$out/reopened.json" ]]
"$cli" -F -t -o "$out/page.pdf" "$file"
[[ $(head -c 5 "$out/page.pdf") == %PDF- ]]
"$cli" -F -t -o "$out/sound.wav" "$file"
[[ $(head -c 4 "$out/sound.wav") == RIFF && $(wc -c < "$out/sound.wav") -gt 44 ]]
echo 'Replaced and reopened a score, rendered PDF and WAV'
if ! $only; then
  "$studio" --dry --do notation-select-all,action://notation/cancel "$file"
  sleep 2
  "$studio" --shot "$out/window.png" "$file"
  [[ $(od -An -tx1 -N8 "$out/window.png" | tr -d ' \n') == 89504e470d0a1a0a ]]
  echo 'Studio ran the script and saved the window'
fi
echo "Results in $out"
