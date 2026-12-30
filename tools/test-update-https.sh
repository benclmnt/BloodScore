#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Only this disposable test workspace links the experimental HTTP and TLS packages.
# Prefetch its pinned test dependencies with blood pkg fetch before going offline.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/update-https.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/update"
cp "$root"/tools/update/https/{workspace.blood,package.lock} "$work/"
cp "$root"/pkg/update/*.blood "$work/update/"
cp "$root"/tools/update/https/update/*.blood "$work/update/"
if [[ $# == 2 ]]; then
    # No production key or input URL. Only the two fixture-signed drafts.
    for dir in "$@"; do [[ -d $dir ]] || exit 2; done
    ln -s "$(cd "$1" && pwd)" "$work/previous"
    ln -s "$(cd "$2" && pwd)" "$work/candidate"
    cp "$root/tools/update/https/draft_tests.blood" "$work/update/"
    cd "$work"
    blood test --frozen --timeout 300 -k 'loopback HTTPS draft'
elif [[ $# == 0 ]]; then
    cd "$work"
    blood test --frozen -k 'loopback HTTPS'
else
    echo 'usage: tools/test-update-https.sh [PREVIOUS_FIXTURE NEXT_FIXTURE]' >&2
    exit 2
fi
