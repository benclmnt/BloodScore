#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run after building studio, or pass --app after tools/app.sh to test the signed release instead.
# Freeze the clock on real compositor frames, without a test-only path in Studio.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p out
work=$(mktemp -d "$PWD/out/intro.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/assets/intro" "$work/home"
studio="$PWD/app/studio/studio"
if [[ $# == 1 && $1 == --app ]]; then
  app="$PWD/out/BloodScore.app"
  plist="$app/Contents/Info.plist"
  codesign --verify --strict --deep "$app"
  studio="$app/Contents/MacOS/$(plutil -extract CFBundleExecutable raw "$plist")"
  version=$(plutil -extract CFBundleShortVersionString raw "$plist")
  resources="$app/Contents/Resources"
  diff -rq app/studio/assets/intro "$resources/assets/intro"
  test -s "$resources/sound/MS Basic.sf3"
  osascript -l JavaScript design/logo/check.js
  # Check the About action's actual message, not a mock sheet. Its visible
  # system icon, the Dock and the speakers still need the physical check.
  (cd "$work/home"; HOME="$PWD" "$studio" --shot "$work/welcome-bundle.png" --do about-musescore,show-welcome 2>"$work/about.log")
  grep -F "BloodScore $version:" "$work/about.log"
elif (( $# )); then
  echo 'Usage: design/intro/check.sh [--app]' >&2; exit 2
fi
cp "$studio" "$work/studio"
cp app/studio/assets/MusescoreIcon.ttf "$work/assets/"
cp app/studio/assets/intro/*.png "$work/assets/intro/"
samples=(36 48 64 74 92 104 138 150 276)
for i in "${samples[@]}"; do
  dd if=app/studio/assets/intro/welcome.poses bs=120 count=$((i+1)) of="$work/assets/intro/welcome.poses" 2>/dev/null
  HOME="$work/home" "$work/studio" --shot "$work/welcome-$i.png" --do show-welcome
  test -s "$work/welcome-$i.png"
done
HOME="$work/home" "$studio" --shot "$work/welcome-native.png" --do show-welcome
cmp "$work/welcome-276.png" "$work/welcome-native.png"
if [[ ${1:-} == --app ]]; then cmp "$work/welcome-bundle.png" "$work/welcome-native.png"; fi
# A successful capture must not conceal an unreadable document. Expect the
# same status as a normal shot, not merely a nonzero status from a crash.
printf 'not a score' > "$work/broken.mscz"
for action in '' show-welcome; do
  rc=0
  HOME="$work/home" "$studio" --shot "$work/broken.png" --do "$action" "$work/broken.mscz" 2>"$work/load.log" || rc=$?
  if [[ $rc != 1 ]] || ! grep -q 'Cannot read file .*broken' "$work/load.log"; then
    echo "Bad score with action '$action': expected load error and status 1, got $rc" >&2
    exit 1
  fi
done
if [[ $(shasum "$work"/welcome-[0-9]*.png | cut -d' ' -f1 | sort -u | wc -l) -ne ${#samples[@]} ]]; then
  echo 'Welcome did not advance between samples' >&2; exit 1
fi
cp "$work"/welcome-*.png out/
