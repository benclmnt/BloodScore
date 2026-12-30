#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Source from the offline inventory and manual upgrade checks. Keep the
# mount recorded until detach succeeds, including on a failed verification.
update_volume=
mount_update_image() {
    local image=$1 point=$2 expected=$3 plist id version
    [[ -z $update_volume && ! -e $point && ! -L $point ]] || exit 1
    hdiutil attach -readonly -nobrowse -noautoopen -mountpoint "$point" "$image" >&2
    update_volume=$point
    plist="$point/BloodScore.app/Contents/Info.plist"
    id=$(plutil -extract CFBundleIdentifier raw "$plist")
    version=$(plutil -extract CFBundleShortVersionString raw "$plist")
    if [[ $id != org.bloodscore.studio || $version != "$expected" ]]; then
        echo "Expected org.bloodscore.studio $expected, found $id $version" >&2
        exit 1
    fi
    codesign --verify --deep --strict "$point/BloodScore.app"
}

detach_update_image() {
    if [[ -n $update_volume ]]; then
        hdiutil detach "$update_volume" >&2 || { echo "Could not detach $update_volume" >&2; return 1; }
        update_volume=
    fi
}
