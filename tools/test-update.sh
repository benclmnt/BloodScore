#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The default run uses only disposable local probes. --desktop also
# packages two Windows Studio builds and runs them on temporary scores.
# Only the hosted Windows runner tests registration.
# Use Git Bash in a Windows developer shell. Use Blood 0.0.25.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/update.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
desktop=false
if [[ $# == 1 && $1 == --desktop ]]; then
    [[ $(uname -s) == MINGW* ]] || exit 1
    desktop=true
    shift
fi
if [[ $# != 0 ]]; then
    if [[ $# != 3 || $1 != --launcher || ! $2 =~ ^[0-9a-f]{64}$ || -e $3 || -L $3 ]]; then
        echo 'usage: tools/test-update.sh [--desktop | --launcher PUBLIC_KEY NEW_OUTPUT]' >&2
        exit 2
    fi
    output=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
fi
mkdir "$work/update"
cp "$root"/pkg/update/*.blood "$work/update/"
# Staging tests exercise Blood's native directory handles.
sed '/^    version:/a\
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
# Build a standalone launcher for an offline ZIP rehearsal on this host.
# The public key is fixed at build time. No signing seed enters this tree.
build_launcher() {
    printf 'namespace update\nconst LAUNCH_KEY: str = "%s"\n' "$1" >update/key.blood
    cat >update/main.blood <<'BLOOD'
namespace update
fn start_launcher() -> u8 needs { std.sys.Host, std.os.Libc } {
    let key = digest(LAUNCH_KEY) ?? return 1
    launch_selected(key) catch { _ => {
        std.sys.Stdio.eprintln("BloodScore could not verify or open this installation.")
        return 1
    } }
}
BLOOD
    if [[ $(uname -s) == MINGW* ]]; then
        cp "$root/tools/update/console.blood" update/
        # Blood derives the FileDescription shown by Explorer from the build name.
        blood build --frozen update.main -o "BloodScore Studio.exe"
        mv "BloodScore Studio.exe" launcher.exe
        pwsh -NoProfile -ExecutionPolicy RemoteSigned -File "$root/tools/icon-windows.ps1" "$work/launcher.exe"
    else
        echo 'pub fn main() -> u8 needs { std.sys.Host, std.os.Libc } { start_launcher() }' >>update/main.blood
        blood build --frozen update.main -o launcher.exe
    fi
}
if [[ $# != 0 ]]; then
    build_launcher "$2"
    cp -n launcher.exe "$output"
    exit
fi
# Instrumentation must reject an unmarked directory before the first
# copy, including on the system Bash used for the Mac release rehearsal.
mkdir -p app/studio pkg/update
status=0
bash "$root/tools/update/desktop/instrument.sh" 9 2>guard.log || status=$?
if [[ $status != 2 || -e app/studio/drive.blood || -e pkg/update/release.blood ]]; then
    echo 'The desktop fixture did not stop at the workspace guard' >&2
    exit 1
fi
cp "$root/tools/update/launch.blood" update/launch_tests.blood
# Only the test workspace gets this entry point and fixture key. The
# external helper comes from the old build. The candidate has its own
# compiled version and must load the matching resource from its new home.
cp "$root/tools/update/helper.blood" update/main.blood
build_probe() {
    printf 'namespace update\nconst BUILD_PATCH: u32 = %s\n' "$2" >update/version.blood
    blood build --dev --frozen update.main -o "$1.exe"
}
build_probe old 9
build_probe new 10
key=$(./old.exe fixture-key)
[[ $key =~ ^[0-9a-f]{64}$ ]] || exit 1
build_launcher "$key"
if [[ $(uname -s) == MINGW* ]]; then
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
fi
