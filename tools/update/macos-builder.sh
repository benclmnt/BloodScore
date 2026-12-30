#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Source on a fresh hosted Mac for either draft packaging or rehearsal.
set -euo pipefail
archive="$RUNNER_TEMP/blood.tar.gz"
curl -fsSL https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-macos-arm64.tar.gz -o "$archive"
echo "d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566  $archive" | shasum -a 256 -c -
mkdir "$RUNNER_TEMP/blood"
tar -xzf "$archive" -C "$RUNNER_TEMP/blood"
export PATH="$RUNNER_TEMP/blood:$PATH"
export BLOOD_PKG_CACHE="$RUNNER_TEMP/bloodscore-pkgs"
blood pkg fetch
