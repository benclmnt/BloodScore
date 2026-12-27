<!-- SPDX-License-Identifier: MIT -->
# Scores with Claude Code or Codex

Put bscore on PATH. Run sh skills/install.sh from the checkout to link the two skills for both clients. See the [worked example and format](../skills/bloodscore/SKILL.md) and [transcription workflow](../skills/bloodscore-transcribe/SKILL.md).

## Check a correction

    bscore --text song.mscz --part 1 --bars 3-4
    bscore edit song.mscz --dry-run 'set bar 3 beat 2 part 1 voice 1 to E4 quarter'
    bscore edit song.mscz -o fixed.mscz 'set bar 3 beat 2 part 1 voice 1 to E4 quarter'
    bscore --diff song.mscz fixed.mscz
    bscore check fixed.mscz --json
    bscore --lyrics-check fixed.mscz
    bscore --render fixed.mscz --bars 3-4 -o proof.png

Expect just one changed voice. Diff exits 1 when it shows changes. Compare proof.png with the source before reporting success. A crop covers a rectangle on one page, so it may include neighboring music. Use smaller ranges for page breaks.

## Input limits

The compact format handles regular bars, one staff per declared part, up to four voices, and a fixed key and tempo. A new meter line before the first row of a bar changes its time signature for every staff. A word or hold can continue on a later bar in the same voice and verse. The text view is a summary. Multi-staff parts appear as separate staff rows. Do not use it to reconstruct arbitrary projects. The ABC reader accepts one melody in a major key, explicit L:1/4 or L:1/8, whole bars per line, rests, ties and optional w: lyrics with bar checkpoints. Use ^ for sharp, _ for flat and = for natural. Accidentals apply to the letter through the bar. Fractional lengths must produce a supported plain or dotted note value. For example, save these lines as steps.abc and run `bscore --text steps.abc` to check the F sharps.

    X:1
    T:Steps
    M:4/4
    L:1/4
    K:G
    F =F F/ F/ G | F2 G2 |]
    w: Up and on we go | back home

Check flags structural issues and likely transcription errors. Vocal ranges are approximate. A missing syllable in an existing score may be an intentional skip. Compare the lyric chart with the page. Keep a separate source and verify the reopened project.
