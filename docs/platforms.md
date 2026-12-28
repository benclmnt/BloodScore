# Desktop platforms

## Linux

Linux uses the same host messages, score marks and playback interface.
The extra native calls attach the window and transport session bus messages. The CLI works independently of the desktop.
Build from the checkout with Blood, Clang and LLD. Set `REFERENCE` to the
reference tree containing `src/share/sound/MS Basic.sf3` and its license.

```sh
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
Blood 0.0.23 disables GNU assembly in dependencies. The packaging script
enables the ELF dependency directives in the Linux UI sources.

```sh
tools/app-linux.sh --studio
```

Each tarball in `out/` unpacks to its own directory. Keep `bin/` and
`Resources/` together. The CLI locates fonts and MS Basic relative to its
executable, even when started elsewhere. Paths are case-sensitive. Keep
the staging file beside the destination and use the shared verified save
in `Place.save`. CLI exports that need an unbundled font require the
exact face in `Resources/fonts`. Apple system font paths are unavailable.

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

### Studio status

* The Linux host watches an eventfd and the ALSA sequencer with epoll.
  Check hotplug, input selection, note release, pedal and machine control
  on a keyboard. The PCM adapter needs a free ALSA playback device with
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
  unsaved-changes prompt before using real scores.
* The `--studio` tarball includes
  an application entry, icon and shared MIME definitions. Put `bin` on
  the desktop session's PATH and install the files under `share` into
  the corresponding XDG data directories. Check Open With for MSCZ,
  MSCX and MusicXML without changing the user's preferred editor.
