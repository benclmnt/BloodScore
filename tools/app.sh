#!/usr/bin/env bash
# Build the Mac app: tools/app.sh [OUT.app]   (default out/Muse.app)
# Holds the studio, `bscore`, the fonts, the MS Basic sound bank and icons, so it runs from any folder.
# It offers to open every format the studio reads; a MuseScore that is installed stays the owner of its own.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
app="${1:-$ROOT/out/Muse.app}"
[[ "$app" == *.app ]] || { echo "app.sh: $app must end in .app" >&2; exit 2; }
if [ -e "$app" ] && [ "$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist" 2>/dev/null)" != org.muse.studio ]; then
  echo "app.sh: $app is something else, not replaced" >&2; exit 2
fi
share="$REFERENCE/src/share"
new="$app.new"; rm -rf "$new"; res="$new/Contents/Resources"
mkdir -p "$new/Contents/MacOS" "$res/sound"
cd "$ROOT"
blood build bscore.main -o "$new/Contents/MacOS/bscore" & cli=$!
blood build studio.main -o "$new/Contents/MacOS/studio"
wait "$cli" || { echo "app.sh: bscore did not build, $app is as it was" >&2; exit 1; }
cp -R app/studio/assets "$res/assets"
cp -R pkg/draw/fonts "$res/fonts"
cp "$share/sound/MS Basic.sf3" "$share/sound/MS Basic_License.md" "$res/sound/"
cp "$share/icons/AppIcon/MS4_AppIcon.icns" "$res/AppIcon.icns"
cp "$share/icons/MsczIcon/MS4_MsczIcon.icns" "$res/mscz.icns"
cp "$share/icons/MscxIcon/MS4_MscxIcon.icns" "$res/mscx.icns"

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
opens() { # name, icon or nothing, extensions...
  local name="$1" icon="$2" x; shift 2
  echo "<dict><key>CFBundleTypeName</key><string>$name</string><key>CFBundleTypeRole</key><string>Editor</string>"
  echo "<key>LSHandlerRank</key><string>Alternate</string>"
  [ -z "$icon" ] || echo "<key>CFBundleTypeIconFile</key><string>$icon</string><key>LSItemContentTypes</key><array><string>org.musescore.${icon%.icns}</string></array>"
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
<key>CFBundleIdentifier</key><string>org.muse.studio</string>
<key>CFBundleName</key><string>Muse</string>
<key>CFBundleExecutable</key><string>studio</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
<key>CFBundleShortVersionString</key><string>0.1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.music</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSPrincipalClass</key><string>NSApplication</string>
<key>UTImportedTypeDeclarations</key><array>
X
  own mscz "MuseScore File"; own mscx "MuseScore Uncompressed File"
  echo "</array><key>CFBundleDocumentTypes</key><array>"
  opens "MuseScore File" mscz mscz; opens "MuseScore Uncompressed File" mscx mscx
  opens "Music score" "" "${others[@]}"
  echo "</array></dict></plist>"
} > "$new/Contents/Info.plist"
plutil -lint -s "$new/Contents/Info.plist"
codesign --force --deep -s - "$new"
rm -rf "$app"; mv "$new" "$app"
echo "$app ($(du -sh "$app" | cut -f1))"
