#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Print the version of this release, or set it: tools/version.sh [X.Y.Z | --public-key]
# `VERSION` in pkg/update/identity.blood is the definition. Blood takes the version of a Windows program's file from its
# package.blood, which can't refer to a constant, so this keeps those two the same and refuses to go on if they aren't.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source=pkg/update/identity.blood
packages="app/bscore/package.blood app/studio/package.blood"
key=$(sed -n 's/^const RELEASE_KEY: str = "\(.*\)"$/\1/p' "$source")
[[ $key =~ ^[0-9a-f]{64}$ ]] || { echo "version.sh: invalid release key" >&2; exit 1; }
if [[ $# == 1 && $1 == --public-key ]]; then echo "$key"; exit; fi
# Use the same canonical unsigned components as the signed release tag.
release_number() {
  local part
  [[ $1 =~ ^(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,9})$ ]] || return 1
  for part in "${BASH_REMATCH[@]:1}"; do
    (( part <= 4294967295 )) || return 1
  done
}
if [[ $# -gt 0 ]]; then
  [[ $# = 1 ]] && release_number "$1" || { echo "usage: tools/version.sh [X.Y.Z | --public-key]" >&2; exit 2; }
  sed -i.old "s/^pub const VERSION: str = \".*\"$/pub const VERSION: str = \"$1\"/" "$source"
  sed -i.old "s/^    version: \".*\"$/    version: \"$1\"/" $packages
  for f in $source $packages; do rm "$f.old"; done
fi
version=$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' "$source")
release_number "$version" || { echo "version.sh: no VERSION in $source" >&2; exit 1; }
for f in $packages; do
  grep -qxF "    version: \"$version\"" "$f" || { echo "version.sh: $f isn't at $version, set both with tools/version.sh $version" >&2; exit 1; }
done
echo "$version"
