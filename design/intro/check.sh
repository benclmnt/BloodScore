#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run after building studio. Freeze the clock on real compositor frames, without a test-only path in Studio.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p out
work=$(mktemp -d "$PWD/out/intro.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/assets/intro" "$work/home"
cp app/studio/studio "$work/"
cp app/studio/assets/MusescoreIcon.ttf "$work/assets/"
cp app/studio/assets/intro/*.png "$work/assets/intro/"
for i in 104 138 276; do
  dd if=app/studio/assets/intro/welcome.poses bs=120 count=$((i+1)) of="$work/assets/intro/welcome.poses" 2>/dev/null
  HOME="$work/home" "$work/studio" --shot "out/welcome-$i.png" --do show-welcome
  test -s "out/welcome-$i.png"
done
HOME="$work/home" app/studio/studio --shot out/welcome-native.png --do show-welcome
cmp out/welcome-276.png out/welcome-native.png
