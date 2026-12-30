#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The default run uses only disposable local probes. --desktop also
# packages two Windows Studio builds and runs them on temporary scores.
# --manual seals a native 0.1.3 package for the migration from 0.1.2.
# Only the hosted Windows runner tests registration.
# Use Git Bash in a Windows developer shell. Use Blood 0.0.25.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/update.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
desktop=false
tested=
if [[ ${1:-} == --desktop ]]; then
    [[ $(uname -s) == MINGW* && $# -le 2 ]] || exit 2
    desktop=true
    if [[ $# == 2 ]]; then
        [[ -n $2 && ! -e $2 && ! -L $2 ]] || exit 2
        tested=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
    fi
    shift "$#"
fi
version=$("$root/tools/version.sh")
if [[ ${1:-} == --manual ]]; then
    [[ $# == 1 && $version == 0.1.3 ]] || exit 2
elif [[ $# != 0 ]]; then
    if [[ $# != 2 || ($1 != --launcher && $1 != --test-launcher) || -e $2 || -L $2 ]]; then
        echo 'usage: tools/test-update.sh [--manual | --desktop [NEW_DIRECTORY] | --launcher NEW_OUTPUT | --test-launcher NEW_OUTPUT]' >&2
        exit 2
    fi
    output=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
fi
mkdir "$work/update"
cp "$root"/pkg/update/*.blood "$work/update/"
# The standalone launcher and process probes never open a connection.
rm "$work/update/transport.blood"
# Staging tests exercise Blood's native directory handles.
sed -e '/Dep { name: "http",/d' -e "s/^    version: .*/    version: \"$version\"/" -e '/^    version:/a\
    ffi: Ffi { symbols: ["GetConsoleProcessList", "FreeConsole", "GetStartupInfoW", "CreateProcessW", "WaitForSingleObject", "GetExitCodeProcess", "CloseHandle"] }
' "$root/pkg/update/package.blood" >"$work/update/package.blood"
# Pin the same first-party ZIP reader as the desktop workspace.
printf 'Lock {\n  deps: [\n    LockedDep {\n' >"$work/package.lock"
sed -n '/^      name: "zip"$/,/^    }$/p' "$root/package.lock" >>"$work/package.lock"
printf '  ]\n}\n' >>"$work/package.lock"
cd "$work"
cat >workspace.blood <<'BLOOD'
Workspace {
    members: ["update"]
    toolchain: "0.0.25"
}
BLOOD
if [[ ${1:-} == --manual ]]; then
    bash "$root/tools/update/desktop/manual.sh" "$version"
    exit
fi
# All roles in a disposable program read the same compiled identity.
fixture_identity() {
    local key
    key=$(cat "$root/tools/update/fixture-public")
    [[ $key =~ ^[0-9a-f]{64}$ ]] || exit 1
    sed -e "s/^const RELEASE_KEY: .*/const RELEASE_KEY: str = \"$key\"/" \
        -e "s/^pub const VERSION: .*/pub const VERSION: str = \"$1\"/" \
        "$root/pkg/update/identity.blood" >update/identity.blood
}
# Build a standalone launcher for an offline ZIP rehearsal on this host.
# The public key is fixed at build time. No signing seed enters this tree.
build_launcher() {
    if [[ ${1:-} == fixture ]]; then fixture_identity "$version"; fi
    cp "$root/tools/update/console.blood" update/main.blood
    if [[ $(uname -s) == MINGW* ]]; then
        # Blood derives the FileDescription shown by Explorer from the build name.
        blood build --frozen update.main -o "BloodScore Studio.exe"
        mv "BloodScore Studio.exe" launcher.exe
        pwsh -NoProfile -ExecutionPolicy RemoteSigned -File "$root/tools/icon-windows.ps1" "$work/launcher.exe"
    else
        # Compile the Explorer path too, even when this host can run
        # only the portable launcher and selector tests.
        blood build --dev --frozen update.main --target x86_64-pc-windows-msvc --emit ir -o launcher.ll
        blood build --frozen update.main -o launcher.exe
    fi
}
if [[ $# != 0 ]]; then
    if [[ $1 == --launcher ]]; then
        build_launcher
    else
        build_launcher fixture
    fi
    cp -n launcher.exe "$output"
    exit
fi
if [[ $(uname -s) == Darwin ]]; then
    # The release host combines Git Bash's binary record with plain records.
    printf 'zip' >windows.zip
    printf 'tar' >linux.tar.gz
    shasum -a 256 -b windows.zip >mixed
    shasum -a 256 linux.tar.gz >>mixed
    check=(bash "$root/tools/update/checksums.sh" mixed . linux.tar.gz windows.zip)
    "${check[@]}"
    cp mixed original
    for edit in '1d' '1p' 's/windows.zip/other.zip/' 's/ \*/ ?/'; do
        sed "$edit" original >mixed
        if "${check[@]}" >difference; then echo "Accepted a changed checksum record: $edit" >&2; exit 1; fi
    done
    cp original mixed
    printf 'changed' >>windows.zip
    if "${check[@]}" >difference; then echo 'Accepted a changed package' >&2; exit 1; fi
fi
# Instrumentation must reject an unmarked directory before the first
# copy, including on the system Bash used for the Mac release rehearsal.
mkdir -p app/studio pkg/update
status=0
bash "$root/tools/update/desktop/instrument.sh" 3 2>guard.log || status=$?
if [[ $status != 2 || -e app/studio/drive.blood || -e pkg/update/transport.blood ]]; then
    echo 'The desktop fixture did not stop at the workspace guard' >&2
    exit 1
fi
cp "$root/tools/update/launch.blood" update/launch_tests.blood
cp "$root/tools/update/desktop/zip.blood" update/desktop_zip_tests.blood
# Only the test workspace gets this entry point and fixture key. The
# external helper comes from the old build. The candidate has its own
# compiled version and must load the matching resource from its new home.
cp "$root/tools/update/probe.blood" update/
cp "$root/tools/update/helper.blood" update/main.blood
build_probe() {
    fixture_identity "$2"
    blood build --dev --frozen update.main -o "$1.exe"
    [[ $(./"$1.exe" fixture-identity) == "$2 $(cat "$root/tools/update/fixture-public")" ]] || exit 1
}
build_probe old 0.1.9
build_probe new 0.1.10
build_launcher fixture
cp "$root/pkg/update/identity.blood" update/
if [[ $(uname -s) == MINGW* ]]; then
    # PowerShell expands its own variables.
    # shellcheck disable=SC2016
    pwsh -NoProfile -Command '
        $description = (Get-Item ./launcher.exe).VersionInfo.FileDescription
        if ($description -ne "BloodScore Studio") { throw "Unexpected Open with name: $description" }
        $resources = llvm-readobj --coff-resources launcher.exe
        if (!($resources -match "Type: GROUP_ICON")) { throw "Missing launcher icon" }
    '
fi
blood test --frozen update
if $desktop; then
    bash "$root/tools/test-update-desktop.sh" "$PWD/launcher.exe"
    # Carry the exact tested bytes across hosts. A second build can differ.
    if [[ -n $tested ]]; then
        mkdir "$tested"
        cp launcher.exe "$tested/"
        sha256sum launcher.exe | cut -d' ' -f1 >"$tested/launcher.sha256"
    fi
fi
