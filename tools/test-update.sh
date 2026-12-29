#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# In a disposable environment, run both sides of an update without Studio,
# network, registration, score discovery or any access to an installation.
# Use Git Bash in a Windows developer shell. Use Blood 0.0.25.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/update.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/update"
cp "$root"/pkg/update/*.blood "$work/update/"
# Staging tests exercise Blood's native directory handles.
sed '/^    version:/a\
    ffi: Ffi { symbols: [] }
' "$root/pkg/update/package.blood" >"$work/update/package.blood"
cp "$root/tools/update/launch.blood" "$work/update/launch_tests.blood"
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
build_probe launcher 0
blood test --frozen update
