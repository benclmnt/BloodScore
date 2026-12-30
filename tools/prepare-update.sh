#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Offline macOS release host only. Use reviewed local build products.
# No signing key, credentials, network access or application launches here.
set -euo pipefail
export LC_ALL=C COPYFILE_DISABLE=1
if [[ $# -lt 10 || $# -gt 12 || $5 != v* || ! $5 =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo 'usage: tools/prepare-update.sh UPDATESIGN PACKAGES SHA256SUMS OUTPUT TAG SERIAL MAC_MIN WINDOWS_MIN LINUX_MIN CHANGE...' >&2
  exit 2
fi
signer=$1 packages=$2 hashes=$3 output=$4 tag=$5
shift 4
. "$(dirname "$0")/update/macos-image.sh"
work=$(mktemp -d "${TMPDIR:-/tmp}/prepare-update.XXXXXXXX")
cleanup() {
  detach_update_image || return 1
  rm -rf "$work"
}
trap cleanup EXIT
linux="BloodScore-studio-${tag#v}-x86_64-linux-gnu"
files=(BloodScore.dmg BloodScore-windows-x64.zip "$linux.tar.gz")
for name in "${files[@]}"; do
  if [[ ! -f "$packages/$name" || -L "$packages/$name" ]]; then
    echo "$name must be a regular package file" >&2
    exit 1
  fi
  cp "$packages/$name" "$work/$name"
done
(cd "$work"; shasum -a 256 "${files[@]}") | sort >"$work/actual"
sort <"$hashes" | diff -u - "$work/actual" >&2 || { echo "Package checksums differ" >&2; exit 1; }

# Reject unexpected roots, links and ambiguous names before asking the host
# tools to unpack these known build products. Never used by the app updater.
unpack() {
  local archive=$1 root=$2 destination=$3
  tar -tf "$archive" | awk -v root="$root" '
    index($0, root "/") != 1 || /[^ -~]|[:\\]|\/\.\.?\/|\/\// {exit 1}
    {sub(/\/$/, ""); if ($0 ~ /\/\.\.?$/ || seen[tolower($0)]++) exit 1}
    END {if (NR == 0) exit 1}'
  tar -tvf "$archive" | awk '!/^[-d]/ {exit 1}'
  mkdir "$destination"
  tar -xpf "$archive" -C "$destination" --no-same-owner
}
unpack "$work/BloodScore-windows-x64.zip" BloodScore "$work/windows"
unpack "$work/$linux.tar.gz" "$linux" "$work/linux"
mount_update_image "$work/BloodScore.dmg" "$work/mac" "${tag#v}"
"$signer" prepare "$work" "$output" "$@"
