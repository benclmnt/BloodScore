#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Rehearse offline on macOS with local packages and a throwaway key.
set -euo pipefail
if [[ $# != 4 ]]; then
  echo 'usage: tools/test-update-release.sh UPDATESIGN PACKAGES SHA256SUMS TAG' >&2
  exit 2
fi
signer=$1 packages=$2 hashes=$3 tag=$4
work=$(mktemp -d /tmp/update-sign.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
records="$work/records"
# These versions and the serial are test inputs only.
digest=$("$(dirname "$0")/prepare-update.sh" "$signer" "$packages" "$hashes" "$records" "$tag" 1 15.0.0 10.0.0 6.0.0 "Offline signing rehearsal.")
echo "Original manifest SHA-256 $digest"
# Use the public [17; 32] fixture already used by both desktop builds.
key=$(cat "$(dirname "$0")/update/fixture-public")
public=$("$(dirname "$0")/version.sh" --public-key)
[[ $key =~ ^[0-9a-f]{64}$ && $key != "$public" ]] || exit 1
mkdir -m 700 "$work/key"
(umask 077; for ((i = 0; i < 32; i++)); do printf '\021'; done >"$work/key/seed")
launcher="$work/launcher.exe"
"$(dirname "$0")/test-update.sh" --test-launcher "$launcher"
pin=$(shasum -a 256 "$launcher" | cut -d' ' -f1)
wrong=$(printf '%064d' 0)
if "$signer" sign "$packages" "$records" "$digest" "$key" "$work/key/seed" "$pin" 2>"$work/rejection"; then
  echo 'Signed uncertified packages' >&2
  exit 1
fi
final="$work/final"
seal=("$signer" seal "$packages" "$records" "$digest" "$key" "$work/key/seed" "$launcher")
if "${seal[@]}" "$wrong" "$final" 2>"$work/rejection" || [[ -e $final ]]; then
  echo 'Accepted an unreviewed launcher' >&2
  exit 1
fi
digest=$("${seal[@]}" "$pin" "$final")
echo "Final manifest SHA-256 $digest"
packages=$final
records=$final
sign=("$signer" sign "$packages" "$records" "$digest" "$key" "$work/key/seed")
if "${sign[@]}" "$wrong" 2>"$work/rejection" || [[ -e $records/update-v1.sig ]]; then
  echo 'Signed a ZIP for the wrong launcher' >&2
  exit 1
fi
"${sign[@]}" "$pin"
"$signer" verify "$packages" "$records" "$key"
if "$signer" verify "$packages" "$records" "$public" 2>"$work/rejection"; then
  echo 'The release key accepted the public fixture signature' >&2
  exit 1
fi
echo 'The pinned release key rejected the disposable signature.'
"$signer" rehearse "$packages" "$records" "$key" "$work/rehearsal"
# Check the same ZIP through a second extractor. Never execute the apps.
mkdir "$work/manual"
tar -xf "$packages/BloodScore-windows-x64.zip" -C "$work/manual"
root="$work/manual/BloodScore"
id=$(cat "$root/current")
[[ $id =~ ^[0-9a-f]{64}$ && -s $root/.update/$id.install ]] || exit 1
for name in studio.exe bscore.exe; do
  cmp "$launcher" "$root/$name"
  [[ -s $root/$id/$name ]] || exit 1
done
for name in test-windows.ps1 register-windows.ps1; do
  [[ -s $root/$name && ! -e $root/$id/$name ]] || exit 1
done
printf 'x' >> "$records/BloodScore.dmg.inventory"
if "$signer" verify "$packages" "$records" "$key" 2>"$work/rejection"; then
  echo 'Accepted a changed inventory' >&2
  exit 1
fi
echo 'Rejected a changed inventory.'
