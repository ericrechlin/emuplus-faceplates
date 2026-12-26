#!/usr/bin/env python3
"""Generate the HP 38G artwork. See real38g-xxxl/README.md for source pins."""
import argparse
from contextlib import contextmanager
from ctypes import byref
from functools import cache

import freetype
from pathlib import Path

import layout
import shutil
import sys

from fontTools.misc.transform import Identity, Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from xml.etree import ElementTree
import numpy as np
from PIL import Image, ImageFilter

parser = argparse.ArgumentParser(description=__doc__)
for arg in ('source', 'pioneer', 'support'):
    parser.add_argument(arg, type=Path)
parser.add_argument('ascender', type=Path, nargs='?',
                    help='external Ascender Uni W01 Regular, for the lettering; without it every '
                         'print that uses it is kept as it is in the face already')
args = parser.parse_args()
sys.path.insert(0, str(args.pioneer.resolve()))
from make_face import coords, read_blocks, svg_paths
from make_pioneer_dual_shift import draw_path
from realcalcs import KeyboardFace, trace, write_scripts

photo = 'real38g-xxxl'
prefix = 'real38g-adaptive'
skin = layout.stage() / photo
skin.mkdir(exist_ok=True)
src = (args.source / f'{photo}.kml').read_text(encoding='cp1252')
image = np.asarray(Image.open(args.source / f'{photo}.png').convert('RGB'), dtype=int)
ascender = freetype.Face(str(args.ascender)) if args.ascender else None
# The 50g subset carries the static Jost 650 digits.
jost = freetype.Face(str(skin.parent / 'real50g-xxxl' / 'BezelSans-Bold.ttf'))
# At the common 38 px cap height, ENTER spans 153 px in the reference
# and 139 px in the previous, .94-width rendering.
width_correction = 153 / 139

# Sample only interior pixels of the photographic materials and ink.
def separation(rgb, tone):
    r, g, b = rgb.transpose(2, 0, 1)
    if tone == 'aqua':
        return (g > 155) & (g-r > 14)
    if tone == 'alpha':
        return (r > 145) & (r-b > 13)
    if tone == 'orange':
        return (r > 185) & (r-g > 34)
    return (r > 188) & (g > 168)


def patch(x, y, w, h, tone=None):
    rgb = image[y:y+h, x:x+w]
    if tone:
        rgb = rgb[separation(rgb, tone)]
    return '#' + bytes(np.median(rgb.reshape(-1, 3), axis=0).astype('uint8')).hex()


f = KeyboardFace()

needs_ascender = []     # prints laid out since the last artwork block began
if not ascender:
    # Each print is an "# artwork" block of the face. Without the font, a block that needs
    # it is taken whole from the face that is there; all others are generated.
    committed, block = {}, None
    for line in (skin / (prefix + '.face')).read_text(encoding='utf-8').splitlines():
        if line.startswith('# artwork '):
            block = [line]
        elif block is not None:
            block.append(line)
            if line == 'stretch-anchor none':
                committed.setdefault(tuple(block[:2]), []).append(block)
                block = None
    generated_artwork = f.artwork
    seen = {}

    @contextmanager
    def kept_artwork(*args, **kwargs):
        outermost = f.anchor is None
        start = len(f.lines)
        if outermost:
            needs_ascender.clear()
        with generated_artwork(*args, **kwargs):
            yield
        if outermost:
            key = tuple(f.lines[start:start+2])
            nth = seen[key] = seen.get(key, -1) + 1
            if needs_ascender:
                f.lines[start:] = committed[key][nth]
                needs_ascender.clear()

    f.artwork = kept_artwork
rect, add = f.rect, f.add
add('face 1\nsize 1045 2326\naspect free\nbackground #7f7f7f')
paints = {
    'shell': (430,60,160,95), 'slate': (540,1014,120,42), 'teal': (222,1750,34,38),
    'caplight': (301,922,22,9), 'capdark': (301,972,22,8),
    'primary': (98,1380,85,46,'primary'), 'nameink': (52,64,290,65,'primary'),
    'aqua': (80,1315,125,40,'aqua'),
    'orange': (98,1675,85,48,'orange'), 'cream': (731,1073,15,40,'primary'),
    'shiftcap': (110,1840,62,37), 'lcd': (500,500,40,40),
}
for name, box in paints.items():
    add(f'color {name} {patch(*box)}')
# The shared distributable Heros file supplies only the GX annunciators here.
gx = skin.parent / 'real48gx-xxxl'
regular = 'real48gx-adaptive-heros-regular.ttf'
shutil.copyfile(gx / regular, skin / regular)
add(f'font regular "{regular}"')
grain = ' texture grain 10 4 5917 adaptive'

# Single moulding with low corner radii, a deep glass recess, and one ledge.
rect(0,0,1045,2326,'gradient #181e20 #72787f horizontal'+grain,24)
rect(11,5,1026,2311,'fill shell'+grain,18)
rect(16,12,1016,2290,'gradient #414850 #51585f horizontal'+grain,13)
rect(22,17,1003,763,'fill shell'+grain,12)
# Outer and inner lip are continuous across the corner transitions.
for i in range(16):
    t = i/15
    def mix(a,b):
        return '#' + bytes(round(v+(w-v)*t) for v,w in zip(bytes.fromhex(a),bytes.fromhex(b))).hex()
    rect(54+44*t,169+65*t,941-99*t,581-111*t,
         f'gradient {mix("4e5459","6c747a")} {mix("4e5459","121d1b")} horizontal'+grain,19-12*t)

# Nested trapezoids follow the changing illumination down the two bevels.
for outer, inner, start, end in [
    ((54,169,995),(98,234,940),'4e5459','07150f'),
    ((54,750,995),(98,704,940),'4e5459','5b636b'),
]:
    for step in range(24):
        t = step / 24
        u = (step + 1) / 24
        def edge(frac):
            return tuple(a+(b-a)*frac for a,b in zip(outer,inner))
        x,y,r = edge(t)
        xx,yy,rr = edge(u)
        tone = bytes(round(a+(b-a)*t) for a,b in zip(bytes.fromhex(start),bytes.fromhex(end)))
        f.polygon('#'+tone.hex()+grain,(x,y),(r,y),(rr,yy),(xx,yy))
rect(98,234,842,470,'fill lcd',7)
add('compact-group ridge')
rect(13,769,1021,36,'gradient #495159 #101c1b'+grain,6)
rect(13,802,1021,33,'gradient #101c1b #474f57'+grain,6)
add('compact-group none')
rect(44,841,964,1426,'gradient #171e20 #263438',8)
rect(49,847,953,1415,'fill teal',5)
rect(49,847,953,464,'fill slate',4)
rect(49,1302,953,9,'fill slate')
rect(82,937,886,13,'fill #4d696e')

def inkbox(box, tone):
    x,y,w,h = box
    mask = separation(image[y:y+h,x:x+w],tone)
    ys,xs = np.nonzero(mask)
    return (x+xs.min(), y+ys.min(), np.ptp(xs)+1, np.ptp(ys)+1)


def printed_outline(slot, spread_x, spread_y):
    drawing = RecordingPen()
    error = freetype.FT_Outline_EmboldenXY(byref(slot.outline._FT_Outline), spread_x, spread_y)
    if error:
        raise freetype.FT_Exception(error)
    def record(method):
        def callback(*args):
            method(*[(pt.x,pt.y) for pt in args[:-1]])
            return 0
        return callback
    slot.outline.decompose(None,record(drawing.moveTo),record(drawing.lineTo),
                           record(drawing.qCurveTo),record(drawing.curveTo))
    return drawing


@cache
def printed_glyph(ch):
    # Match the weight of the printed legends using the Emu42 Eurostile method.
    ascender.load_char(ch, freetype.FT_LOAD_NO_SCALE)
    return printed_outline(ascender.glyph, 94, 74), ascender.glyph.advance.x+50


def bounds(drawing):
    pen = BoundsPen(None)
    drawing.replay(pen)
    return pen.bounds


def lettering_path(label, box, cap_height=None, width_scale=width_correction):
    """Lay out one run of printed Ascender in face coordinates."""
    x,y,w,h = box
    if not ascender:
        needs_ascender.append(label)        # the whole print is replaced, see kept_artwork
        return contour('M 0 0 H 1 V 1 Z')
    pen = RecordingPen()
    advance = 0
    for ch in label:
        glyph,width = printed_glyph(ch)
        glyph.replay(TransformPen(pen,Identity.translate(advance,0)))
        advance += width
    l,b,r,t = bounds(pen)
    sx,sy = w/(r-l),h/(t-b)
    if cap_height is not None:
        sy = cap_height / 1485  # expanded Ascender H in font units
        sx = sy * .94
    fit = Identity.translate(x+w/2,y+h/2).scale(sx*width_scale,-sy)
    drawing = RecordingPen()
    pen.replay(TransformPen(drawing,fit.translate(-(l+r)/2,-(t+b)/2)))
    return drawing


def lettering(label, box, color, when='', cap_height=None):
    x,y,w,h = box
    draw_path(f,lettering_path(label,box,cap_height),Identity,color,(x+w/2,y+h/2),when)


def contour(commands):
    pen = RecordingPen()
    parse_path(commands,pen)
    return pen


# Draw the lowercase Greek as printed shapes. Theta's curved bowls and
# flattened sides follow the expanded 0. Each counter meets the crossbar.
theta = contour('M 9 0 C 15 0 18 5 18 13 C 18 21 15 26 9 26 '
                'C 3 26 0 21 0 13 C 0 5 3 0 9 0 Z '
                'M 4.5 11 H 13.5 C 13.2 6 12 3.4 9 3.4 C 6 3.4 4.8 6 4.5 11 Z '
                'M 13.5 14.5 H 4.5 C 4.8 20 6.2 22.6 9 22.6 C 12 22.6 13.3 20 13.5 14.5 Z')
pi_mark = contour('M 0 5 C 2 1.8 5 0 8.5 0 C 12.5 0 16 2 20 2 '
                  'Q 24 2 27 .6 Q 26 4.7 22 5.4 L 21.5 19.2 Q 21.5 21.5 23 23 '
                  'H 18.5 Q 17 21.6 17.3 18.7 L 18 5.5 L 11 4.2 L 10.3 23 H 6 '
                  'L 7 3.9 Q 3.7 3.6 0 6 Z')
root_sign = contour('M 0 16 L 6 13 L 10 22 L 16 0 H 41 V 3 H 19 L 12 28 H 9 L 5 17 L 1 19 Z')


def place(drawing, transform):
    positioned = RecordingPen()
    drawing.replay(TransformPen(positioned,transform))
    return positioned


def draw_centered(parts, cx, cy, color, when):
    whole = RecordingPen()
    for part in parts:
        part.replay(whole)
    l,t,r,b = bounds(whole)
    fit = Identity.translate(cx-(l+r)/2,cy-(t+b)/2)
    draw_path(f,whole,fit,color,(cx,cy),when)


def multiplication(w,h):
    # Six constant-width arms in one silhouette, with one horizontal bar.
    points = []
    for angle in np.arange(6)*np.pi/3:
        for radial,side in ((16,-2.4),(16,2.4),(2.4/np.tan(np.pi/6),2.4)):
            points.append((radial*np.cos(angle)-side*np.sin(angle),
                           radial*np.sin(angle)+side*np.cos(angle)))
    star = RecordingPen()
    star.moveTo(points[0])
    for pt in points[1:]:
        star.lineTo(pt)
    star.closePath()
    l,t,r,b = bounds(star)
    return place(star,Identity.scale(w/(r-l),h/(b-t)))


add('compact-group nameplate')
with f.artwork(53,97,'badge'):
    svg = ElementTree.parse(args.pioneer / 'hp-logo-1979-wordmark.svg').getroot()
    for commands in svg_paths(svg,Identity.translate(53,69).scale(.395)):
        logo = RecordingPen()
        logo.value = commands
        draw_path(f,logo,Identity,'nameink',(196,97))
    # The mould mark sits in the same material as the grained shell.
    f.polygon('#14191c',(367,58),(386,28),(403,58))
    f.polygon('#3b4348',(373,56),(387,30),(401,56))
with f.artwork(952,97,'model'):
    # Two pieces of square print leave the smooth sine wave in shell colour.
    graph = ('M 0 0 H 60 V 20 C 52 39 47 47 40 47 '
             'C 26 47 29 7 14 7 Q 7 7 0 17 Z '
             'M 0 26 Q 8 12 14 12 C 24 12 23 52 40 52 '
             'Q 50 52 60 30 V 60 H 0 Z')
    draw_path(f,graph,Identity.translate(820,64),'nameink',(850,94))
    # Smooth the photographed ink before fitting Beziers at quarter-pixel
    # resolution. This keeps the diagonal of the 3 and the open G terminal.
    crop = Image.fromarray(image[68:122,899:1005].astype('uint8')).convert('L')
    smooth = crop.resize((crop.width*4,crop.height*4),Image.Resampling.BICUBIC)
    mask = np.asarray(smooth.filter(ImageFilter.GaussianBlur(4))) > 161
    draw_path(f,trace(mask,corner=.78,tolerance=1.3),Identity.translate(899,68).scale(.25),
              'nameink',(952,97))
add('compact-group none')
add('display 125 301 786 384 lcd #141410\nmatrix 131 64')
for code,block in read_blocks(src,'Annunciator'):
    x,y = coords(block,'Offset')
    w,h = coords(block,'Size')
    add(f'annunciator {code} {x} {y} {w} {h} 25 "{chr(0xe120+code)}"')

primary = {21:'PLOT',22:'SYMB',23:'NUM',25:'▲',31:'LIB',32:'VAR',33:'MATH',
           34:'◀',35:'▼',36:'▶',41:'HOME',42:'SIN',43:'COS',44:'TAN',45:'X,T,θ',
           46:'√X',51:'ENTER',52:'(',53:')',54:'-X',55:'Xʸ',61:'A...Z',62:'7',
           63:'8',64:'9',65:'/',72:'4',73:'5',74:'6',75:'*',81:'DEL',82:'1',
           83:'2',84:'3',85:'–',91:'ON',92:'0',93:'•',94:',',95:'+'}
shifted = {31:'VIEWS',32:'NOTE',33:'SKETCH',41:'MODES',42:'ASIN',43:'ACOS',44:'ATAN',
           45:'x⁻¹',46:'ⁿ√x',51:'ANSWER',52:'CHARS',53:'EEX',54:'ABS',55:'x²',
           61:'a...z',62:'LIST',63:'{',64:'}',65:'LOG',72:'MATRIX',73:'[',74:']',
           75:'10ˣ',81:'CLEAR',82:'NOTEPAD',83:'SPACE',84:'π',85:'LN',91:'OFF',
           92:'PROGRAM',93:':',94:';',95:'eˣ'}
alphabet = dict(zip([*range(41,47),*range(52,56),*range(62,66),*range(72,76),
                     *range(82,86),*range(92,96)],'ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
# Three vertices bound the dark ink inside each cream cursor panel.
directions = {25:'M 15 0 L 30 31 L 0 31 Z', 34:'M 0 15.5 L 30 0 L 30 31 Z',
              35:'M 0 0 L 30 0 L 15 31 Z', 36:'M 0 0 L 32 15.5 L 0 31 Z'}
setup = (248,1016,95,39)
with f.artwork(294,1037):
    lettering('SETUP',inkbox(setup,'aqua'),'aqua',cap_height=19)
    for x,w in ((138,100),(350,101)):
        rect(x,1035,w,2,'fill aqua')
    for x in (138,449):
        rect(x,1035,2,15,'fill aqua')

def digit_path(label, width):
    # Fitted to the photo in top-down design pixels. The open bowls end
    # with short, nearly vertical cuts instead of curling back inside.
    if label == '2':
        drawing = contour('M 0.5 3.6 C 3.3 1.0 6.1 0 10.2 0 '
                          'C 17.8 0 22.0 4.6 22.0 11.5 C 22.0 17.2 17.5 23.3 11.7 30.8 '
                          'L 24 30.8 L 24 38 L 0 38 L 0 36.0 L 9.8 22.6 '
                          'C 12.4 18.8 14.0 15.0 14.0 11.8 C 14.0 8.0 12.2 6.0 9.0 6.0 '
                          'C 5.9 6.0 3.0 7.2 0.5 9.5 Z')
        return place(drawing, Identity.scale(width/24, 1))
    if label == '3':
        drawing = contour('M 1.2 3.1 C 3.6 1.0 6.9 0 10.2 0 '
                          'C 17.6 0 21.2 4.5 21.2 10.0 C 21.2 13.6 19.4 16.3 16.9 18.1 '
                          'C 20.3 20.2 22 23.5 22 27.3 C 22 34.0 17.2 38 10.3 38 '
                          'C 6.4 38 2.7 37.1 0 35.3 L 0 30.0 '
                          'C 3.2 31.7 6.0 32.2 8.8 32.2 C 12.5 32.2 14.1 30.0 14.1 27.0 '
                          'C 14.1 23.8 11.7 21.6 7.8 20.6 L 7.8 16.3 '
                          'C 11.4 15.0 13.5 12.9 13.5 9.9 C 13.5 7.4 11.5 5.7 8.5 5.7 '
                          'C 5.8 5.7 3.6 6.2 1.2 7.6 Z')
        return place(drawing, Identity.scale(width/22, 1))
    jost.load_char(label, freetype.FT_LOAD_NO_SCALE)
    if label == '1':
        # Retain the two foot coordinates of Jost's stem and omit its flag.
        points = jost.glyph.outline.points
        bottom = min(y for x,y in points)
        top = max(y for x,y in points)
        left, right = sorted(x for x,y in points if y == bottom)
        drawing = contour(f'M {left} {bottom} H {right} V {top} H {left} Z')
    else:
        # Match the ink coverage on the photographed caps (700-unit cap height).
        drawing = printed_outline(jost.glyph, 30, 30)
    left, bottom, right, top = bounds(drawing)
    return place(drawing,Identity.scale(width/(right-left),-38/(top-bottom)))


def key_legend(code,label,box):
    if label.isdecimal():
        return [digit_path(label,box[2])]
    if label in ('MATH','HOME'):
        return [place(lettering_path(label,box,24),Identity.scale(.88,1))]
    if code == 45:
        return [lettering_path('X,T,',(0,2,43,27)),place(theta,Identity.translate(48,0))]
    if code == 46:
        return [root_sign,lettering_path('x',(19,7,17,21))]
    if code == 54:
        return [lettering_path('–',(0,9,13,4)),lettering_path('X',(21,0,18,23))]
    if code == 55:
        return [lettering_path('x',(0,7,19,23)),lettering_path('y',(22,0,14,19))]
    if code == 75:
        return [multiplication(box[2],box[3])]
    cap = None
    if label == 'ENTER':
        cap = 38
    elif label == 'DEL':
        cap = 28
    elif label.isalpha():
        cap = 24
    return [lettering_path(label,box,cap)]


for code,block in read_blocks(src,'Button'):
    x,y = coords(block,'Offset')
    w,h = coords(block,'Size')
    if 11 <= code <= 16:
        y, w, h = 908, 119, 92
    if code > 100:
        add(f'key {code} {x} {y} {w} {h}')
        continue
    add(f'key {code} {x} {y} {w} {h} cover {x-3} {y-10} {w+6} {h+24} travel -5')
    rect(x+1,y+2,w-2,h-1,'gradient #182022 #677477',17)
    rect(x+3,y+3,w-6,h-5,'fill #090f0e',16)
    for state in (0,1):
        when = f'when key {code} {state} '
        rect(x+9,y+9,w-18,h-17,'gradient #50595f #101a19',14,when)
        rect(x+12,y+13,w-24,h-26,'gradient caplight capdark',11,when)
        rect(x+13,y+13,w-26,8,'gradient #7b858b90 #7b858b00',4,when)
        rect(x+12,y+17,13,h-35,'gradient #02020270 #02020200 horizontal',6,when)
        rect(x+w-25,y+17,11,h-36,'gradient #99999900 #99999942 horizontal',5,when)
        if code < 20:
            continue
        if code == 71 or code in directions:
            field = inkbox((x+12,y+10,w-24,h-22),'aqua' if code==71 else 'primary')
            _,_,bw,bh = field
            center = (x+w/2,y+h/2)
            with f.artwork(*center,'primary'):
                rect(center[0]-bw/2,center[1]-bh/2,bw,bh,
                     'fill '+('shiftcap' if code==71 else 'cream'),8,when)
                if code in directions:
                    draw_centered([contour(directions[code])],*center,'#293137',when)
            continue
        label = primary[code]
        tone = 'orange' if code==61 else 'primary'
        search = (x+13,y+11,w-26,h-26)
        with f.artwork(x+w/2,y+h/2,'primary'):
            box = inkbox(search,tone)
            if label == 'ON':
                # Register ON directly to its ink box, including the half-pixel phase.
                draw_path(f,lettering_path(label,box,width_scale=1),Identity,tone,(x+w/2,y+h/2),when)
            else:
                draw_centered(key_legend(code,label,box),x+w/2,y+h/2,tone,when)
    if code in shifted:
        box = (x-10,y-50,w+20,46)
        label = shifted[code]
        with f.artwork(x+w/2,y-23):
            if code in (45,75,95):
                components = {45:[('x',(738,1330,17,18)),('–',(763,1329,12,4)),('1',(775,1319,10,20))],
                              75:[('10',(878,1775,34,25)),('x',(918,1772,13,15))],
                              95:[('e',(884,2081,19,20)),('x',(908,2077,13,15))]}
                for char,box_part in components[code]:
                    lettering(char,box_part,'aqua')
            elif code == 46:
                draw_path(f,root_sign,Identity.translate(896,1322).scale(40/41,27/28),'aqua',(916,1335))
                lettering('n',(889,1317,14,16),'aqua')
                lettering('x',(915,1329,17,19),'aqua')
            elif code == 84:
                bx,by,bw,bh = inkbox(box,'aqua')
                draw_centered([pi_mark],bx+bw/2,by+bh/2,'aqua','')
            elif code == 55:
                lettering('X',(901,1475,17,19),'aqua',cap_height=19)
                lettering('2',(922,1467,12,15),'aqua')
            else:
                lettering(label,inkbox(box,'aqua'),'aqua',cap_height=19 if label.isupper() else None)
    if code in alphabet:
        box = inkbox((x+w,y+h-36,32,37),'alpha')
        with f.artwork(x+w+12,y+h-12):
            lettering(alphabet[code],box,'orange',cap_height=17.6)
with f.artwork(145,2234):
    lettering('CANCEL',(95,2224,100,21),'primary',cap_height=19)
# Begin at the left edge of the keyboard, inside the case, and leave 12 pixels above the bevel.
add('compact 49 157 952 2094\ncompact-hide nameplate\ncompact-hide ridge\ncompact-collapse y 750 132')
(skin / f'{prefix}.face').write_text('\n'.join(f.lines)+'\n',encoding='utf-8')
for name in ('GUST-FONT-LICENSE.txt','LPPL-1.3c.txt','README-TeX-Gyre-Heros.txt'):
    shutil.copyfile(gx / name,skin / name)
for name in ('38g.ico','keyb38.kmi'):
    shutil.copyfile(args.support / name,skin / name)
write_scripts(args.source,skin,photo,prefix,src,'38G')
layout.finish()
