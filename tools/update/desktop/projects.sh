# shellcheck shell=bash
# SPDX-License-Identifier: MIT
# Both desktop runners start from the same inputs and check the original
# files and the bytes captured after each explicit save before handoff.
prepare_windows_profile() {
    # Registering the stable launcher can make it look like a different
    # default app to the versioned editor. Nobody can answer that native
    # dialog on CI. Only the unrelated file association question is settled.
    mkdir "$1/BloodScore"
    printf '%s\n' '{"asked_default":true}' >"$1/BloodScore/studio.json"
}

use_windows_profile() {
    HOME=$(cygpath -m "$1")
    APPDATA=$(cygpath -w "$1")
    export HOME APPDATA USERPROFILE="$APPDATA" LOCALAPPDATA="$APPDATA"
}

prepare_projects() {
    local mode=$1 dir=$2
    local second=Second.mscz
    if [[ $mode == tabs ]]; then second="$(dirname "${BASH_SOURCE[0]}")/Import.musicxml"; fi
    cp First.mscz "$second" "$dir/"
    if [[ $mode == saved || $mode == restored ]]; then cp Second.mscz "$dir/original"; fi
    # The two runners pass these arguments to Studio.
    # shellcheck disable=SC2034
    projects=("$dir/First.mscz" "$dir/${second##*/}")
}

check_projects() {
    local mode=$1 dir=$2
    cmp First.mscz "$dir/First.mscz"
    case $mode in
        tabs)
            cmp "$(dirname "${BASH_SOURCE[0]}")/Import.musicxml" "$dir/Import.musicxml"
            cmp "$dir/import-saved" "$dir/Edited.mscz"
            cmp "$dir/duet-saved" "$dir/Duet.mscz"
            ;;
        saved|restored)
            [[ -s $dir/saved ]] || exit 1
            if cmp -s Second.mscz "$dir/saved"; then echo "Save left the original project unchanged" >&2; exit 1; fi
            cmp "$dir/saved" "$dir/Second.mscz"
            ;;
        changed) cmp First.mscz "$dir/Second.mscz" ;;
        *) cmp Second.mscz "$dir/Second.mscz" ;;
    esac
}
