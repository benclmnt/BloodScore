#!/usr/bin/env bash
# Build the Mac app: tools/app.sh [OUT.app]   (default out/BloodScore.app)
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
cp LICENSE NOTICE "$res/"
cp "$share/sound/MS Basic.sf3" "$share/sound/MS Basic_License.md" "$res/sound/"
mkdir "$work/AppIcon.iconset"
for n in 16 32 128 256 512; do
  sips -s format png -z $n $n app/studio/icon.svg --out "$work/AppIcon.iconset/icon_${n}x$n.png" >/dev/null
  sips -s format png -z $((2 * n)) $((2 * n)) app/studio/icon.svg --out "$work/AppIcon.iconset/icon_${n}x$n@2x.png" >/dev/null
done
iconutil -c icns "$work/AppIcon.iconset" -o "$res/AppIcon.icns"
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
  echo "<key>LSHandlerRank</key><string>Alternate</string>"
  [ -z "$own" ] || echo "<key>LSItemContentTypes</key><array><string>org.musescore.$1</string></array>"
  echo "<key>CFBundleTypeExtensions</key><array>"
  for x; do echo "<string>$x</string>"; done
  echo "</array></dict>"
}
others=(); for x in $exts; do [[ $x == mscz || $x == mscx ]] || others+=("$x"); done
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
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.music</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSPrincipalClass</key><string>NSApplication</string>
<key>UTImportedTypeDeclarations</key><array>
X
  own mscz "MuseScore File"; own mscx "MuseScore Uncompressed File"
  echo "</array><key>CFBundleDocumentTypes</key><array>"
  opens "MuseScore File" 1 mscz; opens "MuseScore Uncompressed File" 1 mscx
  opens "Music score" "" "${others[@]}"
  echo "</array></dict></plist>"
} > "$new/Contents/Info.plist"
plutil -lint -s "$new/Contents/Info.plist"
codesign --force --deep -s - "$new"
rm -rf "$app"; mv "$new" "$app"
echo "$app ($(du -sh "$app" | cut -f1))"
