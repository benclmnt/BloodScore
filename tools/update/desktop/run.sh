#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run only from the temporary packages directory, under an isolated X server.
set -euo pipefail
[[ $(id -u) != 0 && -f .desktop-rehearsal && -n ${DISPLAY:-} ]] || exit 1
unset WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
for mode in saved restored quit installed changed deferred; do
    home=$(mktemp -d "$PWD/window.XXXXXXXX")
    export HOME="$home" XDG_RUNTIME_DIR="$home" SCENARIO="$mode"
    mkdir -m 700 "$home/apps"
    cp -R BloodScore-studio-0.1.9-x86_64-linux-gnu "$home/apps/Piano Études"
    cp -R feed First.mscz Second.mscz "$home/"
    live="$home/apps/Piano Études"
    settings="$home/.config/bloodscore/updates"
    second=Second.mscz
    if [[ $mode == saved || $mode == restored ]]; then
        cp Second.mscz "$home/original"
        second="$home/saved"
    fi
    timeout 300 "$live/bin/bloodscore" "$home/First.mscz" "$home/Second.mscz"
    if [[ $mode == deferred ]]; then
        folders=("$home/apps"/.update-*/)
        state=${folders[0]%/}
        [[ ${#folders[@]} == 1 && -s $state/ready && ! -e $state/journal && ! -e $home/result ]] || exit 1
        diff -qr BloodScore-studio-0.1.9-x86_64-linux-gnu "$live"
        diff -qr BloodScore-studio-0.1.10-x86_64-linux-gnu "$state/other"
        cmp First.mscz "$home/First.mscz"
        cmp Second.mscz "$home/Second.mscz"
        mv "$home/feed" "$home/unavailable"
        # Make the daily check overdue. The staged offer must still take priority.
        grep -Eq '"daily":true,.*"succeeded":[0-9]+' "$settings/checks-v1"
        sed -Ei 's/"(attempted|succeeded)":[0-9]+/"\1":1/g' "$settings/checks-v1"
        grep -Eq '"attempted":1,"succeeded":1,' "$settings/checks-v1"
        cp "$settings/checks-v1" "$home/before"
        SCENARIO=offline timeout 300 "$live/bin/bloodscore" "$home/First.mscz" "$home/Second.mscz"
        cmp "$home/before" "$settings/checks-v1"
        [[ ! -e $home/extra ]] || exit 1
    fi
    if [[ $mode == quit ]]; then
        expected=0.1.9
        [[ $(cat "$home/returned") == latest && ! -e $home/extra && ! -e $settings/accepted-v1 ]] || exit 1
        grep -Eq '"daily":true,.*"attempted":[0-9]+,.*"succeeded":null' "$settings/checks-v1"
        echo "quit $expected"
    else
        expected=0.1.10
        if [[ $mode == restored ]]; then expected=0.1.9; fi
        # The initiating editor exits before the helper can exchange directories.
        timeout 120 bash -c 'until [[ -s $HOME/result ]]; do sleep 0.25; done'
        result=$(cat "$home/result")
        echo "$result"
        [[ $result == "$mode $expected" ]] || exit 1
        if [[ $mode == restored ]]; then [[ $(cat "$home/trial") == "saved 0.1.10" ]] || exit 1; fi
        grep -Eq '"daily":true,.*"succeeded":[0-9]+' "$settings/checks-v1"
        if [[ $mode == changed ]]; then
            second=First.mscz
            # Later must survive an ordinary launch and retirement of the backup.
            SCENARIO=retry timeout 120 "$live/bin/bloodscore"
            SCENARIO=retry timeout 120 "$live/bin/bloodscore"
        fi
    fi
    cmp First.mscz "$home/First.mscz"
    if [[ $second == "$home/saved" ]]; then
        [[ -s $second ]] || exit 1
        if cmp -s Second.mscz "$second"; then echo "Save left the original project unchanged" >&2; exit 1; fi
    fi
    cmp "$second" "$home/Second.mscz"
    diff -qr "BloodScore-studio-$expected-x86_64-linux-gnu" "$live"
    "$live/bin/bscore" --version
done

bash "$(dirname "$0")/notice.sh"
