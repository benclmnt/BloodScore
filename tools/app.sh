#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the Mac app and a disk image of it: tools/app.sh [OUT.app]   (default out/BloodScore.app, and out/BloodScore.dmg)
# Signed for this Mac only, unless SIGN_ID names an identity ("Developer ID Application: ..."). With NOTARY_PROFILE too (what
# `xcrun notarytool store-credentials` keeps a login under), Apple checks both, and the answer is stapled to them.
# Holds the studio, `bscore`, the fonts, the MS Basic sound bank and icons, so it runs from any folder.
# It offers to open every format the studio reads; a MuseScore that is installed stays the owner of its own.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
id=org.bloodscore.studio
app="${1:-$ROOT/out/BloodScore.app}"
[[ "$app" == *.app ]] || { echo "app.sh: $app must end in .app" >&2; exit 2; }
mkdir -p "$(dirname "$app")"
app="$(cd "$(dirname "$app")" && pwd)/$(basename "$app")"
if [ -e "$app" ] && [ "$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist" 2>/dev/null)" != "$id" ]; then
  echo "app.sh: $app is something else, not replaced" >&2; exit 2
fi
if [ ! -e "$app" ] && [ -e "${app%.app}.dmg" ]; then echo "app.sh: ${app%.app}.dmg is there without its app, not replaced" >&2; exit 2; fi
# Neither `sips` nor the app itself, which has to show a score below, can draw then.
[ "$(stat -f %Su /dev/console)" != root ] || { echo "app.sh: nobody is logged in at this Mac, so the app can't be tried; $app is as it was" >&2; exit 1; }
share="$REFERENCE/src/share"
work="$(mktemp -d "$(dirname "$app")/.app.XXXXXX")"
trap 'rm -rf "$work"' EXIT
new="$work/$(basename "$app")"; res="$new/Contents/Resources"
mkdir -p "$new/Contents/MacOS" "$res/sound"
cd "$ROOT"
# One after the other: at the same time, one of them failed now and then.
for bin in bscore studio; do
  blood build $bin.main -o "$new/Contents/MacOS/$bin" || { echo "app.sh: $bin did not build, $app is as it was" >&2; exit 1; }
done
cp -R app/studio/assets "$res/assets"
cp -R pkg/draw/fonts "$res/fonts"
cp LICENSE LICENSE-MIT NOTICE pkg/synth/OPUS-LICENSE "$res/"
cp "$share/sound/MS Basic.sf3" "$share/sound/MS Basic_License.md" "$res/sound/"
icon() { # SVG, name
  local n set="$work/$2.iconset"
  mkdir "$set"
  for n in 16 32 128 256 512; do
    sips -s format png -z $n $n "$1" --out "$set/icon_${n}x$n.png" >/dev/null
    sips -s format png -z $((2 * n)) $((2 * n)) "$1" --out "$set/icon_${n}x$n@2x.png" >/dev/null
  done
  iconutil -c icns "$set" -o "$res/$2.icns"
}
cp design/logo/downbeat/AppIcon.icns "$res/AppIcon.icns"
icon app/studio/document.svg Document
version="$(sed -n 's/^const VERSION: str = "\(.*\)"$/\1/p' app/studio/state.blood)"
[ -n "$version" ] || { echo "app.sh: no VERSION in app/studio/state.blood" >&2; exit 1; }

# The formats come from the studio's own list.
exts="$(sed -n 's/^const OPEN_TYPES: str = "\(.*\)"$/\1/p' app/studio/main.blood)"
[ -n "$exts" ] || { echo "app.sh: no OPEN_TYPES in app/studio/main.blood" >&2; exit 1; }
own() { # extension, name: a type of MuseScore's
  cat <<X
<dict><key>UTTypeIdentifier</key><string>org.musescore.$1</string><key>UTTypeDescription</key><string>$2</string>
<key>UTTypeConformsTo</key><array><string>public.data</string><string>public.content</string></array>
<key>UTTypeTagSpecification</key><dict><key>public.filename-extension</key><array><string>$1</string></array></dict></dict>
X
}
opens() { # name, 1 if it is a type of MuseScore's, extensions...
  local name="$1" own="$2" x; shift 2
  echo "<dict><key>CFBundleTypeName</key><string>$name</string><key>CFBundleTypeRole</key><string>Editor</string>"
  echo "<key>LSHandlerRank</key><string>Alternate</string><key>CFBundleTypeIconFile</key><string>Document</string>"
  [ -z "$own" ] || echo "<key>LSItemContentTypes</key><array><string>org.musescore.$1</string></array>"
  echo "<key>CFBundleTypeExtensions</key><array>"
  for x; do echo "<string>$x</string>"; done
  echo "</array></dict>"
}
# What MuseScore calls them. A format without a name here is a "Music Score".
named() { # name, extensions: those of them that the studio reads
  local name="$1" x; local -a some=(); shift
  for x; do [[ " $left " != *" $x "* ]] || { some+=("$x"); left="${left/ $x / }"; }; done
  [ ${#some[@]} = 0 ] || opens "$name" "" "${some[@]}"
}
{
  cat <<X
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>$id</string>
<key>CFBundleName</key><string>BloodScore</string>
<key>CFBundleExecutable</key><string>studio</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>NSHumanReadableCopyright</key><string>Copyright © 2026 BloodScore contributors. GPL-3.0.</string>
<key>CFBundleVersion</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.music</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSPrincipalClass</key><string>NSApplication</string>
<key>UTImportedTypeDeclarations</key><array>
X
  own mscz "MuseScore File"; own mscx "MuseScore Uncompressed File"
  echo "</array><key>CFBundleDocumentTypes</key><array>"
  opens "MuseScore File" 1 mscz; opens "MuseScore Uncompressed File" 1 mscx
  left=" ${exts// /  } "; left="${left/ mscz / }"; left="${left/ mscx / }"
  named "MuseScore Backup File" "mscz~"
  named "Uncompressed MusicXML File" musicxml xml
  named "Compressed MusicXML File" mxl
  named "MEI File" mei
  named "MNX File" mnx json
  named "MIDI File" mid midi
  named "KAR File" kar
  named "Bagpipe player File" bww bmw
  named "Overture Musical Score" ove
  named "Score Writer Document" scw
  named "Capella File" cap
  named "Capella CapXML File" capx
  named "BIAB File" mgu sgu
  named "Guitar Pro File" gtp gp3 gp4 gp5 gpx gp
  named "PowerTab File" ptb
  named "TablEdit File" tef
  [ -z "${left// /}" ] || opens "Music Score" "" $left
  # These go into the folder for them.
  opens "Soundfont SF2" "" sf2; opens "Soundfont SF3" "" sf3
  echo "</array></dict></plist>"
} > "$new/Contents/Info.plist"
plutil -lint -s "$new/Contents/Info.plist"

# It uses nothing but frameworks of the system, isn't sandboxed and doesn't record, so the hardened runtime needs no exceptions.
sign() { codesign --force --options runtime $([ -z "${SIGN_ID:-}" ] && echo --timestamp=none || echo --timestamp) -s "${SIGN_ID:--}" "$@"; }
notarize() { # what to send, what to staple
  [ -n "${SIGN_ID:-}" ] && [ -n "${NOTARY_PROFILE:-}" ] || return 0
  xcrun notarytool submit "$1" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$2"
}
sign -i "$id.bscore" "$new/Contents/MacOS/bscore"
sign "$new"
codesign --verify --strict --deep "$new"
# It opens a score, or the app that is there stays.
try="$(find "$new/Contents/Resources/assets/templates" -name '*.msc[zx]' | sort | head -1)"
"$new/Contents/MacOS/studio" --shot "$work/try.png" "$try" && [ -s "$work/try.png" ] || { echo "app.sh: the app can't show $try, $app is as it was" >&2; exit 1; }
if [ -n "${NOTARY_PROFILE:-}" ]; then ditto -c -k --keepParent "$new" "$work/app.zip"; fi
notarize "$work/app.zip" "$new"

name="$(basename "$app" .app)"
mkdir "$work/disk"
cp -R "$new" "$work/disk/"
ln -s /Applications "$work/disk/Applications"
hdiutil create -quiet -volname "$name" -srcfolder "$work/disk" -fs HFS+ -format ULFO "$work/$name.dmg"
[ -z "${SIGN_ID:-}" ] || sign "$work/$name.dmg"
notarize "$work/$name.dmg" "$work/$name.dmg"

rm -rf "$app"; mv "$new" "$app"
mv -f "$work/$name.dmg" "${app%.app}.dmg"
echo "$app ($(du -sh "$app" | cut -f1)), ${app%.app}.dmg ($(du -h "${app%.app}.dmg" | cut -f1))"
