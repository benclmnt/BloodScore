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
key=$("$signer" keygen "$work/key")
if "$signer" sign "$packages" "$records" "$digest" "$key" "$work/key/seed" 2>"$work/rejection"; then
  echo 'Signed an uncertified tarball' >&2
  exit 1
fi
final="$work/final"
digest=$("$signer" seal-linux "$packages" "$records" "$digest" "$key" "$work/key/seed" "$final")
echo "Final manifest SHA-256 $digest"
packages=$final
records=$final
"$signer" sign "$packages" "$records" "$digest" "$key" "$work/key/seed"
"$signer" verify "$packages" "$records" "$key"
"$signer" rehearse "$packages" "$records" "$key" "$work/rehearsal"
printf 'x' >> "$records/BloodScore.dmg.inventory"
if "$signer" verify "$packages" "$records" "$key" 2>"$work/rejection"; then
  echo 'Accepted a changed inventory' >&2
  exit 1
fi
echo 'Rejected a changed inventory.'
