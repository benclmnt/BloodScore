#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Generate just the rehearsal files in a private copy of the workspace.
set -euo pipefail
src=$(cd "$(dirname "$0")/../../.." && pwd)
# A failed standalone [[ ... ]] does not trigger errexit in Bash 3.2.
if [[ "$PWD" -ef "$src" || ! -f .desktop-rehearsal || $# != 1 || ($1 != 3 && $1 != 4) ]]; then
    echo 'Run instrumentation only in a marked disposable copy for patch 3 or 4.' >&2
    exit 2
fi
fixture=$src/tools/update/desktop
cp "$fixture/drive.blood" app/studio/
cp "$fixture/release.blood" pkg/update/
tools/version.sh "0.1.$1"
# Keep the distribution and version parser identical to release builds.
# Substitute only the test identity and platform permissions.
key=$(cat "$src/tools/update/fixture-public")
[[ $key =~ ^[0-9a-f]{64}$ ]] || exit 1
sed -e "s/^const RELEASE_KEY: .*/const RELEASE_KEY: str = \"$key\"/" \
    -e 's/^const LINUX: .*/const LINUX: Delivery = .Install/' \
    -e 's/^const WINDOWS: .*/const WINDOWS: Delivery = .Install/' \
    -e 's/^const MAC: .*/const MAC: Delivery = .Notice/' \
    pkg/update/identity.blood >identity.tmp
mv identity.tmp pkg/update/identity.blood
sed -e 's/provide { Disconnected }/provide { update.Fixture }/' \
    -e 's/serve(h: UpdateHost, pipe: UpdatePipe) needs { /serve(h: UpdateHost, pipe: UpdatePipe) needs { std.sys.Env, /' \
    "$src/app/studio/update_worker.blood" >app/studio/update_worker.blood
sed -e 's/{ h.serve(pipe) }/{ provide { std.sys.Env.Snapshot } { h.serve(pipe) } }/' \
    -e '/let restored = g.app.restore_startup/i\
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
