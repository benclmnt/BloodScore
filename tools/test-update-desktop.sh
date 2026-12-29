#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Native Linux x86-64. Use the desktop CI dependencies and an unprivileged
# disposable environment. The only release source is a local fixture.
set -euo pipefail
[[ $(uname -sm) == 'Linux x86_64' && $(id -u) != 0 ]]
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
fixture="$ROOT/tools/update/desktop"
work=$(mktemp -d /tmp/desktop.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$ROOT"
git ls-files -z app pkg workspace.blood package.lock | tar -cf - --null -T - | tar -C "$work" -xf -
cd "$work"
touch .desktop-rehearsal
umask 022
for patch in 9 10; do
    bash "$fixture/instrument.sh" "$patch"
    app="BloodScore-studio-0.1.$patch-x86_64-linux-gnu"
    mkdir -p "$app/bin" "$app/Resources/sound"
    cp -R pkg/draw/fonts app/studio/assets "$app/Resources/"
    cp "$REFERENCE/src/share/sound/MS Basic.sf3" "$app/Resources/sound/"
    blood build --frozen bscore.main -o "$app/bin/bscore"
    blood build --frozen studio.main -o "$app/bin/bloodscore"
done
cp "$fixture/package_tests.blood" pkg/update/desktop_tests.blood
blood test --frozen pkg/update/desktop_tests.blood -k 'certify both desktop rehearsal installations'
tar -czf "$app.tar.gz" "$app"
blood test --frozen pkg/update/desktop_tests.blood -k 'sign the desktop rehearsal feed'
cp "$REFERENCE/src/vtest/scores/accidental-11.mscz" First.mscz
cp "$REFERENCE/src/vtest/scores/accidental-12.mscz" Second.mscz
xvfb-run -a bash "$fixture/run.sh"
