# muse — MuseScore Studio rewritten in Blood

Goal: a complete, faithful replacement for MuseScore Studio 4.7.8 (same file formats, same engraving,
same CLI, same editor features), written in Blood, and **>= 100x faster with far less memory**.
Opening a score must take < 0.5 s (target: tens of ms even for Beethoven 9/IV).

## Layout

| Path | Package | What |
|---|---|---|
| `pkg/geom` | `ms_geom` | Points, rects, transforms, Beziers, `Shape` (collision outlines), and MuseScore's tolerant float comparisons. Leaf package: everything else uses these types. |
| `pkg/score` | `ms_score` | Score model: dom, types, pitch/duration math, style defaults, instruments. The single source of truth: no other package redefines a model type. |
| `pkg/mscx` | `ms_mscx` | `.mscx`/`.mscz`/`.mss` read and write |
| `pkg/draw` | `ms_draw` | Painter API, fonts (OTF/TTF/CFF, SMuFL metadata), DrawData JSON, SVG, PDF, PNG |
| `pkg/layout` | `ms_layout` | Engraving: horizontal spacing, systems, pages, every element's layout, painting into `ms_draw` |
| `pkg/musicxml` | `ms_musicxml` | MusicXML import/export (`.musicxml`, `.xml`, `.mxl`) |
| `pkg/guitarpro` | `ms_guitarpro` | Guitar Pro 1-8 (`.gp3`-`.gp5`, `.gpx`, `.gp`) and PowerTab import |
| `pkg/capella` | `ms_capella` | Capella (`.cap`) and CapXML (`.capx`) import |
| `pkg/bww` | `ms_bww` | Bagpipe music (`.bww`, `.bmw`) import |
| `pkg/ove` | `ms_ove` | Overture (`.ove`, `.scw`) import |
| `pkg/mei` | `ms_mei` | MEI Basic (`.mei`) import and export |
| `pkg/mnx` | `ms_mnx` | MNX (`.mnx`, `.json`) import and export |
| `pkg/braille` | `ms_braille` | Music braille (`.brf`) export |
| `pkg/bb` | `ms_bb` | Band-in-a-Box (`.sgu`, `.mgu`) import |
| `pkg/midi` | `ms_midi` | SMF import/export, playback event rendering (repeats, dynamics, articulations) |
| `pkg/synth` | `ms_synth` | SF2/SF3 synth, audio export (wav/flac/ogg/mp3), CoreAudio output |
| `pkg/edit` | `ms_edit` | Commands, undo/redo, selection, note input, copy/paste, transpose, parts/excerpts |
| `app/bscore` | `bscore` | CLI, flag-compatible with `mscore` (`-o`, `-t`, `-F`, `--score-meta`, `--diagnostic-*`, jobs, ...) |
| `app/studio` | `studio` | The desktop app (`pkg/ui`): score view, palettes, inspector, toolbars, mixer, playback |
| `app/recheck` | `recheck` | Checks `relayout` against `lay_out`: `blood run recheck.main -- SCORE...` after changing layout or the editor's journal |
| `tools/` | | `compare.sh`, `bench.sh`, `land.sh`, `app.sh` (builds `out/BloodScore.app`) and any debugging tools you need |

`reference/` exists only in the main checkout (`reference`, gitignored):
- `MuseScore 4.app/Contents/MacOS/mscore`: the reference binary (4.7.8, runs headless).
- `src/`: MuseScore source at tag v4.7.8. Port from it: read the C++ and its tests, then write Blood.
- `src/vtest/scores` (839 scores) and `src/src/**/tests/data`: the conformance corpora.
- `big/`: large orchestral scores (Beethoven 9/I and 9/IV, Bruckner 5/IV, Boulanger) and `src/demos/goldberg.mscz` (119 pages) for perf.
- `cache/`: reference outputs written by `tools/compare.sh`.

## Rules

- **DRY.** One definition per fact. Model types live in `ms_score`; shared helpers move down to the lowest package that needs them. Generate tables (style defaults, SMuFL glyph names, instruments) from the reference data files rather than retyping switches.
- **Fix forward.** No backward-compatibility shims, deprecated aliases or compat flags in our code. Change the callers. (Reading old *file* versions is a feature where MuseScore supports it; port it as plain code paths, not layers of compat.)
- **Fast and small: data-oriented, profile first.** Goal: >= 100x faster than MuseScore and a fraction of its memory.
  - **Profile before optimizing.** Don't guess: find the hot spot with `blood profile ENTRY --lines` (`--callers`,
    `--fn F --asm`), allocations with `--alloc` / `--heap-live`, then change one thing and measure again
    (`blood profile --save TAG` / `--compare TAG`, `blood bench`, `tools/bench.sh`, `tools/bench-edits.sh`).
    A perf commit says what the profile showed and the before/after numbers.
  - **Data-oriented design.** Model the score as tables, not object graphs: elements in flat `Vec`s indexed by small
    integer ids, struct-of-arrays (`@derive(std.SoA)`) for hot fields, `Copy` structs, contiguous arrays over maps,
    trees and linked structures. Iterate in memory order, keep hot data apart from cold data, keep structs small.
  - **No churn.** Reuse buffers (`clear`/`truncate` keep capacity), arenas per layout pass, no per-element heap
    allocations or hidden clones on hot paths (check with `std.perf.heap_allocs()`/`buffer_copies()` deltas).
  - **Allocate up front** (TigerStyle's static allocation): when a job's sizes are known before it starts (a page buffer from page
    size x dpi x workers, deflate windows, voice buffers, the audio callback), allocate everything once at the start and nothing
    while it runs; a size beyond the plan is reported at that start, never grown silently mid-job.
  - **Do less work.** The fastest work is the work skipped: relayout only what an edit touches (from the edited
    measure until systems stop changing), lay out and paint only visible pages first, parse lazily (thumbnails,
    audio settings, parts you never open), cache what doesn't change, and don't compute what nobody reads.
  - **Clean up scratch.** A scratch checkout or tree under `/tmp` costs a 5-10 GB Blood build store: reuse one, and `rm -rf` it (and big
  `out/` runs you no longer need) when done. `tools/prune-caches.sh` drops stores of deleted or 3-hour-idle `/tmp` trees hourly.
- **Go easy on the window server.** Every `mscore` and `studio` run, even headless or `--shot`, opens a WindowServer
  connection; on Dec 26 automation launched ~120 MuseScore and ~460 Studio processes in five minutes (one Studio per video
  frame) plus `pbpaste` ~29/s, WindowServer was killed and the user's whole session with it. So: render many frames or files
  in **one** process (a script of steps, a batch list), never one launch per frame/item in a loop; at most one GUI process of
  ours at a time per worker and no more than about one launch every 2 s; never poll the clipboard (`pbpaste`/`pbcopy` in a
  loop) or drive the user's screen without being asked.
- **One job at a time on the machine.** Ten workers share these 15 cores: the workers are the parallelism. Your
    scripts, test loops and comparisons run serially (no `xargs -P`, `JOBS>1`, `&` fan-out over a corpus); a
    parallel sweep slows every other worker. Parallelism inside our product (`PoolTasks`, GPU) is a different matter.
  - **Then go wide.** `PoolTasks` parallelism, SIMD and the GPU (Metal via `pkg/gpu`/`pkg/shader`, WebGPU) are all
    fair game once the profile says so.
  - **Vectors** (user: SIMD and modern vector hardware are fair game): write them once with `std.simd`'s portable types
    (`u8x16`, `u8x32`, ...: NEON on this M5, AVX2/AVX-512 on x86 builds), integer and byte work first so every platform gives
    the same bits. No platform-specific instructions or intrinsics directly (user: keep the app portable across OSes and
    CPUs); if the portable types can't express something, ask for it in Blood's std rather than hand-writing a target path.
- **Dependencies: Blood only.** Blood's std and Blood's own first-party packages (`Dep { source: .Blood }`, e.g.
  `xml`, `zip`, `ui`, `ui.app`) and nothing else: no Git or third-party packages, no C libraries. Need something
  that isn't there? Write it.
- **Deterministic.** Same input, same bytes out, on every run and every thread count. Time, randomness and the
  environment come in through services (`std.sys.Clock`, `std.sys.Random`, ...); `-t` output fixes them. Parallel
  work merges in a fixed order. No iteration over hash order into output.
- **Honest benchmarks.** A timing only counts when the output is verified correct (`bench.sh` and `bench-edits.sh`
  check it): make sure the benchmark does the real work, not a no-op, a cached result or the wrong thing. Prefer the
  simple design; simple is usually fast. Never trade correctness for speed, in the code or in the test harness.
- **Never corrupt or lose the user's data** (user: "the worst kind of dealbreaker"). A save replaces a file only after the new bytes
  are verified to read back as the same score; writes are atomic; the previous file is kept; anything we can't read or write
  faithfully is refused with a plain message, never "fixed" silently. When in doubt, stop: a refusal or even a crash (user: "crashing is
  more acceptable") is better than writing a wrong score; a crash must never leave a half-written or damaged file behind. A defect that can lose or corrupt a score outranks every
  other item, including parity and speed: tag it `release` and do it first.
- **Faithful.** The oracle is the reference binary. "Done" means `tools/compare.sh FORMAT` passes on the relevant corpus, plus ported MuseScore unit tests passing as Blood `test` blocks next to the code.
- **Quiet, alone.** Work from `TASKS.md`. Don't message other agents and don't spawn subagents. If you need something from another workstream, add a `- [ ]` item under its section in `TASKS.md` with `(from W?)`, and work around it meanwhile.
- **Stay in your lane.** Edit only your own packages, plus `TASKS.md` lines in your section. Small, obvious fixes elsewhere are fine if they unblock you; say so in the commit message.

## Workflow

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood test                       # inner loop (auto-syncs disk)
blood check && blood lint        # before landing
blood build bscore.main -o app/bscore/bscore
tools/compare.sh drawdata reference/src/vtest/scores   # or mscx | musicxml | mid | svg | png | pdf | meta | elements
tools/plain.py                   # .mscx and .musicxml of all corpora without `-t`, as people run it (compare.sh passes -t)
tools/saves.py 0 300             # draw data of MuseScore's own saves of edited scores, any stretch of 34,000
tools/bench.sh load reference/big/*.mscz
tools/bench-edits.sh reference/big/Beethoven_Op.125_4.mscz   # edits (spec: tools/edits/standard.edit)
git commit -am "layout: beams and stems for simple chords"   # commit liberally, clear messages, not too granular
tools/land.sh                    # rebase on main, gate on check+test, fast-forward main
```

## A session

Each worker has its own git worktree under `../muse-wt/<name>` on branch `w/<name>`; `tools/worker.sh`
starts one session after another with a fresh context, so `TASKS.md` is your memory.
1. Read your section: open items, your last `Next:` note, items added for you (`(from Wn)`, `(review)`).
2. Priorities, in order:
   1. Your open `(review)` items, so mistakes don't spread into later code.
   2. **Parity**: make `tools/compare.sh` pass for the formats you own, on the vtest corpus and the
      `src/src/**/tests/data` fixtures. Pick the failures that affect the most scores first; port from
      `reference/src` (the C++ and its tests).
   3. Everything else: new formats and features ("Later"), then performance. Don't start a new importer or a speed-up
      while your formats still fail `compare.sh`; perf work is for when a format already matches.
3. Commit liberally; land at every milestone so others build on your work (`git rebase main` picks up theirs).
4. Keep going as long as you can. Before you stop: commit, tick what passes, leave a short `Next:` note, land.

Machine: Apple M5 Pro, 15 CPU cores, 16-core GPU (Metal 4), 64 GB.

Blood: the `blood` skill is installed; `blood guide <topic>` for language, ui, ffi, perf, testing.
