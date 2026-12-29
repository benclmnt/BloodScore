#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run only from the temporary packages directory, under an isolated X server.
set -euo pipefail
[[ $(id -u) != 0 && -f .desktop-rehearsal && -n ${DISPLAY:-} ]]
unset WAYLAND_DISPLAY FAIL_TRIAL XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
for mode in installed restored; do
    home=$(mktemp -d "$PWD/window.XXXXXXXX")
    export HOME="$home" XDG_RUNTIME_DIR="$home"
    mkdir -m 700 "$home/apps"
    cp -R BloodScore-studio-0.1.9-x86_64-linux-gnu "$home/apps/Piano Études"
    cp -R feed First.mscz Second.mscz "$home/"
    expected=0.1.10
    if [[ $mode == restored ]]; then
        export FAIL_TRIAL=yes
        expected=0.1.9
    fi
    live="$home/apps/Piano Études"
    timeout 300 "$live/bin/bloodscore" "$home/First.mscz" "$home/Second.mscz"
    # The initiating editor exits before the helper can exchange directories.
    timeout 120 bash -c 'until [[ -s $HOME/result ]]; do sleep 0.25; done'
    result=$(cat "$home/result")
    echo "$result"
    [[ $result == "$mode $expected" ]]
    grep -Eq '"daily":true,.*"succeeded":[0-9]+' "$home/.config/bloodscore/updates/checks-v1"
    cmp First.mscz "$home/First.mscz"
    cmp Second.mscz "$home/Second.mscz"
    diff -qr "BloodScore-studio-$expected-x86_64-linux-gnu" "$live"
    "$live/bin/bscore" --version
done
