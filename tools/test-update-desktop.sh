#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Linux x86-64, Git Bash or headless macOS. Use the desktop CI dependencies and an unprivileged
# disposable environment. The scripted editor uses a local feed. The
# manual migration uses the normal editor with the fixture identity.
set -euo pipefail
target=
package=false
if [[ ${1:-} == --windows-package ]]; then
    [[ $# == 1 && $(uname -s) == MINGW* ]] || exit 2
    package=true
elif [[ ${1:-} == --check ]]; then
    [[ $# == 2 && -n $2 ]] || exit 2
    target=$2
else
    case $(uname -s) in
        Darwin) [[ $# == 0 && $(id -u) != 0 ]] || exit 1 ;;
        Linux) [[ $# == 0 && $(uname -m) == x86_64 && $(id -u) != 0 ]] || exit 1 ;;
        MINGW*) [[ $# == 1 && -s $1 ]] || exit 1 ;;
        *) exit 2 ;;
    esac
fi
cache=${BLOOD_PKG_CACHE:-}
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
fixture="$ROOT/tools/update/desktop"
work=$(mktemp -d "${TMPDIR:-/tmp}/desktop.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
cd "$ROOT"
git ls-files -z app pkg workspace.blood package.lock LICENSE LICENSE-MIT NOTICE design/logo/downbeat tools |
    tar -cf - --null -T - | tar -C "$work" -xf -
cd "$work"
# Give tools/env.sh a local root and keep the reference checkout outside it.
git init -q
export REFERENCE
touch .desktop-rehearsal
umask 022
if [[ $(uname -s) == MINGW* && -z $cache ]]; then unset BLOOD_PKG_CACHE; fi
if [[ $package == true ]]; then
    bash "$fixture/instrument.sh" package
    pwsh -NoProfile -File tools/app-windows.ps1 -Reference "$REFERENCE" -Out "$ROOT/out/BloodScore-windows-x64.zip"
    exit
fi
if [[ -n $target ]]; then
    # Check the real entry point and both disposable versions with the
    # requested platform's services, without linking or starting a GUI.
    for build in production 3 4; do
        if [[ $build != production ]]; then bash "$fixture/instrument.sh" "$build"; fi
        echo "Checking Studio $build on $target"
        blood build --dev --frozen studio.main --target "$target" --emit ir -o "$build.ll"
    done
    exit
fi
cp "$REFERENCE/src/vtest/scores/accidental-11.mscz" First.mscz
cp "$REFERENCE/src/vtest/scores/accidental-12.mscz" Second.mscz
install_feed_tests() {
    cp "$fixture/tar.blood" pkg/update/desktop_tar.blood
    cp "$fixture/package_tests.blood" pkg/update/desktop_tests.blood
}
if [[ $(uname -s) == Darwin ]]; then
    bash "$fixture/instrument.sh" 3
    # The notice test runs headlessly. Also check the instrumented entry
    # point used by the two packaged builds, including its worker services.
    blood check --frozen studio.main
    install_feed_tests
    cp "$fixture/mac_tests.blood" app/studio/desktop_tests.blood
    blood test --frozen pkg/update/desktop_tests.blood -k 'sign the notice rehearsal feed'
    bash "$fixture/notice.sh"
    exit
fi
if [[ $# == 1 ]]; then
    bash "$fixture/windows.sh" "$1"
    exit
fi
for patch in 3 4; do
    bash "$fixture/instrument.sh" "$patch"
    app="BloodScore-studio-0.1.$patch-x86_64-linux-gnu"
    tools/app-linux.sh --studio
    tar -xzf "out/$app.tar.gz" -C out
done
install_feed_tests
blood test --frozen pkg/update/desktop_tests.blood -k 'seal both tarballs' --timeout 300
# Compare each installation against a fresh extraction of the sealed bytes.
tar -xzf installed.tar.gz
tar -xzf feed/47
xvfb-run -a bash "$fixture/run.sh"
