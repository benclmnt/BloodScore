#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Generate just the rehearsal files in a private copy of the workspace.
set -euo pipefail
src=$(cd "$(dirname "$0")/../../.." && pwd)
[[ "$PWD" != "$src" && -f .desktop-rehearsal && ($1 = 9 || $1 = 10) ]]
fixture=$src/tools/update/desktop
cp "$fixture/drive.blood" app/studio/
cp "$fixture/release.blood" pkg/update/
sed "s/^const VERSION: str = .*/const VERSION: str = \"0.1.$1\"/" "$src/app/studio/state.blood" >app/studio/state.blood
sed "s/^pub fn distribution().*/pub fn distribution() -> Option<Distribution> { .Some(Distribution { installed: Version { major: 0, minor: 1, patch: $1 }, key: std.crypto.ed25519_public([17u8; 32]) }) }/" "$src/pkg/update/use.blood" >pkg/update/use.blood
sed -e 's/provide { Disconnected }/provide { update.Fixture }/' -e 's/serve(h: UpdateHost, pipe: UpdatePipe) needs { /serve(h: UpdateHost, pipe: UpdatePipe) needs { std.sys.Env, /' "$src/app/studio/update_worker.blood" >app/studio/update_worker.blood
sed -e 's/{ h.serve(pipe) }/{ provide { std.sys.Env.Snapshot } { h.serve(pipe) } }/' \
    -e '/if !life.accept(launch)/i\
        if !launch.rolled_back() \&\& std.sys.Env.var("FAIL_TRIAL").is_some() { return 1 }
'   -e '/g.app.after_confirmation(restored/a\
        if args.launch.is_some() { return if g.app.check_reopen(launch.rolled_back()) { 0 } else { 1 } }
'   -e '/if g.app.ready_for_handoff()/i\
        if g.app.rehearse() { up.again = true; up.draw = true }
' "$src/app/studio/main.blood" >app/studio/main.blood
