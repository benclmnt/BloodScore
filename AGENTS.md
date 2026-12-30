# BloodScore

A faithful replacement for MuseScore Studio 4.7.8, written in [Blood](https://blood-lang.org/): identical file formats,
engraving, CLI and editor features. Targets: at least 100x faster than MuseScore with a fraction of its memory, and
any score, Beethoven 9/IV included, open in well under half a second.

## Layout

| Path | Package | Purpose |
|---|---|---|
| `pkg/geom` | `ms_geom` | Points, rects, transforms, Béziers, `Shape` outlines, MuseScore's tolerant float comparisons |
| `pkg/score` | `ms_score` | Score model: single source of truth for every model type |
| `pkg/mscx` | `ms_mscx` | `.mscx`/`.mscz`/`.mss` read and write |
| `pkg/draw` | `ms_draw` | Painter API, fonts (OTF/TTF/CFF, SMuFL), DrawData JSON, SVG, PDF, PNG |
| `pkg/layout` | `ms_layout` | Engraving: spacing, systems, pages, every element's layout |
| `pkg/musicxml` | `ms_musicxml` | MusicXML import/export |
| `pkg/guitarpro`, `pkg/capella`, `pkg/bww`, `pkg/ove`, `pkg/mei`, `pkg/mnx`, `pkg/bb` | | Importers (and MEI/MNX export) |
| `pkg/braille` | `ms_braille` | Braille (`.brf`) export |
| `pkg/midi` | `ms_midi` | SMF import/export, playback events |
| `pkg/synth` | `ms_synth` | SF2/SF3 synth, audio export, CoreAudio |
| `pkg/edit` | `ms_edit` | Commands, undo/redo, selection, note input, parts |
| `app/bscore` | `bscore` | CLI, flag-compatible with `mscore` |
| `app/studio` | `studio` | Desktop app |
| `app/recheck` | `recheck` | Checks incremental relayout against full layout |
| `tools/` | | Conformance, benchmarks, app packaging |

## Rules

- **Never corrupt or lose a score.** Replace a file only after the written bytes read back as the same score. Use atomic
  writes. Refuse anything that cannot be read or written faithfully with a plain message; never silently alter it. A
  refusal or crash is preferable to a wrong file.
- **Faithful, and sensible.** MuseScore 4.7.8 is the reference, not a spec to copy bug for bug. Work is done when
  `tools/compare.sh FORMAT` passes on the relevant corpus and MuseScore's unit tests are ported as Blood `test` blocks
  alongside the code. Port from MuseScore's C++ and tests. Where MuseScore is clearly wrong (it loses or changes content,
  crashes, or gives a result no musician would want, such as counting drum hits as pitches when guessing a key), do the
  sensible thing instead, without waiting. The user's baselines, in order: never lose or change the user's content;
  files we write still open correctly in MuseScore; for notation, drawing and editing, do what Dorico does; for sound,
  aim for what NotePerformer would play. Each difference goes in `tools/known.txt` with MuseScore's result, ours and
  why (name the Dorico behaviour when you followed it), and in the `known-defects.txt` entry as `pending` when a corpus
  file shows it. The user reviews them afterwards from before/after pictures and audio. One behaviour per commit, so
  a rejected one can be reverted alone. If you can't tell what Dorico does or whether a musician would want it, keep
  MuseScore's behaviour and ask in your `TASKS.md` section.
- **Our own design: port behaviour, not structure.** Match what MuseScore does as seen from outside (its files, its output,
  what an edit does to the score), not how its C++ is built. File formats are serialization only: `.mscx`, MusicXML and the
  rest are read into our own model and written back from it, and the model is shaped for correctness and speed, not like the
  file. Where MuseScore's structure invites a class of bugs, design it away instead of porting it. For example, a mark that a
  view doesn't show is hidden there, never deleted (#409: store the music once, with linked staves and parts as views). Rewrite
  MuseScore's code freely; only the observable result has to match, within the departures rule below.
  Rewriting also lets more of the code be MIT: a file written from our own design and from MuseScore's observable behaviour
  (files, output, documented formats), not by translating its C++, is ours (`SPDX-License-Identifier: MIT`). Translated
  logic and ported MuseScore tests stay GPL-3.0-only. When you replace translated code with your own design, change the
  header, and say in the commit that the new code wasn't translated from MuseScore.
- **Fix the class, not the case (user).** For every bug, above all a fuzz-found one, first search the fixed and open issues
  and `git log` for the same kind of failure (the same mark lost by another command, the same property dropped on another
  save path, the same staff relation). Fix them together by redesigning the code that lets them happen, not by adding one
  more case. A growing chain of `if`/`else` or `match` arms over element kinds, staff kinds or commands is the smell: push
  the decisions up into one place near the edge, and keep the lower layers functional and branch-free (data and tables in,
  data out, no special cases). Say in the commit which issues the redesign covers.
  Always fix the general case. The usual root causes (user): impossible states that the types can represent; the same fact
  decided in two places (DRY); too few domain types (data-oriented design: a duration, a staff relation, a mark's anchor as
  types and tables, not loose ints, flags and strings); and imperative `if`/`else` code where a table or a type would decide.
  Look for these first.
- **Parse, don't validate; parse once, at the edges (user: very important).** Every input is turned into typed values that can
  only hold valid states, exactly once, where it enters: file readers (`.mscx`, MusicXML, MIDI, ...), the CLI, the clipboard,
  MIDI in, UI events, edit scripts. Past that edge, code takes the parsed types and never re-checks, re-parses strings or carries
  "maybe invalid" states. Make invalid states unrepresentable (enums over strings and flags, ids that can't dangle, durations
  and pitches as their own types). Anything an edge can't parse into the model faithfully is refused there with a plain
  message, never half-read or "fixed" later (see the data rule). Writers serialize from the model, so we never write a file we
  couldn't parse back.
- **File versions: 4 first (user).** Files from MuseScore 4.x (`.mscx` version 4) come first in fixes, tests and triage. Older versions (3, 2 and before) keep being read as today but are lower priority: a bug that only an old file shows waits behind 4.x work and doesn't block a release.
- **DRY.** Keep one definition per fact. Model types live in `ms_score`; move shared helpers to the lowest package that
  needs them. Generate tables (style defaults, SMuFL names, instruments) from reference data rather than typing them.
- **Fix forward.** Do not add compatibility shims, deprecated aliases or deprecated flags; update callers. Reading old
  file versions is a feature: port it as plain code paths.
- **Fast and small.** Profile first (`blood profile ENTRY --lines`, `--alloc`), change one thing and measure again. Use
  data-oriented layout: flat `Vec`s indexed by small IDs, struct-of-arrays for hot fields, no per-element heap allocations
  on hot paths, reused buffers and upfront capacity allocation. Do less work: relayout only what an edit touches and paint
  visible pages first.
- **Derive, don't cache (user).** Compute derived data fresh from its one source when it is needed (a voice's dynamics curve from the marks, at playback or export). Don't keep a cache that edits must invalidate: stale derived state is the same bug as a second copy. Add one only when a profile shows the fresh derivation is too slow, and say so in the commit.
- **Portable vectors.** Use SIMD only through `std.simd`'s portable types; no platform intrinsics.
- **Blood only.** Use only Blood's std and first-party packages; no third-party packages or C libraries.
- **Deterministic.** Identical input must produce identical bytes on every run and thread count. Pass time and randomness
  through services; merge parallel work in a fixed order.
- **Honest benchmarks.** Count a timing only when the output is verified (`tools/bench.sh` checks it).
- **One job at a time.** Run test loops and corpus comparisons serially, and batch many frames into one process for GUI
  runs.

## Workflow

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood test                                   # inner loop
blood check && blood lint
blood build bscore.main -o app/bscore/bscore
tools/compare.sh drawdata reference/src/vtest/scores   # mscx | musicxml | mid | svg | png | pdf | meta | elements
tools/bench.sh load reference/big/*.mscz
tools/app.sh                                 # out/BloodScore.app and out/BloodScore.dmg
```

Scripts in `tools/` look for the reference in `$REFERENCE` (default `reference/` in the main checkout): `MuseScore 4.app`
(4.7.8), its source at tag `v4.7.8` in `src/` (the vtest scores and test fixtures are the corpora), large scores in `big/`
for benchmarks, and `cache/` for reference outputs. None of it is in this repository.

Blood: `blood guide <topic>` for the language, ui, ffi, perf and testing.
