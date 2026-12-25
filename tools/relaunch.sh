#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# tools/relaunch.sh NAME ENGINE ROLE: move a running worker onto the current tools/worker.sh without interrupting it.
# Kills only the old loop (bash parses a script once, so a running loop never picks up edits); the agent session it
# started keeps running to its end. Then waits for that agent to exit and runs the new loop in its place.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
main() {
  local name="${1:?usage: relaunch.sh NAME ENGINE ROLE}" engine="${2:?}" role="${3:?}" loop agents a
  loop="$(pgrep -f "tools/worker.sh $name $engine $role\$" | head -1)"
  if [ -n "$loop" ]; then
    agents="$(pgrep -P "$loop")"
    kill -9 "$loop"
    echo "stopped old loop $loop; waiting for its session ($agents) to end"
    for a in $agents; do while kill -0 "$a" 2>/dev/null; do sleep 30; done; done
  fi
  exec "$ROOT/tools/worker.sh" "$name" "$engine" "$role"
}
main "$@"; exit
