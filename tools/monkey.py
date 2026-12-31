#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Throws random actions at the studio (offscreen) and reports crashes and hangs, each cut down to the fewest steps.

usage: tools/monkey.py FIRST LAST LENGTH [--audit] [--pairs] [--dry] [--worst] [--cuts] [--hidden] [--land] [--about THEME] SCORE...

Seeds FIRST..LAST make sequences of LENGTH steps, each run on one of the scores. The same seed gives the same steps
as long as the actions stay the same. --audit also checks after each run that what is shown is what a new layout gives,
that undo and redo bring back what was there, and that a save reads back as it was (app/studio/audit.blood). --pairs opens two scores in
each run, and goes from one to the other in the middle of drags. Each run is an app of its own, so those that draw are at least two
seconds apart, and one at a time however many of these scripts run (AGENTS.md, "Go easy on the window server"): prefer --dry, which draws no
window and doesn't wait, also for a Mac at which nobody is logged in. --worst
leaves out of an audit how the text of a save differs, as long as the save is not refused. Build app/studio/studio with --symbols for
names in backtraces; STUDIO names another binary. --cuts saves a few selected ranges as scores of their own after the steps, instead of an audit. --about takes
only actions that belong together (THEMES: input, time, grace, bars, cells, voices), a few clicks and staves among them. --hidden starts each run with a
voice hidden in a part and a staff linked. --land drops cells of the palettes on LENGTH things of the first page instead of the usual steps, some with an
undo. @FILE stands for the scores FILE lists, one a line. Runs one at a time, each with a new HOME, so that a sequence does the
same wherever it comes. Leaves out actions that reach outside the app: files, the clipboard, sound and links.
"""
import contextlib
import fcntl
import os
import random
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDIO = os.environ.get('STUDIO', ROOT + '/app/studio/studio')
SECONDS = 60
DRY = '--dry' in sys.argv
WORST = '--worst' in sys.argv
CUTS = '--cuts' in sys.argv
LAND = '--land' in sys.argv
# A run takes a fraction of a second, so while a hang is cut down this is long enough.
HANGS = 10
# How long one failure is cut down; what is left then is printed. With pauses between the runs it takes longer.
SHRINK = 60 if DRY else 240
# Seconds between the starts of two apps that draw.
PAUSE = 2
OUTSIDE = re.compile(r'(file-|quit|restart|fullscreen|online|help|about|report|ask|play|stop|rewind|record|midi|check-update|print|manage|preference'
                     r'|revert|factory|open|dev|diagnostic|dock|show-cloud|leave|community|load-style|save-style|add-image|copy-lyrics|pause$|loop'
                     r'|metronome|countin|palette-search|find$)')
# What undo doesn't take back.
VIEWS = re.compile(r'show-|view-mode|parts$|concert|toggle-mmrest')
COMMON = ['note-input', 'select-next-measure', 'select-next-chord', 'action://notation/undo', 'action://notation/undo', 'action://notation/redo'
          , 'next-element', 'notation-select-all', 'action://notation/copy', 'action://notation/paste']
TEXTS = ['lyrics', 'chord-text', 'staff-text', 'tempo', 'figured-bass', 'rehearsalmark-text', 'fingering-text', 'expression-text', 'add-dynamic'
         , 'roman-numeral-text', 'nashville-number-text', 'title-text', 'edit-element', 'edit-element', 'system-text', 'sticking-text']
WORDS = ['a', 'la', 'C#m7b5/G', '6 4', 'mf', 'Allegro', '1', 'x y', 'ü', '%', 'II', '5#', 'p']
GOES = ['next-syllable', 'next-word', 'add-melisma', 'next-text-element', 'prev-text-element', 'next-lyric-verse', 'select-next-chord', 'action://notation/cancel'
        , 'next-beat-TEXT', 'prev-beat-TEXT', 'prev-lyric-verse', 'text-sup', 'advance-4', 'text-b', 'advance-longa', 'action://notation/undo']
ARROWS = ['pitch-up', 'pitch-down', 'pitch-up-octave', 'pitch-down-octave', 'notation-move-left', 'notation-move-right', 'notation-move-left-quickly'
          , 'notation-move-right-quickly', 'next-handle']

MODES = ['note-input-' + m for m in ['by-note-name', 'by-duration', 'rhythm', 'repitch', 'realtime-auto', 'realtime-manual', 'timewise']] + ['note-input']
PADS = ['pad-note-' + n for n in ['1', '2', '4', '8', '16', '32']] + ['pad-dot', 'pad-dot2', 'pad-rest']
TUPLETS = ['duplet', 'triplet', 'quadruplet', 'quintuplet', 'sextuplet', 'septuplet', 'nonuplet']
ENTER = ['note-' + c for c in 'abcdefg'] + ['chord-c', 'chord-g', 'rest', 'tie', 'chord-tie', 'realtime-advance', 'realtime-advance', 'insert-c', 'interval3', 'interval-5']
UNDO = ['action://notation/undo', 'action://notation/undo', 'action://notation/redo', 'action://notation/cancel']
VOICE = ['voice-1', 'voice-2', 'voice-3', 'voice-x12', 'voice-x13', 'voice-assignment-all-in-staff']
MOVE = ['select-next-chord', 'select-prev-chord', 'select-next-measure', 'select-prev-measure', 'notation-select-all', 'next-element', 'first-element', 'staff/0/0', 'select-end-line', 'notation-move-right', 'notation-move-left']
TIME = ['time-delete', 'insert-measure', 'append-measure', 'split-measure', 'join-measures', 'action://notation/delete', 'explode', 'implode', 'slash-fill', 'slash-rhythm', 'half-duration', 'double-duration'
        , 'inc-duration-dotted', 'dec-duration-dotted', 'repeat-sel', 'action://notation/copy', 'action://notation/paste', 'action://notation/cut', 'notation-paste-half', 'notation-paste-double', 'notation-swap', 'reset-groupings', 'toggle-insert-mode', 'full-measure-rest']
GRACE = ['acciaccatura', 'appoggiatura', 'grace4', 'grace16', 'grace32', 'grace8after', 'grace16after', 'grace-note-bend', 'pre-bend', 'slight-bend', 'standard-bend', 'dive', 'pre-dive', 'dip', 'scoop', 'add-trill', 'add-turn', 'add-mordent']
LINES = ['add-slur', 'add-hairpin', 'add-hairpin-reverse', 'add-8va', 'add-8vb', 'add-noteline', 'lv', 'tie', 'chord-tie', 'hammer-on-pull-off', 'extend-to-next-note', 'add-fretboard-diagram', 'add-dynamic', 'pitch-up', 'pitch-down', 'pitch-up-octave', 'move-up', 'move-down', 'mirror-note', 'flip', 'string-above', 'string-below', 'transpose-up', 'transpose-down', 'cross-staff-beaming', 'beam-join', 'beam-none', 'fret-3', 'top-staff', 'select-staff-below', 'select-staff-above', 'select-similar', 'select-similar-range']
BARS = ['insert-measures-at-start-of-score', 'insert-measures-after-selection', 'insert-measure', 'append-measures', 'split-measure', 'join-measures', 'del-empty-measures', 'empty-trailing-measure', 'insert-vbox', 'append-vbox', 'insert-hbox', 'insert-textframe', 'insert-staff-type-change', 'system-break', 'page-break', 'section-break', 'measures-per-system', 'make-into-system', 'toggle-system-lock', 'apply-system-lock', 'move-measure-to-next-system', 'move-measure-to-prev-system', 'toggle-mmrest', 'concert-pitch', 'instrument-change-text', 'change-instrument', 'clef-bass', 'clef-violin', 'repeat-sel', 'time-delete']
# All that the app starts with; the numbers of cells go round.
PALETTES = 29
CELLS = [f'cell/{i}/{j}' for i in range(PALETTES) for j in range(12)]
# Actions that meet too rarely among all of them.
THEMES = {
    'input': MODES + PADS * 2 + TUPLETS + ENTER * 2 + UNDO + VOICE + MOVE
    , 'time': PADS + TUPLETS + UNDO + VOICE + MOVE * 2 + TIME * 2
    , 'grace': PADS[:5] + UNDO + VOICE[:3] + MOVE * 2 + GRACE * 2 + LINES + TIME + ENTER[:7] + ['note-input']
    , 'bars': UNDO + MOVE * 2 + BARS * 2 + TIME + LINES[:5] + ['triplet', 'pad-note-4', 'note-input', 'note-c']
    , 'cells': UNDO + MOVE * 3 + CELLS + TIME + BARS
    # The cells are measure repeats.
    , 'voices': UNDO + MOVE * 2 + VOICE * 4 + ['voice-4', 'voice-x23', 'voice-x14'] + TIME + TUPLETS + [f'cell/10/{i}' for i in range(4)] * 3
}


def actions(audit):
    src = ''.join(open(f'{ROOT}/app/studio/{f}').read() for f in ['tables_gen.blood', 'tables.blood'])
    missing = open(ROOT + '/app/studio/missing.blood').read().split('const TYPING')[0]
    out = sorted(set(re.findall(r'code: "([^"]+)"', src)))
    return [c for c in out if not OUTSIDE.match(c) and f'"{c}"' not in missing and not (audit and VIEWS.match(c))]


def sequence(seed, length, codes, audit):
    r = random.Random(seed)
    out = ['parts', 'open-parts', 'tab/0'] if r.random() < .2 else []
    # Of its own, so that the other steps of a seed stay as they were.
    hidden = random.Random(-seed - 3)
    if out and hidden.random() < .5:
        out += [f'tab/{hidden.randrange(1, 3)}', f'show-voice/0/{hidden.randrange(4)}', 'tab/0']
    if r.random() < .5:
        out.append(r.choice(['view-mode-continuous', 'view-mode-single']))
    # What a panel shows depends on the selection. The one with palettes is there otherwise.
    if r.random() < .5:
        out.append(r.choice(['properties', f'layout/{r.randrange(3)}']))
    if audit:
        out.append('audit-start')
    for _ in range(length):
        x = r.random()
        if x < .06:
            out.append(f"{r.choice(['', '', '', 'cmd-', 'cmd-shift-'])}haul/{r.randrange(40)}/{r.randrange(-150, 150)}/{r.randrange(-60, 60)}")
            out += r.choices(ARROWS, k=r.randrange(5))
        elif x < .1:
            out.append(f"{r.choice(['', '', '', 'cmd-'])}pull/{r.randrange(6)}/{r.randrange(-300, 300)}/{r.randrange(-80, 80)}")
        elif x < .25:
            out.append(f"{r.choice(['click', 'click', 'shift-click', 'cmd-click', 'shift-point'])}/{r.randrange(300, 900)}/{r.randrange(150, 700)}")
        elif x < .35:
            out.append(r.choice(COMMON))
        elif x < .42:
            out.append(f'cell/{r.randrange(PALETTES)}/{r.randrange(1000)}')
        elif x < .46:
            out.append(f'tab/{r.randrange(3)}')
        elif x < .49:
            out.append(f'staff/{r.randrange(4)}/{r.randrange(5)}')
        elif x < .492:
            out.append(r.choice(['properties', f'layout/{r.randrange(3)}']))
        elif x < .495:
            out.append(r.choice(['markings', f'markings/{r.randrange(4)}/{r.randrange(8)}']))
        elif x < .5:
            out += ['notation-select-all', 'time-delete']
        elif x < .51:
            out += ['hiding'] + [f'hiding/{r.randrange(8)}' for _ in range(r.randrange(1, 4))]
        elif x < .54:
            out += ['select-next-measure'] * r.randrange(3) + [f"{r.choice(['', 'alt-'])}shove/{r.randrange(-300, 600)}/{r.randrange(-100, 300)}"]
        elif x < .6:
            out += [f'set/{r.randrange(60)}/{r.randrange(8)}'] * r.randrange(1, 3)
        elif x < .63:
            out.append(r.choice(TEXTS))
            for _ in range(r.randrange(4)):
                out += [f'type/{r.choice(WORDS)}', r.choice(GOES)]
        elif x < .64:
            out.append(f'alt-click/{r.randrange(300, 900)}/{r.randrange(150, 700)}')
        else:
            out.append(r.choice(codes))
    return out


def about(theme, seed, length, audit):
    r = random.Random(seed)
    out = ['parts', 'open-parts', f'tab/{r.randrange(3)}'] if r.random() < .3 else []
    if audit:
        out.append('audit-start')
    for _ in range(length):
        x = r.random()
        if x < .08:
            out.append(f"{r.choice(['click', 'click', 'shift-click'])}/{r.randrange(300, 900)}/{r.randrange(150, 700)}")
        elif x < .1:
            out.append(f'staff/{r.randrange(4)}/{r.randrange(5)}')
        else:
            out.append(r.choice(THEMES[theme]))
    return out


def hidden(steps, seed):
    """The steps after a voice was hidden in a part and a staff linked, in the score or in that part."""
    r = random.Random(-seed - 4)
    tab = r.randrange(2)
    return (['parts', 'open-parts', 'tab/1', f'show-voice/0/{r.randrange(3)}', f'tab/{tab}', 'staff/0/0', 'audit-start']
            + [x for x in steps if x not in ('parts', 'open-parts')])


def landings(seed, length, audit):
    """Drops cells with the pointer, each on something."""
    r = random.Random(seed)
    out = ['parts', 'open-parts', f'tab/{r.randrange(3)}'] if r.random() < .3 else []
    if r.random() < .2:
        out.append(r.choice(['view-mode-continuous', 'view-mode-single']))
    if audit:
        out.append('audit-start')
    for _ in range(length):
        # Also into the middle of entering notes and text.
        if r.random() < .25:
            out += [r.choice(COMMON + TEXTS), f'type/{r.choice(WORDS)}']
        out.append(f'land/{r.randrange(PALETTES)}/{r.randrange(1000)}/{r.randrange(100000)}')
        if r.random() < .4:
            out.append('action://notation/undo')
    return out


def cuts(seed):
    """Selects ranges, near and far, and saves each."""
    r = random.Random(-seed - 2)
    out = ['action://notation/cancel'] * 3
    for _ in range(4):
        x, y = r.randrange(300, 900), r.randrange(150, 700)
        out += [f'click/{x}/{y}', f'shift-click/{x + r.randrange(-300, 500)}/{y + r.randrange(-200, 200)}'] + ['select-next-measure'] * r.randrange(3) + ['save-selection']
    return out + ['notation-select-all', 'save-selection']


def between(steps, seed, score):
    """The steps with others among them that begin a drag, may show another score, and go on."""
    r = random.Random(-seed - 1)
    point = lambda: f'{r.randrange(300, 1300)}/{r.randrange(100, 800)}'
    out = []
    for s in steps:
        out.append(s)
        if r.random() < .25:
            out.append(r.choice([f'press/{point()}', f'carry/{r.randrange(PALETTES)}/{r.randrange(1000)}/{point()}', f'{r.choice(["shift-", "cmd-shift-"])}press/{point()}']))
            for _ in range(r.randrange(1, 5)):
                out.append(r.choice([f'drag-to/{point()}', f'drag-to/{point()}', f'tab/{r.randrange(4)}', f'open/{r.choice(score)}', 'file-close', 'action://notation/undo']))
            # The window is drawn after the last step only, so some runs end during a drag.
            if r.random() < .15:
                return out
            out.append(r.choice(['release', 'release', f'drop/{r.randrange(PALETTES)}/{r.randrange(1000)}/{point()}']))
    return out


@contextlib.contextmanager
def turn():
    """Waits until no other app of these scripts draws, and the last one started long enough ago."""
    if DRY:
        yield
        return
    with open(f'/tmp/studio-draws-{os.getuid()}', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        time.sleep(min(PAUSE, max(0, os.fstat(lock.fileno()).st_mtime + PAUSE - time.time())))
        os.utime(lock.fileno())
        yield


def run(score, steps, audit, seconds=SECONDS):
    """What went wrong, or None."""
    if audit:
        steps = (steps if 'audit-start' in steps else ['audit-start'] + steps) + ['action://notation/cancel'] * 3 + ['audit']
    with turn(), tempfile.TemporaryDirectory() as home:
        try:
            p = subprocess.run([STUDIO, *(['--dry'] if DRY else ['--shot', home + '/shot.png']), '--do', ','.join(steps), *score], capture_output=True, text=True, timeout=seconds
                               , env=dict(os.environ, HOME=home))
        except subprocess.TimeoutExpired:
            return 'hangs'
    if p.returncode:
        return p.stderr or f'exit status {p.returncode}'
    # A save that is refused comes first: that is what a user can't get around.
    found = sorted(re.findall(r'^audit: .*', p.stderr, re.M), key=lambda x: 'refused' not in x)
    if WORST:
        found = [x for x in found if not x.startswith('audit: save: score')]
    # A cut that a measure repeat doesn't survive is refused on purpose.
    found = [x for x in found if 'a measure repeat needs its entire group' not in x]
    found += sorted(set(re.findall(r'^no such step now: .*', p.stderr, re.M)))
    return '\n'.join(found) or None


def kind(error):
    if not error:
        return None
    m = re.search(r'blood trap: (\w+) in \S+ at ([\w/.]+:\d+)', error)
    return f'{m[1]} {m[2]}' if m else re.sub(r'0x\w+|\d+', '', error.split('\n')[0])[:70]


def shrink(score, steps, want, audit):
    seconds = HANGS if want == 'hangs' else SECONDS
    size = max(1, len(steps) // 2)
    end = time.monotonic() + SHRINK
    while True:
        i = 0
        while i < len(steps):
            if time.monotonic() > end:
                return steps
            fewer = steps[:i] + steps[i + size:]
            if kind(run(score, fewer, audit, seconds)) == want:
                steps = fewer
            else:
                i += size
        if size == 1:
            return steps
        size //= 2


def main():
    args = [a for a in sys.argv[1:] if a not in ('--audit', '--pairs', '--dry', '--worst', '--cuts', '--hidden', '--land')]
    audit = '--audit' in sys.argv
    theme = args.pop(args.index('--about') + 1) if '--about' in args else None
    args = [a for a in args if a != '--about']
    if theme and theme not in THEMES:
        sys.exit(f'no such theme: {theme}')
    # The audit compares a score with itself, and with two the other may be in front at the end.
    if len(args) < 4 or audit and '--pairs' in sys.argv:
        sys.exit(__doc__)
    first, last, length = map(int, args[:3])
    scores = sorted(x for a in args[3:] for x in (open(a[1:]).read().splitlines() if a[0] == '@' else [a]))
    for x in scores:
        if not os.path.exists(x):
            sys.exit(f'no such score: {x}')
    codes = actions(audit)
    found = {}
    for seed in range(first, last):
        score, steps = scores[seed % len(scores)], about(theme, seed, length, audit) if theme else landings(seed, length, audit) if LAND else sequence(seed, length, codes, audit)
        score = [score]
        if '--hidden' in sys.argv:
            steps = hidden(steps, seed)
        if '--pairs' in sys.argv:
            score.append(scores[(seed * 7 + 1) % len(scores)])
            steps = between(steps, seed, score)
        if CUTS:
            steps += cuts(seed)
        error = run(score, steps, audit)
        if error:
            found.setdefault(kind(error), []).append((seed, score, steps))
            print(f'seed {seed}: {error[:300]}', file=sys.stderr, flush=True)
    print(f'{last - first} runs, {sum(map(len, found.values()))} failed in {len(found)} ways', flush=True)
    for want, runs in found.items():
        seed, score, steps = min(runs, key=lambda x: len(x[2]))
        steps = shrink(score, steps, want, audit)
        print(f"{len(runs)}x {want}\n   seed {seed}, {' '.join(score)}\n   {','.join(steps)}", flush=True)
    sys.exit(1 if found else 0)


main()
