<!-- SPDX-License-Identifier: MIT -->
# BloodScore

**Stupidly fast music notation.** BloodScore is a drop-in replacement for MuseScore 4, written in
[Blood](https://blood-lang.org/). It opens and saves the same files, produces the same engraving and accepts the same
command-line flags.

[![Watch the BloodScore launch film](site/poster-og.jpg)](https://bloodscore.org/bloodscore.mp4)

▶ [Watch the launch film](https://bloodscore.org/bloodscore.mp4) (50 s)

| Score | Open (BloodScore) | Open (MuseScore 4.7.8) | Memory (BloodScore) | Memory (MuseScore 4.7.8) |
|---|---|---|---|---|
| Beethoven 9 / IV | 0.10 s | 4.89 s | 175 MiB | 874 MiB |
| Beethoven 9 / I | 0.07 s | 8.58 s | 104 MiB | 563 MiB |
| Bruckner 5 / IV | 0.09 s | 9.91 s | 121 MiB | 665 MiB |

Measured on a MacBook Pro (M5 Pro) with BloodScore 0.1.1 on 29 December 2026 (`tools/bench.sh load`): best of three runs
with other build jobs paused, peak resident memory, with each application's output verified against the other's.

Website: [bloodscore.org](https://bloodscore.org)

## Download

**macOS** (15 or later, Apple silicon): download `BloodScore.dmg` from
[Releases](https://github.com/benclmnt/BloodScore/releases/latest) and drag BloodScore to Applications.

The app is ad-hoc signed rather than notarised by Apple, so macOS blocks it on first launch. To open it:

1. Open BloodScore once; when macOS states it cannot verify the developer, click **Done**.
2. Open **System Settings → Privacy & Security**, scroll to *BloodScore was blocked*, and click **Open Anyway**.

Alternatively, run in Terminal:

```sh
xattr -dr com.apple.quarantine /Applications/BloodScore.app
```

**Windows** (x64, preview): download `BloodScore-windows-x64.zip`, extract it and open `studio.exe`. The app is unsigned,
so SmartScreen may warn on first launch: choose *More info*, then *Run anyway*. Checked by automated tests on Windows
Server; not yet on Windows 11 or with real audio and MIDI hardware.

**Linux** (x86-64, preview): download `BloodScore-studio-0.1.1-x86_64-linux-gnu.tar.gz`, extract it and run
`bin/bloodscore`. Checked on Ubuntu 22.04 and 24.04 under X11 and Wayland. No Flatpak yet.

## Features

- **Opens** MuseScore (`.mscz`, `.mscx`), MusicXML (`.musicxml`, `.xml`, `.mxl`), MIDI, Guitar Pro 3–8, PowerTab, MEI,
  MNX, Capella, Overture, Band-in-a-Box and bagpipe (`.bww`) files.
- **Exports** PDF, PNG, SVG, MP3, WAV, FLAC, Ogg, MIDI, MusicXML, MEI and braille.
- **Edits** like MuseScore Studio: note input, palettes, inspector, parts, playback and mixer.
- **Converts** from the command line with `bscore`, using `mscore`'s flags (`-o`, `-j`, `--score-meta`, ...):

  ```sh
  bscore -o score.pdf score.mscz
  ```

  `bscore` ships inside the app at `/Applications/BloodScore.app/Contents/MacOS/bscore`.

**Compatibility.** MuseScore 4.7.8 is the reference. BloodScore matches its output on all 838 of MuseScore's visual test
scores in eight formats (file contents, MusicXML, MIDI, layout, SVG, PDF, PNG and metadata), as well as its test fixtures.
Where BloodScore cannot yet save something faithfully, it refuses with a plain message rather than write a wrong file.

## Build from source

Install [Blood](https://blood-lang.org/), then run:

```sh
blood test
blood build bscore.main -o app/bscore/bscore   # the CLI
tools/app.sh                                   # out/BloodScore.app and out/BloodScore.dmg
```

Conformance and benchmark scripts in `tools/` compare against MuseScore 4.7.8 and its source; see [AGENTS.md](AGENTS.md).

## Contributing

Bug reports, data-loss reports and feature suggestions are welcome as
[issues](https://github.com/benclmnt/BloodScore/issues/new/choose). Pull requests are not accepted; see
[CONTRIBUTING.md](CONTRIBUTING.md). For security vulnerabilities, see [.github/SECURITY.md](.github/SECURITY.md).

## Licence

BloodScore is a port of [MuseScore Studio](https://musescore.org) and is not affiliated with MuseScore. Code translated
from MuseScore is GPL-3.0-only ([LICENSE](LICENSE)); code written from scratch is MIT ([LICENSE-MIT](LICENSE-MIT)); the
BloodScore typefaces in `design/font/` are OFL-1.1. Each file states its licence; see [NOTICE](NOTICE) for details and
third-party fonts.
