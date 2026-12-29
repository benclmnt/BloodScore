#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Install org.freedesktop.{Platform,Sdk}//26.08 and flatpak-builder first.
# Pass the native Studio archive from tools/app-linux.sh --studio.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
if [[ $# != 1 || $1 != *-studio-*-$(uname -m)-linux-gnu.tar.gz ]]; then
  echo "usage: app-flatpak.sh out/BloodScore-studio-VERSION-$(uname -m)-linux-gnu.tar.gz" >&2
  exit 2
fi
id=org.bloodscore.BloodScore
archive=$(realpath "$1")
bundle="${archive%.tar.gz}.flatpak"
work=$(mktemp -d "$(dirname "$bundle")/.flatpak.XXXXXX")
trap 'rm -rf "$work"' EXIT
cd "$work"
mkdir studio
tar -xzf "$archive" --strip-components=1 -C studio
cp "$ROOT/packaging/flatpak/$id.json" .
cp "$ROOT/packaging/flatpak/"{*.xml,wgpu-native-LICENSE.MIT} studio/
cp "$ROOT/pkg/angka/tests/pagi.angka" studio/
# The UI links wgpu-native v29, which the Freedesktop runtime does not supply.
cp "${WGPU_NATIVE_LIB:-/usr/local/lib/libwgpu_native.so}" studio/libwgpu_native.so
flatpak-builder --repo=repo build "$id.json"
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo repo app.flatpak "$id"
mv app.flatpak "$bundle"
echo "$bundle"
