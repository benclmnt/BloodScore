#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Print the version of this release, or set it: tools/version.sh [X.Y.Z]
# `VERSION` in app/bscore/version.blood is the definition. Blood takes the version of a Windows program's file from its
# package.blood, which can't refer to a constant, so this keeps those two the same and refuses to go on if they aren't.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source=app/bscore/version.blood
packages="app/bscore/package.blood app/studio/package.blood"
if [[ $# -gt 0 ]]; then
  [[ $# = 1 && $1 =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "usage: tools/version.sh [X.Y.Z]" >&2; exit 2; }
  sed -i.old "s/^pub const VERSION: str = \".*\"$/pub const VERSION: str = \"$1\"/" "$source"
  sed -i.old "s/^    version: \".*\"$/    version: \"$1\"/" $packages
  for f in $source $packages; do rm "$f.old"; done
fi
version=$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' "$source")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "version.sh: no VERSION in $source" >&2; exit 1; }
for f in $packages; do
  grep -qxF "    version: \"$version\"" "$f" || { echo "version.sh: $f isn't at $version, set both with tools/version.sh $version" >&2; exit 1; }
done
echo "$version"
