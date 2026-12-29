#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run only from the temporary packages directory, under an isolated X server.
set -euo pipefail
[[ $(id -u) != 0 && -f .desktop-rehearsal && -n ${DISPLAY:-} ]]
unset WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
for mode in quit installed restored changed; do
    home=$(mktemp -d "$PWD/window.XXXXXXXX")
    export HOME="$home" XDG_RUNTIME_DIR="$home" SCENARIO="$mode"
    mkdir -m 700 "$home/apps"
    cp -R BloodScore-studio-0.1.9-x86_64-linux-gnu "$home/apps/Piano Études"
    cp -R feed First.mscz Second.mscz "$home/"
    live="$home/apps/Piano Études"
    settings="$home/.config/bloodscore/updates"
    second=Second.mscz
    timeout 300 "$live/bin/bloodscore" "$home/First.mscz" "$home/Second.mscz"
    if [[ $mode == quit ]]; then
        expected=0.1.9
        [[ $(cat "$home/returned") == latest && ! -e $home/extra && ! -e $settings/accepted-v1 ]]
        grep -Eq '"daily":true,.*"attempted":[0-9]+,.*"succeeded":null' "$settings/checks-v1"
        echo "quit $expected"
    else
        expected=0.1.10
        if [[ $mode == restored ]]; then expected=0.1.9; fi
        # The initiating editor exits before the helper can exchange directories.
        timeout 120 bash -c 'until [[ -s $HOME/result ]]; do sleep 0.25; done'
        result=$(cat "$home/result")
        echo "$result"
        [[ $result == "$mode $expected" ]]
        grep -Eq '"daily":true,.*"succeeded":[0-9]+' "$settings/checks-v1"
        if [[ $mode == changed ]]; then
            second=First.mscz
            # Later must survive an ordinary launch and retirement of the backup.
            SCENARIO=retry timeout 120 "$live/bin/bloodscore"
            SCENARIO=retry timeout 120 "$live/bin/bloodscore"
        fi
    fi
    cmp First.mscz "$home/First.mscz"
    cmp "$second" "$home/Second.mscz"
    diff -qr "BloodScore-studio-$expected-x86_64-linux-gnu" "$live"
    "$live/bin/bscore" --version
done
