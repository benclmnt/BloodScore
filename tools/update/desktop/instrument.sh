#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Generate just the rehearsal files in a private copy of the workspace.
set -euo pipefail
src=$(cd "$(dirname "$0")/../../.." && pwd)
# A failed standalone [[ ... ]] does not trigger errexit in Bash 3.2.
if [[ "$PWD" -ef "$src" || ! -f .desktop-rehearsal || $# != 1 || ($1 != 3 && $1 != 4 && $1 != package) ]]; then
    echo 'Run instrumentation only in a marked disposable copy for a test package or patch 3 or 4.' >&2
    exit 2
fi
fixture=$src/tools/update/desktop
# Keep the distribution and version parser identical to release builds.
# Check the fixture identity before any executable can start.
key=$(cat "$src/tools/update/fixture-public")
[[ $key =~ ^[0-9a-f]{64}$ ]] || exit 1
sed -e "s/^const RELEASE_KEY: .*/const RELEASE_KEY: str = \"$key\"/" \
    pkg/update/identity.blood >identity.tmp
mv identity.tmp pkg/update/identity.blood
[[ $(tools/version.sh --public-key) == "$key" ]] || exit 1
# The manual migration opens the real editor with --shot. Only the
# identity changes. It has no scripted driver or local feed.
if [[ $1 == package ]]; then exit 0; fi
tools/version.sh "0.1.$1"
cp "$fixture/drive.blood" app/studio/
cp "$fixture/release.blood" pkg/update/transport.blood
# Interpolations in the generated entry point belong to Blood.
# shellcheck disable=SC2016
sed -e '/^pub fn main() -> u8 {/a\
    let fixture = provide { std.sys.SystemEnv } { update.desktop_fixture() ?? return 1 }
'   -e 's/update.DesktopNetwork }/update.DesktopNetwork(fixture) }/' \
    -e '/let argv = std.os.args()/a\
        std.sys.Stdio.eprintln("desktop entry ${update.VERSION} (${argv.len()} arguments)")
'   -e '/let host = update_host(args, life)/a\
    std.sys.Stdio.eprintln("desktop worker ${host.is_some()}")
'   -e '/mark(args.trace, began, "fonts registered")/a\
    std.sys.Stdio.eprintln("desktop fonts registered")
'   -e '/r.with_window(.Main) { mut w => up = g.keep_up/i\
        if !r.is_open(.Main) { std.sys.Stdio.eprintln("desktop window did not open"); return 1 }\
        if !g.started { std.sys.Stdio.eprintln("desktop window opened") }
'   -e '/r.with_window(.Main) { mut w => up = g.keep_up/a\
        if up.fitted { std.sys.Stdio.eprintln("desktop fitted ${g.app.docs.len()} documents") }
' \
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
