#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")"
export SOURCE_DATE_EPOCH=1798243200
for script in draw.py mono.py; do
  uv run --no-project --python "${FONT_PYTHON:-../../../pyenv/bin/python}" python "$script"
done
