#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Both Windows rehearsal paths start with a fresh build. Bind the
# source identity to those exact bytes before leaving the checkout.
set -euo pipefail
fixture=$(cd "$(dirname "$0")" && pwd)
if [[ $# != 2 || $(uname -s) != MINGW* || ! -f .desktop-rehearsal ]]; then exit 2; fi
zip=$2
if [[ -e $zip || -L $zip || -e $zip.fixture || -L $zip.fixture ]]; then exit 1; fi
bash "$fixture/instrument.sh" "$1"
version=$(tools/version.sh)
key=$(tools/version.sh --public-key)
pwsh -NoProfile -File tools/app-windows.ps1 -Reference "$REFERENCE" -Out "$zip"
digest=$(sha256sum <"$zip" | cut -d' ' -f1)
[[ $digest =~ ^[0-9a-f]{64}$ ]] || exit 1
set -C
printf '%s %s %s\n' "$version" "$key" "$digest" >"$zip.fixture"
