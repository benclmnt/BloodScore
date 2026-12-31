#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Does actions to each thing of the first page of scores in the studio, one after the other in one app, and audits and undoes each.

usage: tools/every.py SECONDS START ACTIONS SCORES-FILE

ACTIONS are separated by commas; those joined by + are done together to each thing, and
cmd-also/K or shift-also/K before them selects the thing K further on as well, or the range up to it. SCORES-FILE lists the scores, one a line. Each action with each score
is a job; it begins with job START and stops after SECONDS, telling where, so that a long round can be done in pieces. FROM and COUNT (0 and
250) say which things of a page, STUDIO names another binary than app/studio/studio. Opens no window.
"""
import collections
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUDIO = os.environ.get('STUDIO', ROOT + '/app/studio/studio')
THINGS = f"every/{os.environ.get('FROM', 0)}/{os.environ.get('COUNT', 250)}"
HANGS = 20


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    seconds, start = float(sys.argv[1]), int(sys.argv[2])
    scores = open(sys.argv[4]).read().splitlines()
    jobs = [(f, a) for a in sys.argv[3].split(',') for f in scores if f]
    begun, n, tried = time.monotonic(), start, 0
    found = collections.OrderedDict()
    while n < len(jobs) and time.monotonic() - begun < seconds:
        score, action = jobs[n]
        n += 1
        with tempfile.TemporaryDirectory() as home:
            try:
                p = subprocess.run([STUDIO, '--dry', '--do', f'{THINGS}/{action}', score], env=dict(os.environ, HOME=home)
                                   , capture_output=True, text=True, errors='replace', timeout=HANGS)
                lines, bad = (p.stdout + p.stderr).splitlines(), p.returncode
            except subprocess.TimeoutExpired as e:
                lines, bad = (e.stderr or b'').decode(errors='replace').splitlines() + ['hangs'], 1
        name = os.path.basename(score)
        for x in lines:
            if x.startswith('fault '):
                found.setdefault((action, x.split(': ', 1)[1][:60]), []).append(f'{name}: {x[:260]}')
            elif x.startswith('tried '):
                tried += int(x[6:])
            elif x.startswith('no such step now: '):
                found.setdefault((action, x), [f'{name}: {x}'])
        if bad:
            found.setdefault((action, 'stops'), []).append(f"{name}: {' | '.join(lines[-6:])[:500]}")
    print(f'jobs {start} to {n} of {len(jobs)}, {tried} things, {time.monotonic() - begun:.0f} s')
    for (action, _), places in found.items():
        print(f'{len(places)}x {action}: {places[0]}')
    sys.exit(1 if found else 0)


main()
