# SPDX-License-Identifier: OFL-1.1
"""BloodScore Mono. All coordinates are pen drawings in a 600 × 1000 cell.

A broad nib for the stems, a thinner one for cross strokes, and a tilted
notehead for the dots. The cuts at the ends of the arcs are left exposed,
like the ends of a slur. No imported outlines, metrics or font inputs.
"""
from math import ceil, cos, hypot, pi, sin, sqrt, tan
from sys import argv
from pathlib import Path
from string import ascii_letters, digits, punctuation

from fontTools.agl import UV2AGL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont


class Punches:
    def __init__(self, bold, light=False, scale=1, cut=''):
        self.glyphs = {' ': []}
        self.stems = {}
        self.v, self.h = (126, 110) if bold else (76, 70)
        if light:
            # Match the finished vertical even when the cell narrows.
            self.v, self.h = round(50/scale), 50
        self.bold = bold
        self.even = cut == 'StemEven'
        self.lower(cut)
        self.upper()
        self.figures()
        self.signs()

    def ink(self, chars, path, hole=False):
        # Strokes add ink even across a join. Only a punch cuts it away.
        p, area = RecordingPen(), AreaPen(None)
        parse_path(path, p)
        p.replay(area)
        if (area.value > 0) != hole:
            back = RecordingPen()
            p.replay(ReverseContourPen(back))
            p = back
        for c in chars:
            self.glyphs.setdefault(c, []).append(p)

    def poly(self, chars, *xy):
        self.ink(chars, 'M' + ' '.join(map(str, xy)) + 'Z')

    def bar(self, chars, a, b, y, height=None):
        h = height or self.h
        self.poly(chars, a,y, b,y, b,y+h, a,y+h)

    def stem(self, chars, x, y=0, top=700, width=None):
        w = width or self.v
        self.bar(chars, x, x+w, y, top-y)
        for c in chars:
            self.stems.setdefault(c, set()).add((x, w))

    def slash(self, chars, a, y, b, z, width=None):
        w = (width or self.v) / 2
        dx, dy = b-a, z-y
        d = hypot(dx, dy)
        x, t = w*dy/d, -w*dx/d
        self.poly(chars, a-x,y-t, a+x,y+t, b+x,z+t, b-x,z-t)

    def oval(self, chars, a, y, b, z, hole=False, k=.57):
        x, t = (a+b)/2, (y+z)/2
        r, s = k*(x-a), k*(t-y)
        self.ink(chars, f'M{x} {z} C{x+r} {z} {b} {t+s} {b} {t} '
                 f'C{b} {t-s} {x+r} {y} {x} {y} C{x-r} {y} {a} {t-s} {a} {t} '
                 f'C{a} {t+s} {x-r} {z} {x} {z}Z', hole)

    def loop(self, chars, a, y, b, z, w=None, h=None, k=.59):
        w, h = w or self.v, h or self.h
        self.oval(chars, a,y,b,z, k=k)
        self.oval(chars, a+w,y+h,b-w,z-h, True, k-.015)

    def note(self, chars, x, y, r=None):
        # The same asymmetric ellipse dots i, j, the zero and the punctuation.
        r = r or (83 if self.bold else 68)
        self.ink(chars, f'M{x-r} {y-.32*r} C{x-r} {y+.64*r} {x+r} {y+1.27*r} {x+r} {y+.32*r} '
                 f'C{x+r} {y-.64*r} {x-r} {y-1.27*r} {x-r} {y-.32*r}Z')

    def open_round(self, char, height):
        w, h = self.v, self.h
        t, top = height/2, height+10
        self.ink(char, f'M535 {height-61} Q463 {top} 326 {top} C142 {top} 55 {height-87} 55 {t} '
                 f'C55 79 145 -10 318 -10 Q457 -10 544 62 L{536-h*.58} {54+h*.83} '
                 f'Q444 {h-10} 325 {h-10} Q{55+w} {h-10} {55+w} {t} '
                 f'Q{55+w} {top-h} 331 {top-h} Q441 {top-h} {530-h*.57} {height-52-h*.9}Z')

    def serpentine(self, char, height):
        # A tight upper loop and a wider foot. Adjust the spine independently
        # so the counters in the bold lowercase s do not fill in.
        t, z = height/2, height+10
        w, h = self.v, self.h
        r = h*.55
        lift = t*.23
        self.ink(char, f'M512 {height-43} Q432 {z} 308 {z} C158 {z} 77 {height-54} 77 {1.52*t} '
                 f'C77 {t+r*.4} 184 {t-r+lift} 301 {t-r} C395 {t-r-lift*.8} {535-w} {t*.88} {535-w} {t*.54} '
                 f'Q{535-w} {h-10} 297 {h-10} Q177 {h-10} {61+h*.43} {43+h*.94} '
                 f'L50 49 Q148 -10 292 -10 C445 -10 535 48 535 {t*.56} '
                 f'C535 {t-r*.35} 427 {t+r-lift} 310 {t+r} C216 {t+r+lift*.8} {77+w} {t*1.23} {77+w} {t*1.48} '
                 f'Q{77+w} {z-h} 310 {z-h} Q415 {z-h} {518-h*.46} {height-39-h}Z')

    def head(self, chars, left, right, top=510):
        # The four extremes stay on their alignment lines. Slide their
        # tangents instead of rotating a glyph (the stems remain plumb).
        for inset in (0,self.v):
            l,r,b,t=left+inset,right-inset,-10+inset,top-inset
            x,y=(r-l)/2,(t-b)/2
            j,lift=.56*x,.56*y
            self.ink(chars, f'M{l} {b+lift} C{l} {t-.67*y} {r-.67*x} {t} {r-j} {t} '
                     f'C{r-.20*x} {t} {r} {t-.20*y} {r} {t-lift} '
                     f'C{r} {b+.67*y} {l+.67*x} {b} {l+j} {b} '
                     f'C{l+.20*x} {b} {l} {b+.20*y} {l} {b+lift}Z', bool(inset))

    def heads(self):
        self.head('o',46,554)
        self.head('bp',72,554)
        self.head('dqg',46,528)
        self.head('a',54,517,330)
        self.ink('a','M86 428Q196 510 327 510Q517 510 517 319V0H467V313Q467 460 326 460Q218 460 111 387Z')
        self.ink('ce','M530 119C445 30 355 -10 217 -10C109 -10 49 49 49 153C49 345 235 510 397 510Q478 510 539 456L510 414Q457 460 397 460C253 460 99 309 99 153Q99 40 217 40Q375 40 498 157Z')
        self.ink('e','M500 421L527 467Q586 402 543 278L76 199L92 252L502 322Q521 386 500 421Z')

    def even_head(self, chars, left, right, top=510, arc=None):
        # A round pen on a tilted ellipse. In 4 both contours were scaled
        # copies, which pinched one diagonal and fattened the other. Offset
        # along the unit normal instead. Align the four extrema to the cell.
        tilt = .21
        gain = sqrt(1-tilt**2)
        x, y = (right+left)/2, (top-10)/2
        a, b = (right-left-self.v)/2, (top+10-self.v)/2
        def outline(side, start=0, end=2*pi):
            steps = ceil(abs(end-start)/(pi/4))
            step = (end-start)/steps
            offset = side*self.v/2
            handles = 4/3*tan(step/4)
            knots = []
            for i in range(steps+1):
                u = start+i*step
                dx, dy = -a*sin(u), b*(gain*cos(u)-tilt*sin(u))
                speed = hypot(dx,dy)
                px = x+a*cos(u)+offset*dy/speed
                py = y+b*(gain*sin(u)+tilt*cos(u))-offset*dx/speed
                # At a tight bend the outside handle travels farther.
                k = handles*(1+offset*a*b*gain/speed**3)
                knots.append((px,py,k*dx,k*dy))
            path = f'{knots[0][0]} {knots[0][1]}'
            for (p,q,r,s),(i,j,k,l) in zip(knots,knots[1:]):
                path += f'C{p+r} {q+s} {i-k} {j-l} {i} {j}'
            return path
        if chars=='e':
            # Close the two contours along the bar. A separate bar left
            # a hairline across the joint on a standard-resolution screen.
            end = 2*pi-.94
            self.ink(chars, 'M'+outline(1,-.23,end)+'L'+outline(-1,end,pi-.10)+'Z')
            self.ink(chars, 'M'+outline(-1,-.05,pi-.31)+'Z', True)
        elif arc:
            self.ink(chars, 'M'+outline(1,*arc)+'L'+outline(-1,*reversed(arc))+'Z')
        else:
            for side in (1,-1):self.ink(chars, 'M'+outline(side)+'Z', side<0)

    def even_heads(self):
        self.even_head('o',54,546)
        self.even_head('bp',72,546)
        self.even_head('dqg',54,528)
        self.even_head('a',55,518,310)
        self.ink('a','M88 448Q184 510 307 510Q518 510 518 328V0H468V328Q468 460 307 460Q197 460 114 405Z')
        self.even_head('c',54,546,arc=(.51,2*pi-.94))
        self.even_head('e',54,546)

    def lower(self, cut):
        if self.even:self.even_heads()
        elif cut=='StemHeads':self.heads()
        else:self.upright()
        self.serpentine('s',500)
        self.stems_and_tails()

    def upright(self):
        w,h = self.v,self.h
        self.loop('o',53,-10,547,510)
        self.open_round('c',500)
        # A two-storey a, flat on the right and tucked into the bowl.
        self.ink('a', f'M96 454 Q196 510 319 510 Q518 510 518 331 V0 H{534-w} L{518-w} 60 '
                 f'Q365 -10 227 -10 Q54 -10 54 139 Q54 311 334 311 H{518-w} V329 '
                 f'Q{518-w} {510-h} 306 {510-h} Q209 {510-h} {92+h*.45} {454-h}Z')
        self.ink('a', f'M{518-w} {311-h} H336 Q{54+w} {311-h} {54+w} 143 '
                 f'Q{54+w} {h-10} 239 {h-10} Q334 {h-10} {518-w} {64+h*.84}Z', True)
        self.ink('e', f'M{53+w} {278-h*.55} Q{68+w} {h-10} 325 {h-10} Q425 {h-10} {503-h*.32} {35+h} '
                 f'L514 39 Q438 -10 315 -10 Q53 -10 53 245 C53 408 148 510 303 510 '
                 f'Q542 510 542 259 V{278-h*.55}Z')
        self.ink('e', f'M{54+w} {277+h*.38} H{542-w} Q{535-w} {510-h} 300 {510-h} '
                 f'Q{80+w} {510-h} {54+w} {277+h*.38}Z', True)
        self.loop('bp',72,-10,548,510,k=.62)
        self.loop('dqg',52,-10,528,510,k=.62)

    def stems_and_tails(self):
        w,h = self.v,self.h
        # The stems of b/d and p/q overshoot the join, not the baseline.
        self.stem('b',72,0,740); self.stem('p',72,-211,500)
        self.stem('d',528-w,0,740); self.stem('q',528-w,-211,500)
        self.ink('g',f'M528 500 V22 Q528 -220 276 -220 Q164 -220 79 -180 L{73+h*.4} {-181+h} '
                 f'Q179 {-220+h} 267 {-220+h} Q{528-w} {-220+h} {528-w} 8 V500Z')
        self.stem('h',74,0,740); self.stem('n',74,0,500)
        self.ink('nh',f'M{72+w} 323 Q{97+w} {510-h} 321 {510-h} Q{528-w} {510-h} {528-w} 317 '
                 f'V0 H528 V334 Q528 510 352 510 Q190 510 99 351Z')
        self.ink('u',f'M72 500 V166 Q72 -10 248 -10 Q410 -10 501 149 L{528-w} 177 '
                 f'Q{503-w} {h-10} 279 {h-10} Q{72+w} {h-10} {72+w} 183 V500Z')
        self.stem('u',526-w,0,500)
        m=103 if self.bold else min(w,68)
        self.stem('m',33,0,500,m)
        for a in (33,300-m/2):
            b=a+(267-m/2)
            self.ink('m',f'M{a+m-2} 340 Q{a+m+6} {510-h} {a+154} {510-h} Q{b} {510-h} {b} 339 '
                     f'V0 H{b+m} V357 Q{b+m} 510 {a+178} 510 Q{a+77} 510 {a+18} 399Z')
        self.stem('r',123,0,500)
        self.ink('r',f'M{122+w} 257 Q{158+w} {510-h} 410 {510-h} Q463 {510-h} 514 {485-h} '
                 f'L540 487 Q482 510 424 510 Q203 510 136 321Z')
        self.bar('r',70,375,0)
        # A flag trailing off the upper curve of f. The crossbar finishes early.
        self.ink('f',f'M{297-w/2} 0 V541 Q{297-w/2} 750 438 750 Q505 750 552 727 L{556-h*.36} {728-h} '
                 f'Q480 {750-h} 442 {750-h} Q{297+w/2} {750-h} {297+w/2} 550 V0Z')
        self.bar('f',87,497,500-h)
        self.ink('t',f'M{267-w/2} 625 L{267+w/2} 662 V169 Q{267+w/2} {h-10} 413 {h-10} '
                 f'Q462 {h-10} 511 {h+15} L535 20 Q482 -10 402 -10 Q{267-w/2} -10 {267-w/2} 164Z')
        self.bar('t',68,500,500-h)
        self.note('ij',315,674)
        for c,x,top in [('i',315,500),('j',315,500),('l',273,740)]:
            self.poly(c,111,top-h-14,111,top, x+w/2,top, x+w/2,top-h, 169,top-h)
        self.stem('i',315-w/2,0,500);self.bar('i',123,510,0)
        self.ink('j',f'M{315-w/2} 500 V-30 Q{315-w/2} {-220+h} 145 {-220+h} '
                 f'L58 {-220+h+6} V-212 L151 -220 Q{315+w/2} -220 {315+w/2} -24 V500Z')
        self.ink('l',f'M{273-w/2} 740 V166 Q{273-w/2} -10 394 -10 Q466 -10 519 17 L503 {h+13} '
                 f'Q451 {h-10} 408 {h-10} Q{273+w/2} {h-10} {273+w/2} 177 V740Z')
        self.stem('k',76,0,740)
        self.poly('k',76,154, 478 if self.even else 451-w*.3,500, 554,500, 76,145-w*1.12)
        self.poly('k',236,246, 236+w*.8,294, 564,0, 562-w*1.28,0)
        foot=w*.52
        self.poly('vy',28,500, 28+w*1.11,500, 300,w*1.26, 572-w*1.11,500, 572,500, 300+foot,0, 300-foot,0)
        self.ink('y',f'M{300-foot} 0 Q205 {-220+h} 105 {-220+h} H61 V-220 H108 Q252 -220 {300+foot} 0Z')
        self.angles('wxz',500)

    def angles(self, chars, top):
        w,h=self.v,self.h
        wide,cross,zed=chars
        m=w if self.even else 101 if self.bold else 65
        self.poly(wide,12,top, 12+m,top, 165,top*.2, 300-m*.52,top*.79, 300+m*.52,top*.79,
                  435,top*.2, 588-m,top, 588,top, 435+m*.62,0,435-m*.62,0,300,top*.55,165+m*.62,0,165-m*.62,0)
        self.poly(cross,38,top, 40+w*1.18,top, 568,0, 566-w*1.18,0)
        self.poly(cross,562,top,560-w*1.18,top,32,0,34+w*1.18,0)
        left,right=(58+w*1.4,526-w*1.4) if self.even else (154+w*.5,430-w*.44)
        self.poly(zed,72,top,526,top,526,top-h,left,h,539,h,539,0,58,0,58,h,right,top-h,72,top-h)

    def upper(self):
        w,h=self.v,self.h
        foot=18+w*1.06
        apex=700-w*1.37
        join=foot+(300-foot)*197/apex
        counter=foot+(300-foot)*(197+h)/apex
        self.poly('A',18,0,253,700,347,700,582,0,600-foot,0,600-join,197,join,197,foot,0)
        self.ink('A',f'M{counter} {197+h} H{600-counter} L300 {apex}Z',True)
        self.stem('BDEFHPR',71)
        for chars,base,top,x in [('B',0,383,548),('B',383-h,700,520),('PR',270,700,550)]:
            cy=(base+top)/2
            self.ink(chars,f'M{71+w} {base} H297 Q{x} {base} {x} {cy} Q{x} {top} 297 {top} H{71+w} '
                     f'V{top-h} H295 Q{x-w} {top-h} {x-w} {cy} Q{x-w} {base+h} 295 {base+h} H{71+w}Z')
        self.poly('R',249,301,255+w,323,571,0,565-w*1.14,0)
        self.ink('D',f'M{71+w} 0 H240 C453 0 550 108 550 350 C550 589 459 700 240 700 H{71+w} '
                 f'V{700-h} H238 Q{550-w} {700-h} {550-w} 350 Q{550-w} {h} 238 {h} H{71+w}Z')
        self.open_round('CG',700)
        self.bar('G',304,539,330-h);self.stem('G',539-w,58,330)
        self.bar('EF',71,535,700-h);self.bar('E',71,544,0);self.bar('EF',71,473,365-h/2)
        self.stem('H',529-w);self.bar('H',71,529,350-h/2)
        self.stem('IT',300-w/2);self.bar('I',96,504,700-h);self.bar('I',96,504,0)
        self.bar('T',33,567,700-h)
        self.bar('J',145,488,700-h)
        self.ink('J',f'M488 700 V221 Q488 -10 256 -10 Q119 -10 44 85 L{44+w*.7} {90+h*.67} '
                 f'Q160 {h-10} 249 {h-10} Q{488-w} {h-10} {488-w} 224 V700Z')
        self.stem('KL',81);self.bar('L',81,548,0)
        self.poly('K',101,241,545-w*1.24,700,551,700,101,241-w*1.65)
        self.poly('K',217,350,217+w*.84,415,568,0,564-w*1.22,0)
        m=w if self.even else 109 if self.bold else 70
        low=298 if self.even else 245
        self.poly('M',40,0,40,700,40+m*1.18,700,300,700-m*.67-277,560-m*1.18,700,560,700,560,0,
                  560-m,0,560-m,700-m*1.65,300+m*.36,low,300-m*.36,low,40+m,700-m*1.65,40+m,0)
        self.stem('N',62);self.stem('N',538-w)
        self.poly('N',62,700,62+w*1.15,700,538,0,538-w*1.15,0)
        self.loop('OQ',47,-10,553,710,k=.63);self.slash('Q',316,173,541,-89)
        self.serpentine('S',700)
        self.ink('U',f'M65 700 V214 Q65 -10 300 -10 Q535 -10 535 214 V700 H{535-w} V221 '
                 f'Q{535-w} {h-10} 300 {h-10} Q{65+w} {h-10} {65+w} 221 V700Z')
        self.poly('V',19,700,19+w*1.1,700,300,w*1.46,581-w*1.1,700,581,700,347,0,253,0)
        self.poly('Y',16,700,16+w*1.16,700,300,350+w*.6,584-w*1.16,700,584,700,300,306-w*.72)
        self.stem('Y',300-w/2,0,316)
        self.angles('WXZ',700)

    def figures(self):
        w,h=self.v,self.h
        self.loop('0',54,-10,546,710,k=.68);self.note('0',300,350,66)
        self.stem('1',330-w/2);self.bar('1',92,532,0)
        self.poly('1',330-w/2,700,360,700,360,700-h,116,498,72,503+h)
        self.ink('2',f'M64 595 Q156 710 314 710 Q522 710 522 519 Q522 382 360 236 L{100+w} {h} H545 V0 H62 V{h} '
                 f'L{322-w*.48} {245+h*.54} Q{522-w} 416 {522-w} 507 Q{522-w} {710-h} 305 {710-h} '
                 f'Q192 {710-h} {66+w*.77} {593-h*.76}Z')
        self.ink('3',f'M72 646 Q171 710 296 710 Q514 710 514 526 Q514 422 402 365 Q540 328 540 192 '
                 f'Q540 -10 288 -10 Q136 -10 51 58 L{46+w*.57} {57+h*.9} Q187 {h-10} 287 {h-10} '
                 f'Q{540-w} {h-10} {540-w} 198 Q{540-w} {363-h/2} 278 {363-h/2} H181 V{363+h/2} '
                 f'H267 Q{514-w} {363+h/2} {514-w} 520 Q{514-w} {710-h} 291 {710-h} Q191 {710-h} {70+w*.46} {642-h}Z')
        self.stem('4',423-w/2,0,493)
        self.poly('4',314,700,314+w*1.19,700,37+w*1.2,175+h,572,175+h,572,175,35,175,35,175+h)
        self.ink('5',f'M503 700 H107 L82 338 L{75+w*.49} {319-h*.44} Q201 {366-h*.44} 288 {366-h*.44} '
                 f'Q{539-w} {366-h*.44} {539-w} 210 Q{539-w} {h-10} 284 {h-10} Q173 {h-10} {56+w*.56} {47+h*.9} '
                 f'L53 54 Q153 -10 284 -10 Q539 -10 539 211 Q539 {368+h*.56} 316 {368+h*.56} '
                 f'Q241 {368+h*.56} {82+w} 375 L{106+w} {700-h} H503Z')
        self.loop('6',57,-10,549,429);self.loop('9',51,271,543,710)
        self.ink('6',f'M57 200 Q57 679 471 719 L488 {714-h} Q{57+w} {680-h} {57+w} 200Z')
        self.ink('9',f'M543 500 Q543 21 129 -19 L112 {h-14} Q{543-w} {20+h} {543-w} 500Z')
        self.poly('7',62,700,537,700,537,700-h,162+w*1.12,0,156,0,525-w*1.16,700-h,62,700-h)
        self.loop('8',78,327,522,710,h=h*.91);self.loop('8',50,-10,550,389,h=h*.91)

    def signs(self):
        w,h=self.v,self.h
        m=w if self.even else 96 if self.bold else 62
        self.note('.:!',300,51);self.note(':;',300,413);self.note('·',300,290)
        self.note('?',279,51)
        self.ink('?',f'M87 610 Q162 710 309 710 Q519 710 519 527 Q519 435 415 360 '
                 f'Q{279+w/2} 305 {279+w/2} 245 V194 H{279-w/2} V249 Q{279-w/2} 346 343 416 '
                 f'Q{519-w} 473 {519-w} 521 Q{519-w} {710-h} 305 {710-h} Q207 {710-h} {83+w*.72} {598-h*.64}Z')
        self.poly('!',300-w*.68,700,300+w*.68,700,300+w*.42,200,300-w*.42,200)
        for chars,x,y in [(',;',300,0),('’',300,610),('”',181,610),('”',419,610)]:
            self.note(chars,x,y+51)
            self.poly(chars,x,y+55,x+w*.75,y+44,x+w*.55,y-26,x-58,y-154,x-108,y-138)
        for chars,x in [('‘',300),('“',181),('“',419)]:
            self.note(chars,x,536)
            self.poly(chars,x,532,x-w*.75,546,x-w*.55,616,x+58,746,x+108,730)
        for chars,x in [("'",300),('"',181),('"',419)]:
            self.poly(chars,x-w*.62,729,x+w*.62,729,x+w*.36,472,x-w*.36,472)
        self.slash('`',186,755,377,596,m)
        self.bar('-',129,471,290-h/2);self.bar('–',62,538,290-h/2);self.bar('—',0,600,290-h/2)
        self.bar('_',25,575,-172);self.bar('+',62,538,300-h/2);self.stem('+',300-h/2,62,538,h)
        for y in (182,376):self.bar('=',66,534,y)
        for y in (135,570):self.slash('×',121,y+30*(1 if y==135 else -1),479,705-y-30*(1 if y==135 else -1),h)
        self.slash('/',85,-120,515,762,m);self.slash('\\',85,762,515,-120,m)
        self.stem('|',300-m/2,-167,788,m)
        for c,x,side in [('<',87,1),('>',513,-1)]:
            b=x+side*415
            self.poly(c,x,300+m/2,b,539+m/2,b,539-m*.7,x+side*m*1.55,300,b,61+m*.7,b,61-m/2,x,300-m/2)
        self.poly('^',55,389,300,715,545,389,545-m*1.36,389,300,715-m*1.72,55+m*1.36,389)
        for c,x,s in [('(',437,-1),(')',163,1)]:
            self.ink(c,f'M{x} 800 Q{x+293*s} 574 {x+293*s} 300 Q{x+293*s} 26 {x} -200 L{x-45*s} {-204+m*.82} '
                     f'Q{x+(293-w)*s} 50 {x+(293-w)*s} 300 Q{x+(293-w)*s} 550 {x-45*s} {804-m*.82}Z')
        for c,a in [('[',173),(']',427-m)]:
            self.stem(c,a,-163,762,m)
            for y in (-163,762-m):self.bar(c,173,427,y,m)
        for c,x,s in [('{',464,-1),('}',136,1)]:
            def p(n):return x+n*s
            self.ink(c,f'M{x} 763 Q{p(220)} 763 {p(220)} 600 V441 Q{p(220)} {300+m/2} {p(389)} {300+m/2} '
                     f'V{300-m/2} Q{p(220)} {300-m/2} {p(220)} 159 V0 Q{p(220)} -163 {x} -163 V{-163+m} '
                     f'Q{p(220-m)} {-163+m} {p(220-m)} 0 V165 Q{p(220-m)} 273 {p(230)} 300 '
                     f'Q{p(220-m)} 327 {p(220-m)} 435 V600 Q{p(220-m)} {763-m} {x} {763-m}Z')
        # A sharp: two upright stems and two canted beams.
        for x,y in [(195,-51),(405,0)]:self.stem('#',x-m/2,y,701+y,m*.85)
        for y in (88,370):self.poly('#',48,y,552,y+133,552,y+133+w,48,y+w)
        self.serpentine('$',700);self.stem('$',300-m*.38,-108,803,m*.76)
        self.loop('%',20,398,293,710,m,m);self.loop('%',307,-10,580,302,m,m);self.slash('%',78,12,522,688,m*.86)
        self.stem('*',300-m/2,286,758,m)
        for y in (405,639):self.slash('*',90,y,510,1044-y,m)
        self.ink('~',f'M40 230 Q80 401 196 401 C290 401 360 {230+m} 408 {230+m} Q468 {230+m} 503 401 L570 379 '
                 f'Q532 230 408 230 C310 230 255 {401-m} 186 {401-m} Q126 {401-m} 100 211Z')
        self.ink('&',f'M576 0 H{559-w} L176 417 Q92 511 92 574 Q92 710 268 710 Q444 710 444 571 '
                 f'Q444 469 290 375 Q{39+w} 256 {39+w} 177 Q{39+w} {h-10} 254 {h-10} Q412 {h-10} {494-w*.12} 344 '
                 f'H{558+w*.05} Q481 -10 236 -10 Q39 -10 39 174 Q39 303 220 412 Q{444-w} 506 {444-w} 566 '
                 f'Q{444-w} {710-h} 268 {710-h} Q{92+w} {710-h} {92+w} 567 Q{92+w} 528 241 457Z')
        self.loop('@',169,135,411,473,m*.86,m*.9);self.stem('@',411-m*.86,242,473,m*.86)
        self.ink('@',f'M411 240 Q411 183 457 183 Q{590-m} 183 {590-m} 357 Q{590-m} {710-m} 313 {710-m} '
                 f'Q{10+m} {710-m} {10+m} 303 Q{10+m} {-99+m} 338 {-99+m} Q421 {-99+m} 480 {-72+m} '
                 f'L503 -78 Q422 -99 339 -99 Q10 -99 10 303 Q10 710 313 710 Q590 710 590 357 '
                 f'Q590 125 447 125 Q{411-m*.86} 125 {411-m*.86} 240Z')
        self.loop('©',13,57,587,643,43,43)
        self.ink('©','M406 462 Q363 500 305 500 Q163 500 163 350 Q163 200 305 200 Q372 200 409 242 L380 279 Q342 249 309 249 Q221 249 221 350 Q221 451 309 451 Q349 451 378 426Z')
        self.slash('↗',78,80,500,502,h)
        self.poly('↗',184,550,542,550,542,192,542-h,192,542-h,550-h,184,550-h)
        for x in (103,300,497):self.note('…',x,51)
        self.bar('\0',70,530,0);self.bar('\0',70,530,700-h);self.stem('\0',70);self.stem('\0',530-w)


def build(style):
    bold, italic = style=='Bold', style=='Italic'
    study=style.startswith('Stem')
    advance=508 if style=='StemNarrow' else 600
    scale=advance/600
    face=Punches(bold,study,scale,style)
    family='BloodScore Mono'
    ps='BloodScoreMono-'+style
    chars=ascii_letters+digits+punctuation+' –—‘’“”×·©↗…'
    assert set(face.glyphs)==set(chars+'\0')
    cmap={ord(c):UV2AGL.get(ord(c),f'uni{ord(c):04X}') for c in chars}
    order={'.notdef':'\0', **{name:chr(n) for n,name in cmap.items()}}
    cmap[160]='space'
    fb=FontBuilder(1000,isTTF=False)
    fb.setupGlyphOrder(list(order));fb.setupCharacterMap(cmap)
    charstrings,metrics={},{}
    for name,c in order.items():
        pen=T2CharStringPen(advance,None)
        bounds=BoundsPen(None)
        # Italic swings round the middle of the x-height, not the left sidebearing.
        for contour in face.glyphs[c]:
            for dest in (pen,bounds):
                if scale!=1:dest=TransformPen(dest,(scale,0,0,1,0,0))
                contour.replay(TransformPen(dest,(1,0,.16,1,-40,0)) if italic else dest)
        metrics[name]=(advance,round(bounds.bounds[0]) if bounds.bounds else 0)
        cs=pen.getCharString()
        # Type 2 stem pairs are delta-coded from the preceding outer edge.
        # Explicitly align long uprights; blue zones align the unhinted curves.
        hints=[]
        if not italic and c in face.stems:
            end=0
            for x,w in sorted(face.stems[c]):
                hints.extend([round(x*scale)-end,round(w*scale)])
                end=round(x*scale)+round(w*scale)
            hints.append('vstem')
        cs.program[1:1]=hints
        charstrings[name]=cs
    copyright='Copyright 2026 The BloodScore Project Authors'
    full=family+' '+style
    fb.setupCFF(ps,dict(FullName=full,FamilyName=family,Weight='Bold' if bold else 'Regular',
                isFixedPitch=True,ItalicAngle=-9 if italic else 0,Notice=copyright+'. SIL Open Font License 1.1.'),
                charstrings,dict(BlueValues=[-10,0,500,510,700,710,740,750],OtherBlues=[-220,-211],
                StdHW=face.h,StdVW=round(face.v*scale)))
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=810,descent=-220,lineGap=0,caretSlopeRise=1000,caretSlopeRun=160 if italic else 0)
    fb.setupNameTable(dict(familyName=family,styleName=style,uniqueFontIdentifier=ps+':1.000',fullName=full,
                psName=ps,version='Version 1.000',copyright=copyright,licenseDescription='SIL Open Font License, Version 1.1.',
                licenseInfoURL='https://openfontlicense.org'))
    fb.setupOS2(sTypoAscender=810,sTypoDescender=-220,usWinAscent=810,usWinDescent=220,sCapHeight=700,sxHeight=500,
                usWeightClass=300 if study else 700 if bold else 400,fsSelection=32 if bold else 1 if italic else 64,fsType=0)
    fb.font['head'].macStyle=1 if bold else 2 if italic else 0
    fb.setupPost(isFixedPitch=1,italicAngle=-9 if italic else 0,underlinePosition=-105,underlineThickness=face.h)
    fb.font.recalcTimestamp=False
    if study:ps='../review/'+ps
    else:fb.save(ps+'.otf')
    fb.font.flavor='woff2';fb.save(ps+'.woff2')
    for ext in (['.woff2'] if study else ['.otf','.woff2']):
        font=TTFont(ps+ext)
        assert font.getBestCmap()==cmap and len(order)==len(chars)+1
        assert {m[0] for m in font['hmtx'].metrics.values()}=={advance}
        assert font['post'].isFixedPitch and font['CFF '].cff.topDictIndex[0].isFixedPitch
        for name in order:
            if name=='space':continue
            p=BoundsPen(None);font.getGlyphSet()[name].draw(p)
            x,y,r,t=p.bounds
            assert -65<=x<r<=665 and -220<=y<t<=810,(name,p.bounds)
    size=Path(ps+'.woff2').stat().st_size
    assert size<40000
    print(f'{full}: {len(order)} glyphs, advance {advance}, {size} bytes WOFF2')


for style in (('Stem','StemNarrow','StemHeads','StemEven') if '--study' in argv else ('Regular','Bold','Italic')):
    build(style)
