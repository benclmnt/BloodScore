#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run after building studio, or pass --app after tools/app.sh to test the signed release instead.
# Freeze the clock on real compositor frames in one window, with the real pose file.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p out
work=$(mktemp -d "$PWD/out/intro.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/home"
studio="$PWD/app/studio/studio"
action=show-welcome
if [[ $# == 1 && $1 == --app ]]; then
  app="$PWD/out/BloodScore.app"
  plist="$app/Contents/Info.plist"
  codesign --verify --strict --deep "$app"
  studio="$app/Contents/MacOS/$(plutil -extract CFBundleExecutable raw "$plist")"
  version=$(plutil -extract CFBundleShortVersionString raw "$plist")
  resources="$app/Contents/Resources"
  diff -rq app/studio/assets/intro "$resources/assets/intro"
  test -s "$resources/sound/MS Basic.sf3"
  cmp design/logo/downbeat/AppIcon.icns "$resources/AppIcon.icns"
  # Check the About action's actual message, not a mock sheet. Its visible
  # system icon, the Dock and the speakers still need the physical check.
  action=about-musescore,show-welcome
elif (( $# )); then
  echo 'Usage: design/intro/check.sh [--app]' >&2; exit 2
fi
samples=(36 48 64 74 92 104 138 150 276)
shots=(--shot before.png --shot welcome-native.png --do "$action")
for i in "${samples[@]}"; do
  shots+=(--shot "welcome-$i.png" --do "welcome-frame/$i")
done
shots+=(--shot after.png)
cd "$work"
export HOME="$work/home"
"$studio" "${shots[@]}" 2>capture.log || { tail -30 capture.log >&2; exit 1; }
if [[ ${1:-} == --app ]]; then grep -F "BloodScore $version:" capture.log; fi
for i in "${samples[@]}"; do test -s "welcome-$i.png"; done
cmp welcome-276.png welcome-native.png
cmp before.png after.png
if [[ $(shasum before.png welcome-[0-9]*.png | cut -d' ' -f1 | sort -u | wc -l) -ne $((${#samples[@]}+1)) ]]; then
  echo 'Welcome did not advance between samples' >&2; exit 1
fi
# A successful capture must not conceal an unreadable document. Expect the
# same status as a normal shot. These two exits require separate processes.
printf 'not a score' > broken.mscz
for action in '' show-welcome; do
  sleep 2
  rc=0
  "$studio" --shot broken.png --do "$action" --shot skipped.png broken.mscz 2>load.log || rc=$?
  if [[ $rc != 1 || -e skipped.png ]] || ! grep -q 'Cannot read file .*broken' load.log; then
    echo "Bad score with action '$action': expected load error and status 1, got $rc" >&2
    exit 1
  fi
done
cp welcome-*.png ../
