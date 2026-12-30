#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Signed discovery with no installation available. The disposable editor
# captures View downloads instead of opening the machine's browser.
set -euo pipefail
[[ -f .desktop-rehearsal ]] || exit 1
profile=$(mktemp -d "$PWD/notice.XXXXXXXX")
case $(uname -s) in
    Darwin)
        studio=headless
        settings="$profile/Library/Application Support/BloodScore" ;;
    Linux)
        [[ $(id -u) != 0 && -n ${DISPLAY:-} ]] || exit 1
        unset WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
        baseline=BloodScore-studio-0.1.3-x86_64-linux-gnu
        studio=bin/bloodscore
        export HOME="$profile" XDG_RUNTIME_DIR="$profile"
        settings="$profile/.config/bloodscore" ;;
    MINGW*)
        # The original flat ZIP has no selector or signed installation.
        . "$(dirname "$0")/projects.sh"
        prepare_windows_profile "$profile"
        baseline=0.1.3/BloodScore
        studio=studio.exe
        use_windows_profile "$profile"
        settings="$profile/BloodScore" ;;
    *) exit 2 ;;
esac
cp -R feed First.mscz Second.mscz "$profile/"
: >"$profile/requests"
if [[ $studio == headless ]]; then
    NOTICE_HOME="$profile" blood test --frozen app/studio/desktop_tests.blood --timeout 60
else
    # Git Bash cannot always chmod a new directory on NTFS.
    (umask 077; mkdir "$profile/apps")
    live="$profile/apps/Piano Études"
    cp -R "$baseline" "$live"
    if [[ $studio == bin/* ]]; then
        trap 'chmod 700 "$profile/apps"' EXIT
        chmod 500 "$profile/apps"
        [[ ! -w $profile/apps && -s $live/.bloodscore-install ]] || exit 1
    fi
    SCENARIO=notice timeout 180 "$live/$studio" "$profile/First.mscz" "$profile/Second.mscz"
    shopt -s dotglob
    entries=("$profile/apps"/*)
    [[ ${#entries[@]} == 1 ]] || exit 1
    diff -qr "$baseline" "$live"
fi
# One daily notice dismissed with Later, then Skip and View downloads
# on two manual checks. No inventory, package or range requests.
for _ in 1 2 3; do printf 'latest\n42\n41\n'; done | cmp - "$profile/requests"
printf '%s' 'https://github.com/benclmnt/BloodScore/releases/tag/v0.1.4' | cmp - "$profile/browser"
grep -Fq '"skipped":{"major":0,"minor":1,"patch":4}' "$settings/updates/checks-v1"
[[ ! -e $settings/sessions && ! -e $profile/result ]] || exit 1
cmp First.mscz "$profile/First.mscz"
cmp Second.mscz "$profile/Second.mscz"
echo 'notice 0.1.3'
