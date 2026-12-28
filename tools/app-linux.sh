#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build a relocatable Linux archive. On a cross host set LINUX_SYSROOT for the chosen target.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$ROOT"
kind=cli
if [[ ${1:-} == --studio ]]; then kind=studio; shift; fi
usage() { echo "usage: tools/app-linux.sh [--studio] [x86_64-linux-gnu|aarch64-linux-gnu]" >&2; exit 2; }
[[ $# -le 1 ]] || usage
target=${1:-$(uname -m)-linux-gnu}
case "$target" in
  x86_64-linux-gnu) machine=3e00 ;;
  aarch64-linux-gnu|arm64-linux-gnu) target=aarch64-linux-gnu; machine=b700 ;;
  *) usage ;;
esac
version=$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' app/studio/state.blood)
[[ -n $version ]]
name=BloodScore-$kind-$version-$target
mkdir -p out
work=$(mktemp -d "$ROOT/out/.linux.XXXXXX")
trap 'rm -rf "$work"' EXIT
# Blood's Linux link probe asks Clang for the startup objects. Pass the same
# sysroot to that probe, compilation and the final link.
if [[ -n ${LINUX_SYSROOT:-} ]]; then
  LINUX_SYSROOT=$(cd "$LINUX_SYSROOT" && pwd)
  export LINUX_SYSROOT
  export LINUX_CLANG="${BLOOD_CC:-clang}"
  cat > "$work/clang" <<'CLANG'
#!/bin/sh
exec "$LINUX_CLANG" --sysroot="$LINUX_SYSROOT" "$@"
CLANG
  chmod +x "$work/clang"
  export BLOOD_CC="$work/clang"
fi
app="$work/$name"
res="$app/Resources"
mkdir -p "$app/bin" "$res/sound"
build_linux() {
  local exe="$app/bin/$2"
  blood build "$1.main" --opt "${LINUX_OPT:-3}" --target "$target" -o "$exe"
  # ELF64, little endian, with the requested e_machine.
  if [[ $(od -An -tx1 -N6 "$exe" | tr -d ' \n') != 7f454c460201 ||
        $(od -An -tx1 -j18 -N2 "$exe" | tr -d ' \n') != "$machine" ]]; then
    echo "app-linux: unexpected binary for $target" >&2
    exit 1
  fi
}
build_linux bscore bscore
cp -R pkg/draw/fonts "$res/"
cp LICENSE LICENSE-MIT NOTICE pkg/synth/OPUS-LICENSE "$res/"
cp "$REFERENCE/src/share/sound/MS Basic"{.sf3,_License.md} "$res/sound/"
cp tools/test-linux.sh tools/linux-exports.py "$app/"
if [[ $kind == studio ]]; then
  # Blood 0.0.23 disables GNU assembly in dependency sources. Its first-party
  # UI emits ELF .deplibs directives to declare the desktop libraries. Allow
  # those directives only when Clang compiles the UI Linux translation units.
  export STUDIO_CLANG="${BLOOD_CC:-clang}"
  cat > "$work/studio-clang" <<'CLANG'
#!/usr/bin/env bash
args=()
for arg in "$@"; do
  if [[ $arg == -- && "$*" == */linux/*_linux.c* ]]; then args+=(-fgnu-inline-asm); fi
  args+=("$arg")
done
exec "$STUDIO_CLANG" "${args[@]}"
CLANG
  chmod +x "$work/studio-clang"
  export BLOOD_CC="$work/studio-clang"
  build_linux studio bloodscore
  if ! LC_ALL=C grep -aq 'libwgpu_native.so' "$app/bin/bloodscore"; then
    echo 'app-linux: Blood UI built without its Linux renderer. Install the wgpu-native v29 headers and library.' >&2
    exit 1
  fi
  cp -R app/studio/assets "$res/"
  cp tools/test-linux-wayland.sh "$app/"
  id=org.bloodscore.studio
  icons=share/icons/hicolor/256x256/apps
  mkdir -p "$app/share/applications" "$app/share/mime/packages" "$app/$icons"
  cp "app/studio/linux/$id.desktop" "$app/share/applications/"
  cp "app/studio/linux/$id.xml" "$app/share/mime/packages/"
  cp design/logo/downbeat/icon-256.png "$app/$icons/$id.png"
fi
COPYFILE_DISABLE=1 tar -C "$work" -czf "$work/$name.tar.gz" "$name"
mv -f "$work/$name.tar.gz" "out/$name.tar.gz"
echo "out/$name.tar.gz"
