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
for i in 36 74 104 138 276; do
  dd if=app/studio/assets/intro/welcome.poses bs=120 count=$((i+1)) of="$work/assets/intro/welcome.poses" 2>/dev/null
  HOME="$work/home" "$work/studio" --shot "$work/welcome-$i.png" --do show-welcome
  test -s "$work/welcome-$i.png"
done
HOME="$work/home" app/studio/studio --shot "$work/welcome-native.png" --do show-welcome
cmp "$work/welcome-276.png" "$work/welcome-native.png"
# A successful capture must not conceal an unreadable document. Expect the
# same status as a normal shot, not merely a nonzero status from a crash.
printf 'not a score' > "$work/broken.mscz"
for action in '' show-welcome; do
  rc=0
  HOME="$work/home" app/studio/studio --shot "$work/broken.png" --do "$action" "$work/broken.mscz" 2>"$work/load.log" || rc=$?
  if [[ $rc != 1 ]] || ! grep -q 'Cannot read file .*broken' "$work/load.log"; then
    echo "Bad score with action '$action': expected load error and status 1, got $rc" >&2
    exit 1
  fi
done
if cmp -s "$work/welcome-104.png" "$work/welcome-138.png" || cmp -s "$work/welcome-138.png" "$work/welcome-276.png"; then
  echo 'Welcome did not advance between samples' >&2
  exit 1
fi
cp "$work"/welcome-*.png out/
