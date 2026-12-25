#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Verify the files of each timed run, not a subsequent clean re-export.
set -euo pipefail
bench="$(dirname "${BASH_SOURCE[0]}")/bench.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export MSCORE="$tmp/ref" BSCORE="$tmp/ours"
cat > "$MSCORE" <<'SH'
#!/usr/bin/env bash
set -eu
role=${0##*/}
if [ "$3" = --score-meta ]; then echo '{"pages":2}'; exit; fi
base=${4%.*}
score=$5
state="$0.$score"
echo run >> "$state"
run=$(wc -l < "$state" | tr -d ' ')
first=one; second=two
case "$role:$score:$run" in
  ours:early:1) first=wrong ;;
  ours:late:2|ref:unstable:2) second=wrong ;;
  ours:missing:2) echo one > "$base-1.svg"; exit ;;
  ours:empty:*) second='' ;;
  ours:extra:*) echo three > "$base-3.svg" ;;
  ours:failed:*) exit 1 ;;
esac
printf %s "$first" > "$base-1.svg"
printf %s "$second" > "$base-2.svg"
SH
chmod +x "$MSCORE"
ln -s "$MSCORE" "$BSCORE"

for score in early late unstable missing empty extra failed; do
  if "$bench" -n 2 svg "$score" > "$tmp/out" 2> "$tmp/err"; then
    echo "accepted $score" >&2; exit 1
  fi
  grep -q 'WRONG' "$tmp/err"
  # Just the column headers: no times or ratios for rejected output.
  [ "$(wc -l < "$tmp/out")" -eq 1 ]
done
# A bad row doesn't suppress later good rows, or lose the failure status.
if "$bench" -n 2 svg empty good > "$tmp/out" 2> "$tmp/err"; then exit 1; fi
grep -q '^good .*matches$' "$tmp/out"
[ "$(wc -l < "$tmp/ours.good")" -eq 2 ]
[ "$(wc -l < "$tmp/ref.good")" -eq 2 ]
"$bench" -n 1 load good | grep -q '^good .*matches$'
