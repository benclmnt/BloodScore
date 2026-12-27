# Actions on each thing of the first page: every.py SECONDS START ACTIONS SCORES-FILE ; goes on from START, prints where it stopped
import sys, subprocess, tempfile, os, time, collections
secs, start, acts = float(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(',')
scores=[l for l in open(sys.argv[4]).read().split('\n') if l]
jobs=[(f,a) for a in acts for f in scores]
t0=time.time(); tried=0; n=start; bad=collections.OrderedDict()
while n < len(jobs) and time.time()-t0 < secs:
    f,a=jobs[n]; n+=1
    with tempfile.TemporaryDirectory() as h:
        try:
            p=subprocess.run(['out/studio-every','--dry','--do',f'audit-start,every/{os.environ.get("FROM",0)}/{os.environ.get("COUNT",250)}/{a}',f],env={**os.environ,'HOME':h},capture_output=True,text=True,errors='replace',timeout=20); out=p.stdout+p.stderr; rc=p.returncode
        except subprocess.TimeoutExpired as e: out=(e.stderr or b'').decode(errors='replace')+'\nHANG'; rc=-1
    lines=out.split('\n')
    for l in lines:
        if l.startswith('fault '): bad.setdefault((a,l.split(': ',1)[1][:60]),[]).append((os.path.basename(f),l[:260]))
        if l.startswith('tried '): tried+=int(l[6:])
    if rc: bad.setdefault((a,'STOP'),[]).append((os.path.basename(f),' | '.join(lines[-6:])[:500]))
print(f'jobs {start}..{n} of {len(jobs)}, {tried} tried, {time.time()-t0:.0f} s')
for (a,k),v in bad.items(): print(f'{len(v)}x {a}: {v[0][0]}: {v[0][1]}')
