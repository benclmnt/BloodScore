#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# In a disposable environment, run both sides of an update without Studio,
# network, registration, score discovery or any access to an installation.
# Use Git Bash in a Windows developer shell. Use Blood 0.0.25.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/update.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/probe" "$work/update"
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
    members: ["probe", "update"]
    toolchain: "0.0.25"
}
BLOOD
cat >probe/package.blood <<'BLOOD'
Package {
    name: "probe"
    version: "0.1.0"
    entry: "probe.main"
}
BLOOD
build_probe() {
    cat >probe/main.blood <<BLOOD
namespace probe

pub fn main() -> u8 needs { std.sys.Host } {
    if (std.sys.Fs.read_text("font") ?? "") != "$1" { return 98 }
    if std.os.args() == ["fail"] { return 99 }
    $2
}
BLOOD
    blood build --dev --frozen probe.main -o "$1.exe"
}
build_probe old 12
build_probe new 13
blood test --frozen update
