#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Offline migration from the last release without an update identity.
# Use a disposable profile on Mac, Linux under Xvfb or Windows with Git Bash.
set -euo pipefail
if [[ $# != 3 || ! $3 =~ ^[0-9a-f]{64}$ ]]; then
    echo 'usage: tools/test-update-manual.sh PUBLISHED_DIRECTORY CANDIDATE_DIRECTORY CANDIDATE_SHA256' >&2
    exit 2
fi
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
. "$ROOT/tools/update/macos-image.sh"
host=$(uname -s)
case $host in
    Darwin)
        [[ $(uname -m) == arm64 && $(id -u) != 0 ]] || exit 1
        published=687c1d9e06326488ded4be77db3974076d041d7e470a5c84614f03e3727ac043
        cli=BloodScore.app/Contents/MacOS/bscore studio=BloodScore.app/Contents/MacOS/studio ;;
    Linux)
        [[ $(uname -m) == x86_64 && $(id -u) != 0 && -n ${DISPLAY:-} ]] || exit 1
        published=df9a860c78f4fdc94d95c4bbe4115318cd9e08ce1af6f4d09f93c6036761e515
        cli=bin/bscore studio=bin/bloodscore ;;
    MINGW*|MSYS*)
        published=a91efc753ed6e61a428917d8c7750a9d2588933ad822fb02768f22912f39711c
        cli=bscore.exe studio=studio.exe ;;
    *) echo 'Requires Apple Silicon, Linux x86-64 or Windows x64' >&2; exit 2 ;;
esac
[[ $published != "$3" ]] || exit 1
work=$(mktemp -d "${TMPDIR:-/tmp}/upgrade.XXXXXXXX")
work=$(cd "$work" && pwd)
cleanup() {
    detach_update_image || return 1
    rm -rf "$work"
}
trap cleanup EXIT
# Copy before checking. Never unpack into an existing installation.
unpack() {
    local version=$1 source=$2 expected=$3 dest=$4 folder=BloodScore archive
    case $host in
        Darwin) archive=BloodScore.dmg ;;
        Linux) folder="BloodScore-studio-$version-x86_64-linux-gnu"; archive=$folder.tar.gz ;;
        *) archive=BloodScore-windows-x64.zip ;;
    esac
    cp "$source/$archive" "$work/$archive"
    if [[ $host == Darwin ]]; then
        (cd "$work" && echo "$expected  $archive" | shasum -a 256 -c -)
        mount_update_image "$work/$archive" "$work/mac" "$version"
        mkdir "$work/unpack" "$work/unpack/$folder"
        ditto "$work/mac/BloodScore.app" "$work/unpack/$folder/BloodScore.app"
        detach_update_image
        codesign --verify --strict --deep "$work/unpack/$folder/BloodScore.app"
    else
        (cd "$work" && echo "$expected  $archive" | sha256sum -c -)
        if [[ $host == Linux ]]; then
            mkdir "$work/unpack"
            tar xzf "$work/$archive" -C "$work/unpack"
        else
            pwsh -NoProfile -File "$ROOT/tools/update/expand-windows.ps1" "$work/$archive" "$work/unpack"
        fi
    fi
    rm "$work/$archive"
    mv "$work/unpack/$folder" "$dest"
    rmdir "$work/unpack"
    [[ -s $dest/$cli && -s $dest/$studio ]] || exit 1
}
live="$work/Piano Études"
unpack 0.1.2 "$1" "$published" "$live"
unpack 0.1.3 "$2" "$3" "$work/candidate"
# Set private POSIX permissions at creation without a chmod on Windows.
(umask 077; mkdir "$work/profile")
export HOME="$work/profile" XDG_RUNTIME_DIR="$work/profile"
unset XDG_CONFIG_HOME XDG_CACHE_HOME XDG_DATA_HOME WAYLAND_DISPLAY
if [[ $cli == *.exe ]]; then
    APPDATA=$(cygpath -w "$HOME")
    export APPDATA
fi
cd "$work"
cp "$REFERENCE/src/vtest/scores/accidental-12.mscz" original.mscz
score="$work/Étude 1.mscz"
"$live/$cli" -F -t -o "$score" original.mscz
cp "$score" saved.mscz
# An extra score left inside the old installation must survive the upgrade too.
cp original.mscz "$live/Practice.mscz"
cp -R "$live" baseline
exercise() {
    local step=$1
    # Only a disposable hosted runner may touch the current user's registry.
    if [[ $cli == *.exe && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]; then
        pwsh -NoProfile -File "$ROOT/tools/update/open-with.ps1" "$live" "$step"
    fi
    "$live/$cli" -F -t --score-meta "$score" > "$step.json"
    [[ -s $step.json ]] || exit 1
    if [[ $step != before ]]; then cmp before.json "$step.json"; fi
    "$live/$studio" --shot "$work/$step.png" "$score"
    [[ $(od -An -tx1 -N8 "$step.png" | tr -d ' \n') == 89504e470d0a1a0a ]] || exit 1
    cmp saved.mscz "$score"
    echo "$step opened the saved score"
    sleep 2
}
exercise before
mv "$live" previous
mv candidate "$live"
"$live/$cli" --version | grep -E '^BloodScore 0\.1\.3( |$)'
exercise upgraded
diff -qr baseline previous
mv "$live" candidate
mv previous "$live"
exercise restored
diff -qr baseline "$live"
echo 'Manual installation and rollback passed'
