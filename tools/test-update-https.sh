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
cd "$work"
blood test --frozen -k 'loopback HTTPS'
