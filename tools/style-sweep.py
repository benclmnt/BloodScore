# SPDX-License-Identifier: MIT
# Styles changed one at a time, laid out by both programs (one score after another):
#   python3 tools/style-sweep.py PART/OF [REGEX]     every style in scores that use it; report in out/sw/report*.txt
#   python3 tools/style-sweep.py SID [VALUE] [STEP]  one style in every STEPth vtest score; VALUE as "('attributes','text')"
# EX=1 takes the other enum values, SEED=x other scores. BSCORE is the program to check.
import collections,sys,os,re,glob,json,zipfile,random,subprocess,shutil,importlib.util,hashlib
spec=importlib.util.spec_from_file_location('dd','tools/drawdiff.py'); dd=importlib.util.module_from_spec(spec); spec.loader.exec_module(dd)
R=(os.environ.get('REFERENCE') or os.path.join(os.path.dirname(subprocess.run(['git','rev-parse','--path-format=absolute','--git-common-dir'],capture_output=True,text=True,check=True).stdout.strip()),'reference'))+'/'
M=R+'MuseScore 4.app/Contents/MacOS/mscore'
V=R+'src/vtest/scores/'; F=R+'src/src/engraving/tests/all_elements_data/'
vals=collections.defaultdict(collections.Counter)
for f in glob.glob(V+'*.mscz'):
    try: m=zipfile.ZipFile(f).read('score_style.mss').decode()
    except KeyError: continue
    for a,b,c in re.findall(r'^    <(\w+)( [^>]*?)?(?:/>|>(.*)</\w+>)$',m,re.M): vals[a][(b.strip(),c)]+=1
ty={}
for a,b in re.findall(r'styleDef\((\w+),\s*(.*)\),',open(R+'src/src/engraving/style/styledef.cpp').read()): ty[a]=b.strip()
def change(n):
    """another value for a style, as (attributes, text)"""
    d=ty[n]; cur=vals[n].most_common(1)
    cur=cur[0][0] if cur else None
    others=[v for v,_ in vals[n].most_common() if v!=cur]
    if d in('true','false'): return ('','0' if d=='true' else '1')
    if 'FontFace' in n: return ('','FreeSerif' if d=='"Edwin"' else 'Edwin')
    if n in('musicalSymbolFont','musicalTextFont'): return ('','Bravura' if n=='musicalSymbolFont' else 'Bravura Text')
    if 'Align(' in d: return ('','right,top' if 'RIGHT' not in d else 'left,center')
    if 'Color' in d: return ('r="200" g="20" b="60" a="255"','')
    if 'PointF' in d or 'Pair' in d or 'SizeF' in d or 'ScaleF' in d:
        if cur and 'w=' in cur[0]: return (re.sub(r'"([^"]*)"',lambda m:'"%g"'%(float(m[1])*1.3+.5),cur[0]),'')
        if cur and 'x=' in cur[0]: return (re.sub(r'"([^"]*)"',lambda m:'"%g"'%(float(m[1])*1.5+.75),cur[0]),'')
        return None
    if '_sp' in d or re.fullmatch(r'[-\d. /*]+( / INCH)?|[\d.]+ / INCH|\d+',d) or re.fullmatch(r'-?[\d.]+',d):
        try: x=float(cur[1]) if cur else float(re.match(r'-?[\d.]+',d)[0])
        except ValueError: return None
        if re.fullmatch(r'\d+',d): return ('','%d'%(int(x)+1))
        return ('','%g'%(x*1.5+(.25 if '_sp' in d else 0)+(.2 if x==0 else 0)))
    if d.startswith('int(FontStyle') : return ('','3' if cur and cur[1]!='3' else '1')
    if 'FrameType' in d: return ('','1' if 'NO_FRAME' in d else '2')
    if 'String' in d or d.startswith('"'): return ('','xyz')
    man={'AlignH::':['right','left','center'],'LineType::':['dashed','dotted'],'TimeSigVSMargin':['rightAlignToBarline','createSpace'],'TimeSigStyle':['narrow','large'],'NoteSpellingType':['german','solfeggio'],'TextStyleType':['tempo','staff'],'RepeatPlayCountPreset':['xn','playNTimes'],'RHTappingSymbol':['P','Plus']}
    for a,b in man.items():
        if a in d: return ('',[x for x in b if x!=(cur or ('',''))[1]][EX%2 if EX%2<len([x for x in b if x!=(cur or ('',''))[1]]) else 0])
    g=re.fullmatch(r'PropertyValue\((?:double\()?([\d.]+)\)*',d)
    if g: return ('','%g'%(float(g[1])*1.4))
    if others: return random.Random(n).choice(others)
    if cur and re.fullmatch(r'\d+',cur[1]): return ('','%d'%(int(cur[1])+1 if cur[1]!='1' else 0))
    return None
EX=int(os.environ.get('EX','0'))
names=[os.path.basename(f)[:-5] for f in sorted(glob.glob(V+'*.mscz'))]
key=[('lyrics','lyrics'),('tuplet','tuplets'),('beam','beams|small-beams'),('hairpin','hairpin|dynamics'),('dynamic','dynamics'),('slur','slur'),('tie','tie|slur'),('ottava','ottava|text-line'),('pedal','pedal'),('trill','ornament'),('vibrato','vibrato'),('harmony|chordSymbol|extension|modifier|polychord','harmony'),('nashville|roman','harmony'),('chordBracket','chordBracket'),('fret','fret|harmony'),('volta','volta|play-count'),('mmRest|multiMeasure','mmrest'),('measureRepeat|oneMeasure|fourMeasure','measure-repeat|mmrest'),('measureNumber','measure-number|system'),('gliss','gliss'),('arpeggio','arpeggio'),('accidental','accidental'),('keysig|keySig','keysig|courtesy|accidental'),('timesig|timeSig','imesig|imeSig|courtesy'),('clef','clef|courtesy'),('barline|BarLine|barLine|repeat','barline|bracket|play-count|changes'),('bracket','bracket'),('articulation|artic','articulation|chord-layout'),('ornament','ornament'),('fermata','fermata'),('breath|caesura','breath'),('tremolo','trem'),('grace','grace'),('stem','stem|beams|chord-layout'),('flag','flag'),('dot','dots|chord-layout'),('ledger','ledger'),('figured','figured'),('bend|Bend|dive','guitar|bend'),('tablature|tab|Tab','tab'),('hammerOn|hopo','hopo'),('letRing|palmMute|let','line|bend|tab'),('tempo','tempo|system-obj'),('rehearsal','system|kerning|marker'),('fingering|Fingering','fingering'),('harp','harp'),('instrument|longInst|shortInst|part','instrument|system'),('header|footer|pageNumber|title|copyright','header|page|frame|text'),('staff|system|Staff','staff|system|valign'),('expression','expression'),('sticking','sticking'),('capo','capo'),('marker|jump|repeatPlay|segno|coda','marker|jump|play-count'),('ambitus','ambitus'),('noteLine|textLine|Line','line'),('parenthes|Paren','paren'),('laissezVib|lv','lv'),('partial','partial'),('minNote|Distance|padding|spac','spac|kerning|chord-layout'),('mag|small','small'),('chordline','chordline|chordLine'),('rest','rests|mmrest'),('concert','instrument-change'),('note|head','note|chord-layout'),('divider','divider'),('frame','frame')]
def picks(n):
    r=random.Random(n+os.environ.get('SEED','')); L=[]
    for a,b in key:
        if re.search(a,n,re.I if a.islower() else 0): L+= r.sample([x for x in names if re.search(b,x)],min(3,len([x for x in names if re.search(b,x)])))
    r.shuffle(L); return ['@layout_elements']+list(dict.fromkeys(L))[:4]+r.sample(names,1)
def put(m,n,v,close):
    a,t=v; tag=f'<{n}{" "+a if a else ""}>{t}</{n}>' if t else f'<{n} {a}/>'
    m2,k=re.subn(r'<%s(?: [^>]*)?(?:/>|>.*?</%s>)'%(n,n),lambda _:tag,m,count=1)
    return m2 if k else m.replace(close,tag+close,1)
def make(d,n,v,src):
    if src[0]=='@':
        t=open(F+src[1:]+'.mscx').read(); o=f'{d}/{n}~{src[1:]}.mscx'
        open(o,'w').write(put(t,n,v,'</Style>')); return
    z=zipfile.ZipFile(V+src+'.mscz'); nm=f'{n}~{src}'
    with zipfile.ZipFile(f'{d}/{nm}.mscz','w') as o:
        for i in z.namelist():
            b=z.read(i)
            if i.endswith('.png'): continue
            if i.endswith('score_style.mss'): b=put(b.decode(),n,v,'</Style>').encode()
            if i.endswith('.mscx') and '/' not in i: i=nm+'.mscx'
            if i=='META-INF/container.xml': b=re.sub(rb'full-path="[^"/]*\.mscx"',b'full-path="%s.mscx"'%nm.encode(),b)
            o.writestr(i,b)
def job(b):
    k=hashlib.sha1(repr(b).encode()).hexdigest()[:10]; w=f'out/sw/w/{k}'; shutil.rmtree(w,1); os.makedirs(w+'/s'); os.makedirs(w+'/r'); os.makedirs(w+'/c')
    out=[]
    for n,v,src in b:
        try: make(w+'/s',n,v,src)
        except Exception as e: out.append((n,src,-3,repr(e)))
    for t,o in((M,'r'),(dd.BSCORE,'c')):
        try: subprocess.run([t,'-F','-t','--diagnostic-gen-drawdata',w+'/s','--diagnostic-output',w+'/'+o],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=240)
        except subprocess.TimeoutExpired: pass
    for n,v,src in b:
        f=f'{n}~{src.lstrip("@")}.json'
        if not os.path.exists(f'{w}/r/{f}'): out.append((n,src,None,0)); continue
        if not os.path.exists(f'{w}/c/{f}'): out.append((n,src,-1,0)); continue
        try:
            x,y=[dd.primitives(json.load(open(f'{w}/{q}/{f}'))) for q in 'rc']
            m=len(dd.unmatched(x,y,.02))+len(dd.unmatched(y,x,.02)); out.append((n,src,1-m/max(1,len(x)+len(y)),m))
        except Exception as e: out.append((n,src,-2,repr(e)[:80]))
    shutil.rmtree(w,1); return out
def across(n,v,st):
    J=[(n,v,s) for s in names[::st]]; R=[r for i in range(0,len(J),12) for r in job(J[i:i+12])]
    for r in sorted((r for r in R if r[2] is not None and r[2]!=1),key=lambda r:r[2]): print('%8.2f%% %6s %s'%(r[2]*100,r[3],r[1]))
    print(n,v,'exact',sum(r[2]==1 for r in R),'of',len(R))
if __name__=='__main__' and '/' not in sys.argv[1]:
    n=sys.argv[1]; across(n,eval(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2] else change(n),int(sys.argv[3]) if len(sys.argv)>3 else 1)
elif __name__=='__main__':
    p,q=map(int,sys.argv[1].split('/')); rx=sys.argv[2] if len(sys.argv)>2 else ''
    S=[n for n in ty if not re.match(r'user\d',n) and re.search(rx,n)]; none=[n for n in S if change(n) is None]
    J=[(n,change(n),s) for n in S if n not in none for s in picks(n)][p::q]
    B=[J[i:i+12] for i in range(0,len(J),12)]; print(len(S),'styles',len(none),'without value',len(J),'scores',flush=True)
    R=[r for b in B for r in job(b)]  # one at a time: other workers share the machine
    bad=sorted((r for r in R if r[2] is not None and r[2]!=1),key=lambda r:r[0])
    with open(f'out/sw/report{p}_{q}.txt','w') as o:
        for n,s,x,m in bad: o.write(f'{x*100:8.2f}% {m!s:>6} {n:42} {s:34} {change(n)}\n')
        o.write(f'exact {sum(r[2]==1 for r in R)} of {len(R)}; none {sum(r[2] is None for r in R)}\n'); o.write('no value: '+' '.join(none)+'\n')
    print(open(f'out/sw/report{p}_{q}.txt').read()[-3000:])
