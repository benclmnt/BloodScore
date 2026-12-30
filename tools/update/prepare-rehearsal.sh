#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Only the manually dispatched jobs on disposable GitHub runners build a
# numbered candidate before the version bump. Never used for publication.
set -euo pipefail
[[ ${RUNNER_ENVIRONMENT:-} == github-hosted && ${GITHUB_EVENT_NAME:-} == workflow_dispatch ]] || exit 1
case $(tools/version.sh) in
    0.1.2) tools/version.sh 0.1.3 ;;
    0.1.3) ;;
    *) echo 'Expected the 0.1.3 candidate branch' >&2; exit 1 ;;
esac
case $(uname -s) in
    Linux) archive=BloodScore-studio-0.1.2-x86_64-linux-gnu.tar.gz ;;
    MINGW*|MSYS*) archive=BloodScore-windows-x64.zip ;;
    *) exit 2 ;;
esac
mkdir published
curl -fsSL "https://github.com/benclmnt/BloodScore/releases/download/v0.1.2/$archive" -o "published/$archive"
