#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Compare a complete list against the filenames chosen by the release tool.
# Never pass a path from a checksum record to shasum.
set -euo pipefail
export LC_ALL=C
expected=$1 directory=$2
shift 2
[[ $# -gt 0 ]] || exit 2
actual=$(cd "$directory" && shasum -a 256 -- "$@" | sort)
# Git Bash writes '*' for binary input. On the Mac both modes read the
# same bytes. Only the mode column can differ, even for a mixed list.
sed -E 's/^([0-9a-f]{64}) \*/\1  /' <"$expected" | sort | diff -u - <(printf '%s\n' "$actual")
