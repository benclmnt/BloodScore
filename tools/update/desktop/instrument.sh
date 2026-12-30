#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Generate just the rehearsal files in a private copy of the workspace.
set -euo pipefail
src=$(cd "$(dirname "$0")/../../.." && pwd)
[[ "$PWD" != "$src" && -f .desktop-rehearsal && ($1 = 9 || $1 = 10) ]]
fixture=$src/tools/update/desktop
cp "$fixture/drive.blood" app/studio/
cp "$fixture/release.blood" pkg/update/
tools/version.sh "0.1.$1"
sed "s/^pub fn distribution().*/pub fn distribution() -> Option<Distribution> { .Some(Distribution { installed: Version { major: 0, minor: 1, patch: $1 }, key: std.crypto.ed25519_public([17u8; 32]) }) }/" "$src/pkg/update/use.blood" >pkg/update/use.blood
sed -e 's/provide { Disconnected }/provide { update.Fixture(closed) }/' \
    -e 's/serve(h: UpdateHost, pipe: UpdatePipe) needs { /serve(h: UpdateHost, pipe: UpdatePipe, closed: std.sync.Channel<bool>) needs { std.sys.Env, /' \
    "$src/app/studio/update_worker.blood" >app/studio/update_worker.blood
sed -e '/let updater = fork/i\
            let closed: std.sync.Channel<bool> = std.sync.Channel.new(0)\
            defer std.sync.Channel.release(move closed)
'   -e 's/{ h.serve(pipe) }/{ provide { std.sys.Env.Snapshot } { h.serve(pipe, closed) } }/' \
    -e '/pipe.stop()/a\
            let _ = closed.send(true)
'   -e '/let restored = g.app.restore_startup/i\
        if !launch.rolled_back() \&\& std.sys.Env.var("SCENARIO") == .Some("changed") \&\& !change_project() { return 1 }
'   -e '/if !life.accept(launch)/i\
        if !g.app.prompts.is_empty() { return 1 }\
        if !launch.rolled_back() \&\& std.sys.Env.var("SCENARIO") == .Some("restored") {\
            if g.app.check_reopen(false, "trial") { std.sys.Stdio.eprintln("desktop action force rollback") }\
            return 1\
        }
'   -e '/g.app.after_confirmation(restored/a\
        if args.launch.is_some() { return if g.app.check_reopen(launch.rolled_back()) { 0 } else { 1 } }
'   -e '/let g = Stage.new(hidden, args.trace)/a\
    let rehearsal: Rehearsal = .Start
'   -e '/if g.app.ready_for_handoff()/i\
        if std.sys.Env.var("SCENARIO") == .Some("retry") { return if g.app.docs.is_empty() \&\& g.app.defer_changed() { 0 } else { 1 } }\
        if g.app.rehearse(mut rehearsal) ?? return 1 { up.again = true; up.draw = true }
' "$src/app/studio/main.blood" >app/studio/main.blood
if [[ ${2:-} == windows ]]; then
    cp "$fixture/windows.blood" pkg/update/rehearsal.blood
    sed -i.old 's/a.ready = build.client.staged(build.system) ?? .None/a.ready = .Some(build.client.rehearsal_offer() ?? return 1)/' app/studio/main.blood
    rm app/studio/main.blood.old
    grep -q 'build.client.rehearsal_offer()' app/studio/main.blood
fi
