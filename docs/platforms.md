# Desktop platforms

## Linux

Keep the 51 native imports in `host.blood`, `ink.blood` and `playback.blood`
as the platform boundary. The CLI works independently of the desktop.
Build from the checkout with Blood, Clang and LLD. Set `REFERENCE` to the
reference tree containing `src/share/sound/MS Basic.sf3` and its license.

```sh
tools/app-linux.sh aarch64-linux-gnu
tools/app-linux.sh x86_64-linux-gnu
```

For cross-compilation set `LINUX_SYSROOT` for each invocation. Use a glibc
sysroot with Linux headers, startup objects, the target's GCC runtime and
relative loader symlinks. The script passes it to Clang for Blood's linker
probe too. `LINUX_OPT=0` shortens a first test build. The default is 3.

Each tarball in `out/` unpacks to its own directory. Keep `bin/` and
`Resources/` together. The CLI locates fonts and MS Basic relative to its
executable, even when started elsewhere. Paths are case-sensitive. Keep
the staging file beside the destination and use the shared verified save
in `Place.save`. Linux exports that need an unbundled font require the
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
* Blood 0.0.23's Linux UI uses Wayland/XCB, xkbcommon, wgpu-native,
  HarfBuzz, FreeType and Fontconfig. Without the headers the backend
  reports unavailable. A working Studio build needs a decision on these
  dependencies and a replacement for the Metal texture binding in
  `fit_sheet`. Test both page and navigator textures, the headless
  screenshot, Ctrl shortcuts, pen contact and pointer scaling.
* Resolve faces from bundled fonts first, then the user and system font
  directories with the existing font parser. Use XDG config and data
  directories for preferences and imports. Use the session bus for
  FileChooser and Print portals, passing the generated PDF by descriptor.
  Check cancellation, non-ASCII file URIs and close-with-unsaved-edits.
  Serve clipboard text, drag and drop, window state and menus through
  the desktop backend. Preserve the existing host message tags.
* The `--studio` packaging path requires the finished host. It includes
  an application entry, icon and shared MIME definitions. Put `bin` on
  the desktop session's PATH and install the files under `share` into
  the corresponding XDG data directories. Check Open With for MSCZ,
  MSCX and MusicXML without changing the user's preferred editor.
