# Agent trials

Build app/bscore/bscore first. Run from the repository root with a fresh private directory for every invocation.

```sh
python3 tools/agent-evals/eval.py "$results/smoke" --skill
python3 tools/agent-evals/eval.py "$results/xml" --agent codex
python3 tools/agent-evals/eval.py "$results/text" --agent codex --skill
```

Run `sh tools/agent-evals/smoke.sh` to exercise the CLI, JSON diagnostics and fixes, and installation in a temporary home. Append paths to known clean scores to require a clean check for each one, for example `sh tools/agent-evals/smoke.sh "$REFERENCE"/corpus/big/*`.

Repeat the last two Python commands with claude. Use --task repair for one trial. The default smoke run renders three original pages and exercises each checker with a correct and an incorrect submission without invoking a model. In this mode --skill also converts each reference score to compact text, checks it, saves and checks the project, compares the text and grades the reopened score against the original MusicXML. On the verses, transpose, repair, extract and practice tasks it also runs the edits against input.musicxml, checks the saved projects and independently grades their MusicXML exports. The pitch edits must match their dry runs. Five variants of the transpose input change the second bar’s key or playback tempo at beat 1 or 3, including a change from 120 to 120.25 BPM. A practice variant changes only the alto key in bar 2. Each change must appear in the diff and survive a round trip through compact text and a saved project. For a mid-bar key, the diff must also agree with the independent grader about any loss on MusicXML export. This tests the workflow only. It gives no evidence about model performance. Use isolated agent profiles without preinstalled skills for the baseline. Only run live trials when authorized. The trials save the prompt inputs and model transcripts outside the checkout. Keep them private.

Record the CLI and model versions. Compare first and final passes on the same tasks. Count recovered initial failures, incomplete runs, and incorrect results claimed as complete separately. Read the transcript to distinguish a genuine diagnosis and fix from two submitted guesses. Review whether feedback located the error and led to a correction in one round. Report wall seconds, usage counters and tool calls alongside these counts. The trials have fixed inputs. Model sampling is uncontrolled.

In skill trials, preserve each first compact draft as first1.bstext, first2.bstext and so on before checking or converting it. The grader reads these files first, even if there is also a converted project. A draft that cannot be imported counts as an error. Direct edits can use a first project or MusicXML file. Final scores must be MusicXML or, in skill trials, MSCZ. The range answer stays plain text in both modes.

The summary counts each attempted task. A missing first submission, including an incomplete set of practice files, goes into `first_missing`. Only a submitted wrong answer followed by a correct final answer counts as `recovered`. Divide that count by `first_errors` when there are errors. A DONE verdict with a missing or incorrect deliverable counts as `false_done`. Explicit INCOMPLETE verdicts, unknown verdicts and nonzero process exits are recorded separately. Exit failures can overlap the other counts.

The checker compares the part list and its matching bodies in declared order, key, meter, playback tempo (MusicXML sound tempo, default 120), instrument transposition, measure count, bar, onset, duration, pitch spelling, chord membership, ties, syllabic marks and verse text. Before grading a draft or native project, it rejects any change in key or tempo between the submission and its grading export. The fixed targets use keys and tempos that survive export. Use partwise MusicXML for these exercises. A chord may list pitches in either order. Splitting it into separate simultaneous attacks fails. The checker does not grade layout or timbre. The arrangement task fixes the voicing so a musically valid alternative cannot fail an open-ended prompt.
