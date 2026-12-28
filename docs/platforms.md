# Desktop platforms

## Linux

Linux uses the same host messages, score marks and playback interface.
The extra native calls attach the window and transport session bus messages. The CLI works independently of the desktop.
Build from the checkout with Blood, Clang and LLD. Set `REFERENCE` to the
reference tree containing `src/share/sound/MS Basic.sf3` and its license.
Packaging uses `blood build --frozen`. Fetch the locked packages once
with the same cache that the build scripts use.

```sh
export BLOOD_PKG_CACHE="${BLOOD_PKG_CACHE:-$HOME/.cache/bloodscore-pkgs}"
blood pkg fetch
tools/app-linux.sh aarch64-linux-gnu
tools/app-linux.sh x86_64-linux-gnu
```

For CLI cross-compilation set `LINUX_SYSROOT` for each invocation. Use a glibc
sysroot with Linux headers, startup objects, the target's GCC runtime and
relative loader symlinks. The script passes it to Clang for Blood's linker
probe too. `LINUX_OPT=0` shortens a first test build. The default is 3.

Build Studio natively on Linux. Install Clang 19 or newer, LLD, Linux
kernel headers, a Vulkan driver, wgpu-native v29 in `/usr/local` and the
development files for Wayland, XCB, XCB RandR, xkbcommon, HarfBuzz,
FreeType and Fontconfig. Blood UI owns those desktop dependencies.

```sh
tools/app-linux.sh --studio
```

For a Debian multiarch build, install the target development packages
and keep each `libwgpu_native.so` in its architecture's library directory.
A host copy in `/usr/local/lib` can take precedence over the target copy.
Blood loads LLVM into the compiler process, so select the host library
when both architectures are installed. For example, on arm64 Debian
with LLVM 19 and amd64 development packages, run

```sh
BLOOD_LIBLLVM=/usr/lib/aarch64-linux-gnu/libLLVM.so.19.1 tools/app-linux.sh --studio x86_64-linux-gnu
```

Each tarball in `out/` unpacks to its own directory. Keep `bin/` and
`Resources/` together. The CLI locates fonts and MS Basic relative to its
executable, even when started elsewhere. Paths are case-sensitive. Keep
the staging file beside the destination and use the shared verified save
in `Place.save`. CLI exports that need an unbundled font require the
exact face. BloodScore checks `Resources/fonts` first, then user and system
font directories (XDG data directories and `~/.fonts`). It recognizes the
generated filenames and common Microsoft filenames such as `comicbd.ttf`.
A missing font error names the file and PostScript face. Fontconfig
substitutes can have different glyph numbers.

### Checking a build

Run the first command on a Mac checkout with a built CLI. Transfer the
resulting `drawdata` directory and the same scores. Run the second from the
unpacked Linux archive. Both output directories must be new.

```sh
tools/test-linux.sh --cli reference/src/vtest/scores mac-results
./test-linux.sh --cli /path/to/scores linux-results /path/to/mac-results/drawdata
```

Without the last argument the script checks coverage only for DrawData.
The script keeps matching stems with different extensions separate, checks
replacement through a symlink with the old file open, reopens the result
and writes PDF and WAV. Omit `--cli` for a Studio build to run the dry
selection script and save a screenshot. Use a short playable first score.

To check the live Wayland clipboard, run this as a regular user with Sway,
wl-clipboard, wtype and GNU timeout installed. The script starts a private
headless compositor, edits a temporary copy of the fixture and checks that
the text copied out of Studio includes both the pasted UTF-8 text and a
typed character. It leaves the desktop session and its clipboard alone.

```sh
./test-linux-wayland.sh /path/to/vtest/scores/accidental-1.mscx
```

For wider checks, compare exports from the same revision on two hosts.
Run the first command on the Mac, transfer the JSON file and the same
scores, then run the second from the unpacked archive. This optional
check uses Python 3 and keeps temporary exports for one format at a time.

```sh
python3 tools/linux-exports.py reference/src/vtest/scores --record mac-exports.json
python3 linux-exports.py /path/to/scores --check mac-exports.json
```

The file records SHA-256 hashes of the inputs and every output, including
project sidecars and numbered pages. The check covers MSCX, MSCZ, MusicXML,
MXL, MEI, MIDI, SVG, PNG, PDF, metadata and elements. It ignores only the MEI
publication timestamp. Run both hosts on the same date for scores without a
creation date. Use `--formats mid pdf` to limit the check. For the full
vtest corpus the two tablature font cases require Wingdings and Comic Sans
MS, including its bold face. Supply the exact files locally in
`Resources/fonts` for page exports. These fonts are absent from the archive.

### Studio status

* The Linux host watches an eventfd and the ALSA sequencer with epoll.
  Select the keyboard explicitly if Midi Through appears first. On a
  disposable score, hold a note and unplug the keyboard. The note should
  stop. Reconnect and hold another note. Open a file dialog, unplug and
  reconnect before cancelling the dialog, then play a different note. It
  should start a new chord even if ALSA reused the keyboard's address.
  Also check the pedal and machine control.
  The PCM adapter needs a free ALSA playback device with
  stereo 48 kHz S16_LE. Test start, seek, stop, underrun and device removal.
  A desktop sound server can hold the device exclusively. MIDI output
  and shared audio through PipeWire are outstanding.
* Blood UI presents the window on Wayland or X11. The score and navigator
  use ordinary RGBA images. The CPU rasterizer reads the same banded edges
  as the Metal shader. Test zoom, scrolling, Ctrl shortcuts and pen contact
  through the desktop pointer. Pressure and tilt have no separate input.
* The menu and confirmation buttons live in the window. Clipboard and
  fullscreen use the UI host. The desktop entry accepts files on the
  command line. Drag and drop and automatic file association changes
  are unavailable.
* Preferences use `$XDG_CONFIG_HOME/bloodscore/studio.json`, falling back
  to `$HOME/.config/bloodscore/studio.json`. The score renderer tries
  bundled faces first and looks for exact filenames under the user and
  system font directories. Check a score using an unbundled font.
* FileChooser, OpenURI and Print use the XDG desktop portal over the
  session bus. The call waits for a response. Printing passes a PDF as
  a file descriptor. Check cancellation, Unicode filenames and the
  unsaved-changes prompt before using real scores. On the GTK portal,
  the Cancel button returns a cancellation. Escape can return a general
  failure instead, which Studio reports as an error.
* The `--studio` tarball includes
  an application entry, icon and shared MIME definitions. Put `bin` on
  the desktop session's PATH and install the files under `share` into
  the corresponding XDG data directories. Check Open With for MSCZ,
  MSCX and MusicXML without changing the user's preferred editor.
## Windows

Studio has one native interface. The declarations in [host.blood](../app/studio/host.blood),
[playback.blood](../app/studio/playback.blood) and [ink.blood](../app/studio/ink.blood)
are authoritative. Select the implementation with the platform Link in
[package.blood](../app/studio/package.blood). Blood slices are pointer and count in
elements. Copy anything needed after a call. Paths and text cross this boundary as UTF-8.

## Native inventory

There are 51 imports and two internal helpers on macOS. Each entry below has the
`studio_` prefix. The last two helpers connect native translation units only.

| Responsibility | Symbols | macOS | Windows plan |
|---|---|---|---|
| Startup and events | `take_files`, `host_start`, `host_waiting`, `host_next`, `host_text_focus`, `host_wake` | Finder queue and pipe | Explorer arguments and a synchronized queue. Blood's Windows UI has no fd watches |
| Actions | `menu_build`, `menu_pop`, `menu_state`, `menu_recent` | AppKit menus | Window and popup menus. Keep tab-separated rows and numeric actions |
| Dialogs | `open_panel`, `folder_panel`, `save_panel`, `alert`, `print` | AppKit and PDFKit | Common Item Dialogs, explicit button indices and printing the generated PDF |
| Discovery | `resources`, `open_url`, `opens_elsewhere`, `open_here`, `reveal` | Bundle, Launch Services, Finder | Executable directory, Shell, Open With and user choice in Settings |
| Window | `take_drops`, `title_bar`, `title_file`, `full_screen`, `reduce_motion` | NSWindow and trackpad | Shell drops, system frame, pointer gestures and animation preference |
| Clipboard | `copy_text`, `paste_text` | Pasteboard | CF_UNICODETEXT with CRLF at the boundary |
| Playback | `sound_open`, `sound_cut`, `sound_write`, `sound_played`, `sound_tell`, `sound_close` | CoreAudio | WASAPI shared stereo float at 48 kHz. Report frames for the current turn only |
| MIDI | `midi`, `midi_out` | CoreMIDI | WinMM keyboard, controls and MIDI output |
| Fonts | `ink_fonts`, `ink_font`, `ink_shape`, `ink_outline`, `boxes` | CoreText | DirectWrite including bundled faces. Positions and outlines in ems |
| Score data | `ink_glyphs`, `ink_page`, `ink_picture`, `ink_tint`, `ink_drop` | Metal buffers | Retain the same Mark, picture and packed edge formats |
| Sheets | `ink_ready`, `ink_resize`, `ink_target`, `ink_render`, `ink_settle`, `ink_gpu_us` | Metal textures | Upload external pixels to Blood UI's D3D12 renderer for both score and navigator |
| Internal | `post`, `midi_send` | HostMsg producer and scheduled MIDI | Preserve the message tags in `mac/post.h` and the payloads in `HostMsg.decode` |

The keyboard already comes through Blood UI. Its Windows backend maps Ctrl to
`cmd`, Alt to `opt`, and the Windows key to `ctrl`. Keep the generated action
bindings, translate labels, and test AltGr, text editing, key repeat and menu
dispatch together. Pen contact should reach the same pointer actions as a mouse.
Ink in this interface refers to the score renderer.

## Windows files and distribution

* Use an LF checkout as specified by `.gitattributes`. Keep score, job and export
  bytes independent of console code pages. Test CRLF scripts and Unicode filenames.
  Convert OS separators at path inputs only. Keep ZIP member names slash-delimited.
  Account for drive roots, UNC shares, different-case aliases, reparse points,
  reserved devices, alternate streams and paths longer than 260 characters.
  The writer refuses device namespaces, drive-relative and explicitly verbatim
  paths. Use ordinary absolute paths for long names.
* Keep the verified save in `app/bscore/place.blood`. A unique sibling from
  `std.sys.AtomicFile` keeps staging on the destination volume even when TEMP is
  elsewhere. Reopen and verify before sync, close and rename. Blood 0.0.23's
  Windows rename tries FileRenameInfoEx then MoveFileExW with replace-existing.
  Use file identity for aliases. Test locked and read-only destinations and
  recovery of unpacked projects before entrusting originals to this build.
* Studio settings go under APPDATA/BloodScore. USERPROFILE supplies default
  document and SoundFont folders. The inherited MuseScore plist, Library folders
  and Apple-specific preference import have no Windows equivalent here yet.
  Test redirected Documents and missing environment variables.
* Ship fonts, assets and sound beside the programs. For unbundled faces, the
  CLI checks `fonts` beside the executable, then `%LOCALAPPDATA%\Microsoft\Windows\Fonts`
  and `%SystemRoot%\Fonts`. The native tests check
  script face selection with bundled stand-ins when platform fonts are
  missing. Exact SVG outline checks require the original faces. Verify non-bundled fonts in
  CLI exports independently from the Studio font host. MS_BASIC_SF3 overrides
  the bundled bank. Bundle icons, UTI declarations, signing, notarization and
  DMG creation in `tools/app.sh` apply to macOS only.
* Start with an unsigned x64 ZIP and opt-in per-user associations. Signing and
  installer policy are pending. Never set UserChoice or replace the user's
  default editor. The shell scripts and MuseScore.app oracle in `tools/` remain
  on the Mac. Transfer reference outputs alongside the exact input corpus.

### Build and check Windows

Blood 0.0.23 accepts `--target x86_64-pc-windows-msvc`. A Mac can check both
entry points with `blood build bscore.main --target x86_64-pc-windows-msvc
--emit ir -o out/cli-ir` and the same command with `studio.main` and a separate
directory. A native link needs the Windows SDK and MSVC import libraries.
The C++ translation units are confined to the SDK's DirectWrite and Direct2D
COM interfaces. Windows uses one additional binding, `studio_ink_surface`, to
associate each sheet with a Blood UI window and external pixel slot. The
renderer completes synchronously and has no separate GPU timing.

For an x64 machine with Windows 10 or 11, install Blood, LLVM with Clang and
lld-link, Visual Studio C++ Build Tools and a Windows SDK including mt.exe.
For native symlink tests, put PowerShell 7.4+ (`pwsh.exe`) on PATH and
enable Developer Mode or run with permission to create symbolic links.
The fixtures use PowerShell when Blood reports ENOSYS.

Use an x64 Developer PowerShell 7 in the checkout. The reference tree must
contain `src/share/sound/MS Basic.sf3` and `MS Basic_License.md`. Start with
`-CliOnly` on both scripts to isolate CLI problems. Use fresh output paths.

```powershell
./tools/app-windows.ps1 -Reference D:/reference
Expand-Archive ./out/BloodScore-windows-x64.zip ./out/check
./out/check/BloodScore/test-windows.ps1 -Scores D:/reference/src/vtest/scores -Out ./out/results -Baseline D:/mac-results/drawdata
```

Generate the baseline with the same revision, inputs and flags on a Mac.
The PowerShell runner uses the filenames of `test-linux.sh` and preserves
duplicate stems. Without `-Baseline` it checks that every score produced a
drawing. Each other check runs even after a failure, and any failure makes
the script fail. Inspect `differences.txt` when drawings differ.

```sh
blood build bscore.main -o app/bscore/bscore
pwsh -File tools/test-windows.ps1 -CliOnly -Bin app/bscore -Scores reference/src/vtest/scores -Out mac-results
```

After extracting to a permanent location, run `./register-windows.ps1` there
to offer MSCZ, MSCX and MusicXML in Open With. Run it with `-Remove` before
moving the folder. The app opens Default Apps when asked to change the editor.

### Checks that need a Windows session

* Inspect `window.png` and `page.pdf` for both the music and interface fonts.
  Compare paper, glyphs, pictures, clipped strips, zoom, tint and the navigator.
  Repeat on two monitors at different scales, with pen, mouse and pinch input.
  The primary pen maps to pointer actions. Pressure has no separate binding.
* Check menus, recent files, Explorer launches, file drops, Unicode paths,
  copying multiline text, modal pickers and every cancel path including quit
  with edits. Verify the chosen associations survive an upgrade. Printing
  requires the installed PDF application's print verb. Check print cancellation
  and cleanup of the temporary PDF after the handler exits.
* Listen to `sound.wav`, then test WASAPI playback separately with a 44.1 kHz
  device and a 48 kHz device. Try seek, pause, resume, stop and device removal.
  Check MIDI note on/off, controllers, machine control, unplug and output timing.
  WinMM sends MIDI 1.0 and cannot carry MIDI 2.0 per-note pitch.
* Check atomic replacement, refused writes, backups, recovery, long and UNC
  paths, and case-only aliases on disposable scores. The script already checks
  an open handle, a read-only target and reopening the saved file.
