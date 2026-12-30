#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run only in the isolated update workspace. Keep the fixture-signed
# installation there and return just its checksum after a successful run.
set -euo pipefail
root=$(cd "$(dirname "$0")/../../.." && pwd)
result="$root/out/installed.sha256"
[[ -d update && -f workspace.blood && ! -e $result && ! -L $result ]] || exit 1
version=$1
mkdir sealed
case $(uname -s) in
    MINGW*)
        archive=BloodScore-windows-x64.zip
        cp "$root/out/tested-launcher/launcher.exe" .
        pin=$(cat "$root/out/tested-launcher/launcher.sha256")
        [[ $pin =~ ^[0-9a-f]{64}$ ]] || exit 1
        echo "$pin  launcher.exe" | sha256sum -c -
        cp "$root/out/$archive.fixture" "$version.zip.fixture"
        cp "$root/out/$archive" "$version.zip"
        pwsh -NoProfile -File "$root/tools/update/expand-windows.ps1" "$version.zip" "$version"
        ;;
    Linux)
        archive="BloodScore-studio-$version-x86_64-linux-gnu.tar.gz"
        mkdir out
        cp "$root/out/$archive" out/
        tar xzf "out/$archive" -C out
        ;;
    *) exit 2 ;;
esac
cp "$root/tools/update/desktop/tar.blood" update/desktop_tar.blood
cp "$root/tools/update/desktop/zip.blood" update/desktop_zip_tests.blood
cp "$root/tools/update/desktop/manual_tests.blood" update/
blood test --frozen update/manual_tests.blood --timeout 300
digest=$(sha256sum "sealed/$archive" | cut -d' ' -f1)
"$root/tools/test-update-manual.sh" "$root/published" "$PWD/sealed" "$digest"
printf '%s  %s\n' "$digest" "$archive" >"$result"
