#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Rehearse offline on macOS with local packages and a throwaway key.
set -euo pipefail
# The native hosts report only the hashes of the sealed packages they
# actually ran. Do not accept paths from these files as shasum inputs.
installed=
if [[ ${1:-} == --installed ]]; then
  [[ $# -ge 3 && $3 == --tested-launcher && -f $2 ]] || exit 2
  installed=$2
  shift 2
fi
tested=
if [[ ${1:-} == --tested-launcher ]]; then
  [[ $# -ge 2 && -d $2 ]] || exit 2
  tested=$2
  shift 2
fi
if [[ $# != 4 && $# != 7 ]]; then
  echo 'usage: tools/test-update-release.sh [--installed CHECKSUMS] [--tested-launcher DIRECTORY] UPDATESIGN PACKAGES SHA256SUMS TAG [NEXT_PACKAGES NEXT_SHA256SUMS NEXT_TAG]' >&2
  exit 2
fi
signer=$1
shift
work=$(mktemp -d /tmp/update-sign.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
# Use the public [17; 32] fixture already used by both desktop builds.
key=$(cat "$(dirname "$0")/update/fixture-public")
public=$("$(dirname "$0")/version.sh" --public-key)
[[ $key =~ ^[0-9a-f]{64}$ && $key != "$public" ]] || exit 1
mkdir -m 700 "$work/key"
(umask 077; for ((i = 0; i < 32; i++)); do printf '\021'; done >"$work/key/seed")
launcher="$work/launcher.exe"
if [[ -n $tested ]]; then
  # Never execute an artifact from the build runner on the signing host.
  for file in launcher.exe launcher.sha256; do
    [[ -f $tested/$file && ! -L $tested/$file && -s $tested/$file ]] || exit 1
  done
  pin=$(cat "$tested/launcher.sha256")
  [[ $pin =~ ^[0-9a-f]{64}$ ]] || exit 1
  cp "$tested/launcher.exe" "$launcher"
  (cd "$work" && echo "$pin  launcher.exe" | shasum -a 256 -c -)
else
  "$(dirname "$0")/test-update.sh" --test-launcher "$launcher"
  pin=$(shasum -a 256 "$launcher" | cut -d' ' -f1)
fi
wrong=$(printf '%064d' 0)
serial=0
while [[ $# != 0 ]]; do
  packages=$1 hashes=$2 tag=$3
  shift 3
  serial=$((serial + 1))
  dir="$work/$serial"
  mkdir "$dir"
  records="$dir/records"
  # These versions and the serial are test inputs only.
  digest=$("$(dirname "$0")/prepare-update.sh" "$signer" "$packages" "$hashes" "$records" "$tag" "$serial" 15.0.0 10.0.0 6.0.0 "Offline signing rehearsal.")
  echo "$tag original manifest SHA-256 $digest"
  if "$signer" sign "$packages" "$records" "$digest" "$key" "$work/key/seed" "$pin" 2>"$work/rejection"; then
    echo 'Signed uncertified packages' >&2
    exit 1
  fi
  final="$dir/final"
  seal=("$signer" seal "$packages" "$records" "$digest" "$key" "$work/key/seed" "$launcher")
  if "${seal[@]}" "$wrong" "$final" 2>"$work/rejection" || [[ -e $final ]]; then
    echo 'Accepted an unreviewed launcher' >&2
    exit 1
  fi
  digest=$("${seal[@]}" "$pin" "$final")
  echo "Final manifest SHA-256 $digest"
  if [[ $serial == 1 && -n $installed ]]; then
    bash "$(dirname "$0")/update/checksums.sh" "$installed" "$final" BloodScore-windows-x64.zip "BloodScore-studio-${tag#v}-x86_64-linux-gnu.tar.gz" ||
      { echo 'The sealed archives differ from the native installations' >&2; exit 1; }
    echo "$tag matches both native installation and rollback tests."
  fi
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

  # Check the same ZIP through a second extractor. Never execute the apps.
  mkdir "$dir/manual"
  tar -xf "$packages/BloodScore-windows-x64.zip" -C "$dir/manual"
  root="$dir/manual/BloodScore"
  id=$(cat "$root/current")
  [[ $id =~ ^[0-9a-f]{64}$ && -s $root/.update/$id.install ]] || exit 1
  for name in studio.exe bscore.exe; do
    cmp "$launcher" "$root/$name"
    [[ -s $root/$id/$name ]] || exit 1
  done
  for name in test-windows.ps1 register-windows.ps1; do
    [[ -s $root/$name && ! -e $root/$id/$name ]] || exit 1
  done
done

if [[ $serial == 2 ]]; then
  # Standalone checks cannot detect an incompatible launcher or serial.
  if "$signer" upgrade "$work/2/final" "$work/1/final" "$key" "$work/reverse" 2>"$work/rejection" || [[ -e $work/reverse ]]; then
    echo 'Accepted a downgrade or wrote files before checking release order' >&2
    exit 1
  fi
  "$(dirname "$0")/test-update-https.sh" "$work/1/final" "$work/2/final"
  "$signer" upgrade "$work/1/final" "$work/2/final" "$key" "$work/rehearsal"
else
  "$signer" rehearse "$packages" "$records" "$key" "$work/rehearsal"
fi
printf 'x' >> "$records/BloodScore.dmg.inventory"
if "$signer" verify "$packages" "$records" "$key" 2>"$work/rejection"; then
  echo 'Accepted a changed inventory' >&2
  exit 1
fi
echo 'Rejected a changed inventory.'
