#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Negative probes for compare.sh's PDF metadata check. No scores or reference install needed.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/compare.sh"
export LC_ALL=C
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# Two blank pages: only the second page's size or rotation changes. At 200 dpi
# 595 and 595.01 pt round to the same pixels, and a half turn has no visible effect.
blank() {
  local pdf=$'%PDF-1.4\n' xref=$'xref\n0 5\n0000000000 65535 f \n' obj entry n=0
  for obj in '/Type /Catalog /Pages 2 0 R' '/Type /Pages /Kids [3 0 R 4 0 R] /Count 2' \
      '/Type /Page /Parent 2 0 R /Resources <<>> /MediaBox [0 0 595 842]' \
      "/Type /Page /Parent 2 0 R /Resources <<>> /MediaBox [0 0 $1 842] /Rotate $2"; do
    printf -v entry '%010d 00000 n ' "${#pdf}"
    xref+="$entry"$'\n'
    pdf+="$((++n)) 0 obj << $obj >>"$'\nendobj\n'
  done
  printf '%s%strailer << /Size 5 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' "$pdf" "$xref" "${#pdf}"
}
blank 595 0 > "$tmp/ref.pdf"
blank 595.01 0 > "$tmp/width.pdf"
blank 595 180 > "$tmp/rotation.pdf"
pdf_same "$tmp/ref.pdf" "$tmp/ref.pdf"
for change in width rotation; do
  if same "$tmp/ref.pdf" "$tmp/$change.pdf"; then echo "missed page 2 $change" >&2; exit 1; fi
done
# Files differing only in a date still need a successful inspection. A failed
# pdfinfo can print matching metadata before reporting a read error.
cp "$tmp/ref.pdf" "$tmp/date.pdf"
printf '%% CreationDate: different\n' >> "$tmp/date.pdf"
same "$tmp/ref.pdf" "$tmp/date.pdf"
pdfinfo() { command pdfinfo "$@"; return 1; }
if same "$tmp/ref.pdf" "$tmp/date.pdf"; then echo 'ignored pdfinfo failure' >&2; exit 1; fi
