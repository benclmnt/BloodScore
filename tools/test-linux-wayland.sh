#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Test Studio's native Wayland clipboard in a private compositor, including keyboard shortcuts.
set -euo pipefail
if [[ $# != 1 || ! -f $1 ]]; then
  echo 'usage: test-linux-wayland.sh /path/to/vtest/scores/accidental-1.mscx' >&2
  exit 2
fi
root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
studio=$root/../app/studio/studio
if [[ -d $root/bin ]]; then studio=$root/bin/bloodscore; fi
studio=${STUDIO:-$studio}
for tool in "$studio" sway wl-copy wl-paste wtype timeout; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done

# Never send keys or clipboard requests to the caller's session. Only accept a
# socket created in the new runtime directory. Keep Studio's preferences private too.
work=$(mktemp -d /tmp/bloodscore-wayland.XXXXXXXX)
pids=()
cleanup() {
  if [[ $1 != 0 ]]; then cat "$work"/*.log >&2 || true; fi
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  done
  rm -rf "$work"
}
trap 'cleanup "$?"' EXIT
unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SWAYSOCK I3SOCK DBUS_SESSION_BUS_ADDRESS
unset XDG_CONFIG_HOME XDG_CACHE_HOME XDG_DATA_HOME XDG_STATE_HOME
export HOME=$work XDG_RUNTIME_DIR=$work
cp -- "$1" "$work/score.mscx"
printf '%s\n' 'xwayland disable' 'output * mode 1440x900' > "$work/sway.conf"
WLR_BACKENDS=headless WLR_RENDERER=pixman sway -c "$work/sway.conf" > "$work/sway.log" 2>&1 &
server=$!
pids+=("$server")
for ((i=0; i<100; i++)); do
  for socket in "$work"/wayland-*; do
    if [[ -S $socket ]]; then export WAYLAND_DISPLAY=$socket; break 2; fi
  done
  kill -0 "$server" 2>/dev/null || break
  sleep .1
done
[[ -n ${WAYLAND_DISPLAY:-} ]] || { echo 'No private Wayland socket' >&2; exit 1; }

"$studio" --trace "$work/score.mscx" > "$work/studio.log" 2>&1 &
app=$!
pids+=("$app")
for ((i=0; i<200; i++)); do
  if grep -q 'window open' "$work/studio.log"; then break; fi
  kill -0 "$app" 2>/dev/null || break
  sleep .1
done
grep -q 'window open' "$work/studio.log" || { echo 'Studio did not open' >&2; exit 1; }

# Select the music, add staff text, paste, type one more letter and copy it
# all back. A stale selection cannot pass even if Studio never handled Ctrl+C.
printf %s 'Étude' > "$work/input"
wl-copy --foreground --type 'text/plain;charset=utf-8' < "$work/input" &
pids+=("$!")
sleep .5
# On a headless seat wtype creates the first keyboard. Allow Studio to
# receive wl_keyboard.enter even when software rendering slows the first frames.
timeout 10 wtype -s 1500 -M ctrl -k a -s 300 -k t -m ctrl -s 800 -M ctrl -k v -m ctrl \
  -s 500 -k x -s 500 -M ctrl -k a -s 300 -k c -m ctrl
for ((i=0; i<30; i++)); do
  sleep .1
  timeout 3 wl-paste --no-newline > "$work/output"
  if printf %s 'Étudex' | cmp -s - "$work/output"; then break; fi
done
printf %s 'Étudex' | cmp - "$work/output"
echo 'Wayland clipboard passed UTF-8 paste, editing and copy'
