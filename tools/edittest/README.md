# Randomized edit testing

Run from the checkout with the same reference directory as `tools/compare.sh`.
The runner operates on in-memory documents and writes reports under `out/edittest`.
It never saves over a seed.

```sh
tools/edittest.sh --regress
tools/edittest.sh --seconds 120 42 100
tools/edittest.sh --about selection 7 8 path/to/score.mscz
blood run edittest.main -- 42 3 --about trim path/to/score.mscx
blood run edittest.main -- --replay tools/edittest/regress/trim.edit path/to/score.mscx
tools/edittest-compare.sh tools/edittest/regress/trim.edit path/to/score.mscx
```

The shell runner samples up to 128 files per corpus from vtest, import and
export test data, and the edited MuseScore saves. Pass explicit score paths
in a fixed order to repeat a sample across machines. Use `EDITTEST_DRIVER` to
reuse an existing build. The default timeout is 30 seconds without progress.
Exit 0 means the batch finished without findings, 1 means a finding, 2 means
a bad invocation or no usable inputs, and 124 means the batch ran out of time.
The watchdog is in the shell runner. A direct Blood invocation has no watchdog.

Themes are `trim`, `measures`, `parts`, `paste`, `tuplets`, `grace`, `repeats`,
`selection`, `mmrest`, `voices` and `realtime`. The first step and every other
step use the requested theme. Use the report's command to replay a finding.
A report says whether a fresh read of the saved reproducer gave the same
failure. Reduction tries shorter subsequences and removes blocks of measures
with a bounded number of probes. Crashes keep the last logged commands.

Use the differential script on a sequence of headless actions with cached
unedited MSCX baselines. It reuses `compare-edits.sh` and its extension and
allows at most one batched MuseScore launch. Undo, redo, clipboard, slur
actions and driver-only commands need the in-process runner.

## Interpreting findings

The inventory describes musical content and links. It intentionally ignores
generated layout items and display copies of multimeasure rests. The driver
compares undo and redo with deterministic project snapshots and separately
checks archive readback. It compares linked notes in concert pitch. Playback
checks operate on whole measures across all staves and voices. A declined
selection export has no playback result.

This is a report-only tool. Inspect the original and reduced scripts before
classifying an unexpected change. A legitimate notation rewrite or a
difference already present in an older seed can affect the verdict.
