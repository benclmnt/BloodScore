#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# tools/open-app.sh [APP]: whether the app (default out/BloodScore.app) opens scores as the Finder has it do, which no test
# reaches: at its launch, while it runs, during the welcome, and behind an alert; by somebody new, and by one with a MuseScore 4, whose files must
# stay as they are. Works on copies, in home folders of its own; the windows stay in the background. 15 seconds.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
app="${1:-out/BloodScore.app}"
work="$(cd "$(mktemp -d "${TMPDIR:-/tmp}/open-app.XXXXXX")" && pwd -P)"
trap 'pkill -f "$work/B.app/" || true; sleep 0.5; rm -rf "$work"' EXIT
cp -R "$app" "$work/B.app"
score="$(find "$app/Contents/Resources/assets/templates" -name '*.mscz' | sort | head -1)"
for x in a b c; do cp "$score" "$work/$x.mscz"; done
echo "no score" > "$work/bad.mscz"
mkdir "$work/new" "$work/greeted"; cp -R app/studio/fixtures/home "$work/moved"
sums() { (cd "$work/moved" && find Library -type f ! -path '*/BloodScore/*' -exec shasum {} + | sort); }
sums > "$work/before"
# `-a`, as without it the files would go to the app that opens them by default, such as a MuseScore.
finder() { open -g -a "$work/B.app" "$@"; }
bad=0
opened() { # home, file, when: the settings name the scores that were opened
  local kept="$work/$1/Library/Application Support/BloodScore/studio.json" i
  for i in $(seq 1 40); do ! grep -qs "$work/$2" "$kept" || { echo "ok: $1, $3"; return; }; sleep 0.2; done
  echo "FAILED: $1, $3" >&2; bad=1
}
for home in new moved; do
  finder -n --env HOME="$work/$home" --stderr "$work/err" "$work/a.mscz"; opened $home a.mscz "a score that the app is started with"
  finder "$work/b.mscz"; opened $home b.mscz "a score opened while it runs"
  finder "$work/bad.mscz"; sleep 0.5
  finder "$work/c.mscz"; opened $home c.mscz "a score opened behind an alert"
  pkill -f "$work/B.app/" || { echo "FAILED: $home, the app is gone" >&2; bad=1; cat "$work/err" >&2; }
  sleep 0.5
done
finder -n --env HOME="$work/greeted" --stderr "$work/err"; sleep 2
# No settings are kept before it ends.
[ ! -e "$work/greeted/Library/Application Support/BloodScore/studio.json" ] || { echo "FAILED: greeted, no welcome" >&2; bad=1; }
finder "$work/b.mscz"; opened greeted b.mscz "a score opened during the welcome"
sums | cmp - "$work/before" || { echo "FAILED: files of MuseScore changed" >&2; bad=1; }
exit $bad
