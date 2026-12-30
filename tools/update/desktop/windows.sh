#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Called by test-update-desktop.sh with the disposable launcher.
set -euo pipefail
[[ -f .desktop-rehearsal && $(uname -s) == MINGW* ]] || exit 1
fixture=$(cd "$(dirname "$0")" && pwd)
cp "$1" launcher.exe
for patch in 9 10; do
    bash "$fixture/instrument.sh" "$patch"
    version=0.1.$patch
    pwsh -NoProfile -File tools/app-windows.ps1 -Reference "$REFERENCE" -Out "$version.zip"
    unzip -q "$version.zip" -d "$version"
done
cp "$fixture/windows_tests.blood" pkg/update/desktop_tests.blood
blood test --frozen pkg/update/desktop_tests.blood --timeout 300
base=packages/BloodScore
old=$(cat "$base/current")
new=$(cat candidate)
rm 0.1.10/BloodScore/{register,test}-windows.ps1
[[ $old =~ ^[0-9a-f]{64}$ && $new =~ ^[0-9a-f]{64}$ && $old != "$new" ]] || exit 1
# Only Studio and its children see the disposable settings directory.
run_studio() (
    export HOME="$(cygpath -m "$profile")" APPDATA="$(cygpath -w "$profile")" SCENARIO="$1"
    export USERPROFILE="$APPDATA" LOCALAPPDATA="$APPDATA"
    shift
    timeout 300 "$live/studio.exe" "$@"
)

for mode in saved restored deferred changed; do
    profile=$(mktemp -d "$PWD/window.XXXXXXXX")
    live="$profile/Piano Études"
    cp -R "$base" "$live"
    [[ ! -e $live/$new && ! -e $live/.update/transaction/ready ]] || exit 1
    cp -R feed "$profile/"
    cp First.mscz Second.mscz "$profile/"
    cp Second.mscz "$profile/original"
    mkdir -p "$profile/BloodScore"
    if [[ ${RUNNER_ENVIRONMENT:-} == github-hosted ]]; then
        pwsh -NoProfile -File "$fixture/../open-with.ps1" "$live" before
    fi
    "$live/bscore.exe" --version | grep -E '^BloodScore 0\.1\.9( |$)'
    run_studio "$mode" "$profile/First.mscz" "$profile/Second.mscz"
    if [[ $mode == deferred ]]; then
        [[ -s $live/.update/transaction/ready && ! -e $live/.update/transaction/journal && ! -e $profile/result ]] || exit 1
        [[ $(cat "$live/current") == "$old" ]] || exit 1
        cmp Second.mscz "$profile/Second.mscz"
        mv "$profile/feed" "$profile/unavailable"
        sleep 2
        run_studio offline "$profile/First.mscz" "$profile/Second.mscz"
        [[ ! -e $profile/extra ]] || exit 1
    fi
    grep -Eq '"daily":true,.*"succeeded":[0-9]+' "$profile/BloodScore/updates/checks-v1"
    # The editor exits before the helper starts the trial. A result is
    # written only after the second editor sees the durable decision.
    timeout 180 bash -c 'until [[ -s $1/result ]]; do sleep 0.25; done' _ "$profile"
    expected=0.1.10 selected=$new phase=committed
    if [[ $mode == restored ]]; then
        expected=0.1.9 selected=$old phase=restored
        [[ $(cat "$profile/trial") == "saved 0.1.10" ]] || exit 1
    fi
    [[ $(cat "$profile/result") == "$mode $expected" && $(cat "$live/current") == "$selected" ]] || exit 1
    grep -q "^BloodScore 1 $phase " "$live/.update/transaction/journal"
    if [[ $mode == changed ]]; then
        # The first ordinary launch indexes the pending project. The
        # second must still offer it with no active transaction.
        cp -R "$live/.update/transaction" "$profile/records"
        sleep 2
        run_studio retry
        [[ ! -e $live/.update/transaction ]] || exit 1
        archives=("$live"/.update/retired-*/records)
        [[ ${#archives[@]} == 1 ]] || exit 1
        diff -qr "$profile/records" "${archives[0]}"
        sleep 2
        run_studio retry
        [[ ! -e $live/.update/transaction && $(cat "$live/current") == "$selected" ]] || exit 1
        cmp First.mscz "$profile/Second.mscz"
    elif [[ $mode == deferred ]]; then
        cmp Second.mscz "$profile/Second.mscz"
    else
        cmp "$profile/saved" "$profile/Second.mscz"
        if cmp -s Second.mscz "$profile/saved"; then exit 1; fi
    fi
    cmp First.mscz "$profile/First.mscz"
    diff -qr "$base/$old" "$live/$old"
    diff -qr 0.1.10/BloodScore "$live/$new"
    for file in bscore.exe studio.exe register-windows.ps1; do cmp "$base/$file" "$live/$file"; done
    "$live/bscore.exe" --version | grep -F "BloodScore $expected "
    if [[ $mode == saved || $mode == restored ]]; then
        # Use the exact executable and single argument checked in the
        # registration. Prove which editor actually opened each project.
        cp Second.mscz "$profile/Étude 1.mscz"
        "$live/bscore.exe" -F -t -o "$profile/Étude 1.mscx" Second.mscz
        for ext in mscz mscx; do
            project="$profile/Étude 1.$ext"
            cp "$project" "$profile/before"
            sleep 2
            run_studio "$ext" "$project"
            [[ $(cat "$profile/opened-$ext") == "$expected" ]] || exit 1
            cmp "$profile/before" "$project"
        done
    fi
    if [[ ${RUNNER_ENVIRONMENT:-} == github-hosted ]]; then
        pwsh -NoProfile -File "$fixture/../open-with.ps1" "$live" restored
    fi
    echo "$mode $expected"
    sleep 2
done

bash "$fixture/notice.sh"
