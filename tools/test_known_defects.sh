#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# compare.sh never hides a difference that the user hasn't approved. No scores or reference install needed.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export MSCORE="$tmp/ref" BSCORE="$tmp/ours" DEFECTS="$tmp/defects.txt"
. "$(dirname "${BASH_SOURCE[0]}")/compare.sh"
# Each writes a file whose second beam differs between the two ("beam"), a line besides ("other"), or nothing ("same").
cat > "$MSCORE" <<'SH'
#!/usr/bin/env bash
while [ "$1" != -o ]; do shift; done
kind=$(cat "$3"); tool=${0##*/}
[ "$kind" = same ] && tool=both
echo '<note>' > "$2"
echo "  <beam number=\"2\">$tool</beam>" >> "$2"
[ "$kind" != other ] || echo "  <pitch>$tool</pitch>" >> "$2"
SH
chmod +x "$MSCORE"; cp "$MSCORE" "$BSCORE"
FMT=musicxml REF="$tmp/r" CUR="$tmp/c" DIFF="$tmp/d"
mkdir "$REF" "$CUR" "$DIFF"
for kind in same beam other; do printf %s "$kind" > "$tmp/$kind.mscx"; done

# expect VERDICT KIND FORMATS DECISION: the line that compare.sh prints for the score KIND, listed like that.
expect() {
  local got; printf '%s\t%s\t%s\t%s\t%s\n' "$(shasum "$tmp/$2.mscx" | cut -c1-10)" "$3" "$2.mscx" "$4" "the reason" > "$DEFECTS"
  got="$(one "$tmp/$2.mscx")"
  [[ "$got" = "$1 "* ]] || { echo "$2, $3, '$4': want $1, got: $got" >&2; exit 1; }
  [ "$1" = PASS ] || [[ "$got" = *"the reason"* ]] || [ "$4" = "$yes" ] || { echo "no reason: $got" >&2; exit 1; }
}
yes='approved (user, 2026-12-25)'
expect SKIP beam musicxml "$yes"
expect SKIP beam 'mid,*' "$yes"
expect PASS beam musicxml:innerbeams "$yes"
expect FAIL other musicxml:innerbeams "$yes"
# A pending one is a failure, but for a score that matches.
expect FAIL beam musicxml pending
expect FAIL beam '*' pending
expect FAIL beam musicxml:innerbeams pending
expect FAIL other musicxml:innerbeams pending
expect PASS same musicxml pending
# Whatever isn't exactly the user's approval is pending.
decided() { printf '0123456789\tmusicxml\tx.mscx\t%s\tthe reason\n' "$1" > "$DEFECTS"; defect 0123456789; }
[ "$(decided "$yes")" = $'approved\t\tthe reason' ]
for no in pending '' approved 'approved (user)' 'approved (2026-12-25)' 'approved (fixer, 2026-12-25)' "not $yes" "$yes?"; do
  [ "$(decided "$no")" = $'pending\t\tthe reason' ] || { echo "'$no' counts as approved" >&2; exit 1; }
done
# A line from before the field, its reason in the field's place, and an entry for another format.
printf '%s\tmusicxml\tbeam.mscx\tMuseScore is wrong (user, 2026-12-25)\n' "$(shasum "$tmp/beam.mscx" | cut -c1-10)" > "$DEFECTS"
[[ "$(one "$tmp/beam.mscx")" = "FAIL "* ]] || { echo 'a line without the field hides a difference' >&2; exit 1; }
printf '%s\tmid\tbeam.mscx\t%s\tthe reason\n' "$(shasum "$tmp/beam.mscx" | cut -c1-10)" "$yes" > "$DEFECTS"
[[ "$(one "$tmp/beam.mscx")" = "FAIL "* ]] || { echo 'an entry for mid hides a musicxml difference' >&2; exit 1; }
echo ok
