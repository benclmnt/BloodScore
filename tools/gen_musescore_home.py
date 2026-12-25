#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate app/studio/fixtures/home: a home folder in which somebody has used MuseScore 4, for tests of what the studio takes
over from it. The formats are MuseScore's, all the contents made up.   tools/gen_musescore_home.py"""
import io, json, plistlib, struct, zipfile
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent / "app/studio/fixtures/home"
SUPPORT = HOME / "Library/Application Support/MuseScore/MuseScore4"


def color(r, g, b):
    """A QColor as QSettings writes it."""
    return "@Variant(" + struct.pack(">IB5H", 67, 1, 0xFFFF, r * 257, g * 257, b * 257, 0).decode("latin-1") + ")"


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items(): z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text)
    return out.getvalue()


settings = {
    "ui/application/currentThemeCode": "high_contrast_white",
    "ui/application/themes": '[{"codeKey":"light","title":"Light","accentColor":"#f28585","strokeColor":"#cdcfd2","fontPrimaryColor":"#111213"}]',
    "ui/canvas/background/lightTheme_score_background_color": color(0x12, 0xAB, 0xFE),
    "ui/canvas/foreground/useColor": False,
    "ui/canvas/foreground/wallpaper": "/Users/someone/Pictures/päper 🎼.png",
    "ui/canvas/zoomDefaultType": 1,
    "ui/canvas/scroll/verticalOrientation": True,
    "project/autoSaveInterval": 12,
    "project/homeScoresPageViewType": 1,
    "score/note/defaultPlayDuration": 300,
    "score/defaultInputMethod": "BY_DURATION",
    "io/midi/useWrittenPitch": False,
    "io/midi/shortestNote": 60,
    "io/inputDeviceId": "-1",
    "io/outputDeviceId": "-1",
    "application/paths/myScores": "/Users/someone/Music/Scores",
    "workspace": "Mine",
    "@@unknown": -5,
    "some/number": 1.5,
}
put(HOME / "Library/Preferences/org.musescore.MuseScore4.plist", plistlib.dumps({k.replace("/", "."): v for k, v in settings.items()}, fmt=plistlib.FMT_BINARY))
put(SUPPORT / "recent_files.json", '[\n  "\\/Users\\/someone\\/Music\\/Suite.mscz",\n  {"path": "/Users/someone/Music/Trio.mscz", "displayName": "Trio in G"}\n]\n')
put(SUPPORT / "shortcuts.xml", """<?xml version="1.0" encoding="UTF-8"?>
<Shortcuts>
  <SC><key>play</key><seq>Ctrl+Alt+P</seq></SC>
  <SC><key>note-g</key></SC>
  <SC><key>action://notation/copy</key><std>9</std></SC>
  <SC><key>note-a</key><seq>B</seq></SC>
  <SC><key>note-a</key><seq>A</seq></SC>
  <SC><key>no-such-action</key><seq>X</seq></SC>
</Shortcuts>
""")
put(SUPPORT / "midi_mappings.xml", """<?xml version="1.0" encoding="UTF-8"?>
<MidiMapping>
  <Event><key>play</key><EventType>2</EventType><EventValue>64</EventValue></Event>
  <Event><key>note-input</key><EventType>1</EventType><EventValue>36</EventValue></Event>
</MidiMapping>
""")
put(SUPPORT / "workspaces/Mine.mws", zipped({
    "META-INF/container.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles><rootfile full-path="palettes"/></rootfiles></container>\n',
    "META-INF/metadata.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<metadata><items><item name="app_version">4.7.8</item></items></metadata>\n',
    "palettes": """<PaletteBox version="4.70">
<Palette name="Favourites"><type>Custom</type><gridWidth>42</gridWidth><gridHeight>45</gridHeight><mag>1</mag>
<Cell name="Violin"><Clef><concertClefType>G</concertClefType><transposingClefType>G</transposingClefType></Clef></Cell></Palette>
<Palette name="Clefs"><type>Clef</type><gridWidth>33</gridWidth><gridHeight>60</gridHeight><mag>1</mag><visible>0</visible></Palette>
</PaletteBox>
""",
    # Without the buttons for ties and slurs, as a version before them would have left it, and with one that is gone.
    "ui_toolconfigs": json.dumps({"noteInput": {"items": [{"action": a, "show": s} for a, s in [
        ("pad-rest", 1), ("", 1), ("", 1), ("note-input-by-note-name", 1), ("note-breve", 1), ("no-such-tool", 1), ("pad-note-4", 0), ("", 1), ("voice-1", 1), ("voice-3", 1)]]}}, indent=4),
}))
put(HOME / "Documents/MuseScore4/Templates/Mine.mscx", """<?xml version="1.0" encoding="UTF-8"?>
<museScore version="4.70"><Score><Division>480</Division><metaTag name="workTitle">My own template</metaTag>
<Part id="1"><Staff id="1"><StaffType group="pitched"/></Staff><Instrument id="flute"><instrumentId>wind.flutes.flute</instrumentId></Instrument></Part>
<Staff id="1"><Measure><voice><TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig><Rest><durationType>measure</durationType><duration>4/4</duration></Rest></voice></Measure></Staff></Score></museScore>
""")
