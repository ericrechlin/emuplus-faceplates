#!/usr/bin/env python3
"""Build the Model E keyboard on the HP 49G moulds, in their design coordinates."""
import argparse
from hashlib import sha256
from pathlib import Path

import layout
import re
import shutil
import sys

from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

parser = argparse.ArgumentParser(description=__doc__)
for name in ('realcalcs', 'pioneer', 'support', 'jost_italic'):
    parser.add_argument(name, type=Path)
parser.add_argument('bookman_bold_italic', type=Path, nargs='?',
                    help='Bookman Old Style Bold Italic, for the model name; without it the '
                         'name already in the face is kept')
parser.add_argument('--model', choices=('39G','40G'), default='39G')
args = parser.parse_args()
sys.path.insert(0, str(args.pioneer.resolve()))
from make_face import coords, read_blocks
from make_pioneer_dual_shift import draw_path
from realcalcs import KeyboardFace, stacked_dots, write_scripts
from legends_49g import read_masters

skins = layout.stage()
donor = skins/'real49g-xxxl'
stem = 'real'+args.model.lower()
photo, prefix = stem+'-l', stem+'-adaptive'
output = skins/photo
output.mkdir(exist_ok=True)
kml_hash, image_hash = {
    '39G': ('e9fb432c301fc3ee5b34b78e02203dd17ff6efd5f478edcc7555ac4d866ca66e',
            '2602e23cae2cde97cc4531aefea52a0372c48f08635be6cf5cc2447f5207a737'),
    '40G': ('b6345f83a3306ff6b8eead108317f2558f06a51859cc2252a77ef55422623ac8',
            '13a6ebbdb28385c0806ee7baa21c67c92e76c43703a60d66a7ecf657b873802d'),
}[args.model]
for path, digest in [
    (args.realcalcs/(photo+'.kml'), kml_hash),
    (args.realcalcs/(photo+'.png'), image_hash),
    (args.jost_italic, '15a6f7e3e11f9e8e338a583a6fe03e8f6b1d9ce877efa3fe579282b6c1cb15fe'),
    (args.bookman_bold_italic, '8a76141b7cc1a675504fe613b29d08b7754d096a3bac722cf76b0a8e9a700ba7'),
]:
    if path and sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Unexpected source for {args.model}: {path}')

kml = (args.realcalcs/(photo+'.kml')).read_text(encoding='cp1252')
base = (donor/'real49g-adaptive.face').read_text()
# Only the display needs a runtime font. Keyboard print is emitted as curves.
display_font = 'BezelSans-RegularItalic.ttf'
shutil.copyfile(donor/display_font, output/display_font)
shutil.copyfile(donor/'OFL-Jost.txt', output/'OFL-Jost.txt')
for name in ('keyb3940.kmi', 'patch.39g', '39g.ico'):
    shutil.copyfile(args.support/name, output/name)

f = KeyboardFace()
blue, orange, white = '#b6e2ff', '#f6a15f', '#fcfcfa'
silver = '#c4c4b8'
# Use the entire case, finish and glass of the 49G. The 39G has a single
# emblem and plain printing above and below the glass.
case = base.split('compact-group badge', 1)[0]
case = re.sub(r'^font (medium|bold) .*\n','',case,flags=re.M)
for old, new in {'#678097':'#23263d', '#c0d2dd':'#53566b',
                 '#415363':'#343646', '#262c30':'#242530', '#0b0f10':'#282733'}.items():
    case = case.replace(old, new)
# The 39G's dark paint reflects a weaker band of light across the keyboard.
def dark_blue_lighting(match):
    grid = bytes.fromhex(match[1])
    return 'light-grid 93 200 '+bytes(128+round((v-128)*.54) for v in grid).hex()

case = re.sub(r'light-grid 93 200 ([0-9a-f]+)', dark_blue_lighting, case)
f.add(case.rstrip())


def face_curve(line):
    path = RecordingPen()
    parse_path(line[line.index(' M ')+1:].replace(' M ', ' Z M ')+' Z', path)
    return path


def ink_bounds(curve):
    bounds = BoundsPen(None)
    curve.replay(bounds)
    return bounds.bounds


def fit(curve, cx, cy, w, h, colour, when=''):
    l,t,r,b = ink_bounds(curve)
    tr = Identity.translate(cx,cy).scale(w/(r-l),h/(b-t)).translate(-(l+r)/2,-(t+b)/2)
    draw_path(f, curve, tr, colour, (cx,cy), when)


def text_curve(font, word, fallback=None):
    curve = RecordingPen()
    advance = 0
    for char in word:
        src = font if ord(char) in font.getBestCmap() else fallback
        glyphs = src.getGlyphSet()
        name = src.getBestCmap()[ord(char)]
        pen = SVGPathPen(glyphs)
        glyphs[name].draw(pen)
        if pen.getCommands():
            parse_path(pen.getCommands(), TransformPen(curve, Identity.translate(advance,0).scale(1,-1)))
        advance += src['hmtx'][name][0]
    return curve


f.add('compact-group badge')
with f.artwork(750,231,'nameplate'):
    emblem = RecordingPen()
    lines = base.split('# artwork nameplate\n',1)[1].split('stretch-anchor none',1)[0]
    # The first four paths in the 1979 wordmark are the two sides of the
    # rectangular emblem and the two letterforms inside its circular opening.
    for path in [s for s in lines.replace('\npath+ ',' ').splitlines() if s.startswith('path ')][:4]:
        face_curve(path).replay(emblem)
    fit(emblem,750,231,139,89,silver)
if args.model == '39G':
    with f.artwork(590,168,'alignment'):
        draw_path(f,'M 0 0 L 11 -19 L 22 0 Z',Identity.translate(579,175),silver,(590,168))
f.add('compact-group none')
with f.artwork(745,1035,'model'):
    if args.bookman_bold_italic:
        fit(text_curve(TTFont(args.bookman_bold_italic),'HP '+args.model),745,1035,286,54,silver)
    else:
        committed = (output/(prefix+'.face')).read_text(encoding='utf-8')
        group = committed.split('# artwork model\n',1)[1].split('\nstretch-anchor none',1)[0]
        for line in group.splitlines()[1:]:     # after its stretch-anchor
            f.add(line)
f.add('display '+base.split('\ndisplay ',1)[1].split('# artwork legend',1)[0].rstrip())

font = TTFont(donor/'BezelSans-MediumItalic.ttf')
regular = TTFont(donor/display_font)
full_font = instantiateVariableFont(TTFont(args.jost_italic), {'wght':575}, inplace=True)
masters = read_masters(skins/'real49gp-xxxl')
# Model E uses its own divide and multiply print. Keep these contours
# centered in local coordinates so Model X key sizes cannot change them.
for word, drawing in {
    '÷': (
        'M -23.11 -3.69 L 23.43 -3.69 Q 24.97 -3.69 26.01 -2.62 Q 27.05 -1.55 27 -0.03 '
        'Q 26.87 3.69 23.11 3.69 L -23.43 3.69 Q -24.97 3.69 -26.01 2.62 '
        'Q -27.05 1.55 -27 0.03 Q -26.87 -3.69 -23.11 -3.69 Z '
        'M 0.79 -21.6 Q 2.95 -21.6 4.42 -20.09 Q 5.88 -18.58 5.81 -16.44 '
        'Q 5.73 -14.29 4.14 -12.76 Q 2.54 -11.23 0.37 -11.23 Q -1.79 -11.23 -3.26 -12.74 '
        'Q -4.73 -14.25 -4.65 -16.39 Q -4.57 -18.54 -2.98 -20.07 Q -1.39 -21.6 0.79 -21.6 Z '
        'M -0.37 11.23 Q 1.79 11.23 3.26 12.74 Q 4.73 14.25 4.65 16.39 Q 4.57 18.54 2.98 20.07 '
        'Q 1.39 21.6 -0.79 21.6 Q -2.95 21.6 -4.42 20.09 Q -5.88 18.58 -5.81 16.44 '
        'Q -5.73 14.29 -4.14 12.76 Q -2.54 11.23 -0.37 11.23 Z'),
    '×': (
        'M -25.71 -20.37 L -18.53 -27.67 L 0.27 -6.66 L 20.39 -27.68 L 27 -20.49 L 6.36 -0.06 '
        'L 25.71 20.37 L 18.53 27.67 L -0.27 6.66 L -20.39 27.68 L -27 20.49 L -6.36 0.06 '
        'L -25.71 -20.37 Z'),
}.items():
    curve = RecordingPen()
    parse_path(drawing, curve)
    masters[word] = curve
# Reuse the other finished single-stroke operators on the 49G.
for word, code in [('−',85),('+',95),('•',103)]:
    line = re.search(rf'^when key {code} 0 path #f9fbff .*$',base.replace('\npath+ ',' '),re.M)[0]
    masters[word] = face_curve(line)
# Keep the upright 49g+ comma. The 49g+ supplies the shifted integral for
# d/dx. Apply the inclination of the 39G printing in top-down coordinates.
plus = (skins/'real49gp-xxxl/real49gp-adaptive.face').read_text()
integral = plus.split('\nstretch-anchor 950.5 1413.5\n',1)[1].split('\nstretch-anchor none',1)[0]
# The photographed sigma has narrow rules and short end serifs.
sigma = RecordingPen()
parse_path('M 0 0 H 11 V 2.6 H 10.2 L 9.7 1 H 2.2 L 7.4 6.3 '
           'L 2.2 12 H 9.8 L 10.5 10.2 H 11.2 L 11 13 H 0 V 12.1 '
           'L 5.8 6.4 L 0 .9 Z',sigma)
for word, curve in [('∫',face_curve(integral.replace('\npath+ ',' '))), ('∑',sigma)]:
    masters[word] = RecordingPen()
    curve.replay(TransformPen(masters[word], Identity.skew(-.20)))
pi_line, = [s for s in base.replace('\npath+ ',' ').splitlines() if s.startswith('path #485b90 uniform 910.0 ')]
masters['π'] = face_curve(pi_line)
old = (skins/'real48gx-xxxl/real48gx-adaptive.face').read_text()
group = old.split('\nstretch-anchor 729.0 2081\n',1)[1].split('stretch-anchor none',1)[0]
angle = RecordingPen()
for line in group.replace('\npath+ ',' ').splitlines():
    face_curve(line).replay(angle)
masters['∠'] = angle
old = (skins/'real38g-xxxl/real38g-adaptive.face').read_text().replace('\npath+ ',' ')
composite = re.search(r'^when key 45 0 path primary .*$',old,re.M)[0]
masters['√'] = face_curve(re.search(r'^path aqua uniform 916 1335 .*$',old,re.M)[0])
theta = face_curve(' M '+' M '.join(composite.split(' M ')[-3:]))
masters['θ'] = RecordingPen()
theta.replay(TransformPen(masters['θ'], Identity.skew(-.20)))

# The negation key has lighter parentheses around the original minus stroke.
light_font = instantiateVariableFont(TTFont(args.jost_italic), {'wght':385}, inplace=True)
prefix_curve = text_curve(font,'X,T,',full_font)
_, prefix_top, _, prefix_bottom = ink_bounds(prefix_curve)
_, cap_top, _, cap_bottom = ink_bounds(text_curve(font,'XT',full_font))

scale = 1478/537
alpha_unit = 12*scale/regular['glyf']['H'].yMax
period = regular['glyf'][regular.getBestCmap()[ord('.')]]
alpha_dot = (period.xMax-period.xMin)*alpha_unit

def legend(word, cx, cy, w, h, colour, when=''):
    """Widths and heights of the photographed ink are in Large skin pixels."""
    if word == 'X,T,θ':
        fit(prefix_curve,cx-w*.14*scale,cy,w*.69*scale,h*scale,colour,when)
        sy = h*scale/(prefix_bottom-prefix_top)
        top = cy-h*scale/2+(cap_top-prefix_top)*sy
        height = (cap_bottom-cap_top)*sy
        fit(masters['θ'],cx+w*.37*scale,top+height/2,w*.235*scale,height,colour,when)
        return
    if word == '(-)':
        offset = (w-11)*scale/2
        for ch,dx in [('(',-offset),(')',offset)]:
            fit(text_curve(light_font,ch),cx+dx,cy,11*scale,h*scale,colour,when)
        fit(text_curve(font,'-',full_font),cx,cy,9*scale,3*scale,colour,when)
        return
    if word in (':', ';'):
        stacked_dots(f,(cx+2.3*scale,cy-6.8*scale),(cx-1.6*scale,cy+3.5*scale),
                  alpha_dot,colour,(cx,cy),comma_tail=(word == ';'))
        return
    if word == '!':
        stroke = ('M 3.6 .1 Q 5.1 -.2 4.75 1.5 L 2.35 8.4 Q 2.0 9.45 1.45 9.28 '
                  'Q .90 9.15 1.12 8.2 L 2.23 1.6 Q 2.43 .35 3.6 .1 Z '
                  'M 1 10.5 A 1 1 0 1 1 1 12.5 A 1 1 0 1 1 1 10.5 Z')
        tr = Identity.translate(cx,cy).scale(scale).translate(-2.4,-6.25)
        draw_path(f,stroke,tr,colour,(cx,cy),when)
        return
    if word in ('(',')','[',']','{','}'):
        fit(text_curve(light_font,word),cx,cy,w*scale,h*scale,colour,when)
        return
    if word in ('X²','Xʸ','ⁿ√','x⁻¹','eˣ','10ˣ'):
        left, right = {'X²':('X','2'),'Xʸ':('X','Y'),'ⁿ√':('n','√'),
                       'x⁻¹':('X','−\ue101'),'eˣ':('e','X'),'10ˣ':('\ue1010','X')}[word]
        if word == 'ⁿ√':
            legend(left,cx-.36*w*scale,cy-.13*h*scale,w*.26,h*.64,colour,when)
            legend(right,cx+.10*w*scale,cy,w*.80,h,colour,when)
        else:
            width = 8.5 if word == 'eˣ' else w*.62
            legend(left,cx-.19*w*scale,cy+.13*h*scale,width,h*.74,colour,when)
            legend(right,cx+.33*w*scale,cy-.27*h*scale,w*.34,h*.46,colour,when)
        return
    if word in ('÷','×','−','+','•',',','π','∫','∑','∠','θ','√'):
        curve = masters[word]
    else:
        curve = text_curve(font if when else regular,word.replace('1','\ue101'),full_font)
    fit(curve,cx,cy,w*scale,h*scale,colour,when)


# Source centres are used to register the shifted and alphabet printing
# against their particular mould, even where the first column changes width.
groups = {int(code):part for code,part in re.findall(r'^key (\d+) (.*?)(?=^key |\Z)',base,re.M|re.S)}
buttons = {code:(*coords(block,'Offset'),*coords(block,'Size')) for code,block in read_blocks(kml,'Button')}
def hit(code):
    return tuple(map(int,groups[code].splitlines()[0].split()[:4]))


def upper_center(code, photo_cx, h, lift):
    x,y,width,_ = hit(code)
    px,_,pw,_ = buttons[code]
    return x+width/2+(photo_cx-px-pw/2)*scale, y-lift-h*scale/2


def alpha_print(code, word, photo_cx, h, lift):
    cx,cy = upper_center(code,photo_cx,h,lift)
    curve = text_curve(regular,word)
    l,t,r,b = ink_bounds(curve)
    tr = Identity.translate(cx,cy).scale(alpha_unit).translate(-(l+r)/2,-(t+b)/2)
    with f.artwork(cx,cy):
        draw_path(f,curve,tr,orange,(cx,cy))


# Centre, width and height of each printed run in the Large photograph.
shift_rows = {
  3:[('MODES',87,43,10),('NOTE',176,34,10),('SKETCH',263,49,10)],
  4:[('CHARS',74,42,10),('CMDS',160,35,10),('∫',235,11,17),('EEX',330,24,10),('CLEAR',426,39,10)],
  5:[('ASIN',69,31,10),('ACOS',159,37,10),('ATAN',247,36,10),('eˣ',327,21,12),('10ˣ',416,25,12)],
  6:[('√',65,23,12),('ⁿ√',156,28,13),('ABS',244,26,10),('ARG',329,28,10),('x⁻¹',417,25,13)],
  7:[('MEMORY',80,57,10),('LIST',153,26,10),('{',234,9,14),('}',322,9,14),('!',410,7,12)],
  8:[('alpha',69,35,15),('MATRIX',166,50,10),('[',234,10,14),(']',321,10,14),('∠',414,17,14)],
  9:[None,('PROGRM',166,54,10),('SYNTAX',252,51,10),('π',325,15,12),('∑',413,14,13)],
 10:[('OFF',64,25,10),('NOTEPAD',165,60,10),('=',235,11,7),('AND',332,29,10),('ANS',419,29,10)],
}
for row, words in shift_rows.items():
    for col, item in enumerate(words,1):
        if item:
            word,cx,w,h = item
            cx,cy = upper_center(row*10+col,cx,h,16)
            with f.artwork(cx,cy):
                legend(word,cx,cy,w,h,blue)
for row, letters in [(5,'ABCD'),(6,'EFGHI'),(7,'JKLMN'),(8,'OPQRS'),(9,' TUVW'),(10,' XYZ')]:
    for col, ch in enumerate(letters,1):
        if ch!=' ':
            letter_cx = [119,206,294,382,472][col-1] + (4 if ch=='T' else 0)
            alpha_print(row*10+col,ch,letter_cx,12,36)
alpha_print(105,'SPACE',462,10,33)
# The setup bracket ties the first three application keys together.
x1,y1,w1,_ = hit(21)
x3,_,w3,_ = hit(23)
left,right = x1+w1/2,x3+w3/2
mid = (left+right)/2
with f.artwork(mid,y1-34):
    legend('SETUP',mid,y1-34,38,10,blue)
    for a,b in ((left,mid-125),(mid+125,right)):
        f.rect(a,y1-36,b-a,3,'fill '+blue)
    for x in (left,right-3):
        f.rect(x,y1-36,3,17,'fill '+blue)

primary = {
  21:('SYMB',42,13),22:('PLOT',45,13),23:('NUM',42,13),
  31:('HOME',51,13),32:('APLET',49,13),33:('VIEWS',47,13),
  41:('VARS',41,13),42:('MATH',49,13),43:('d/dx',42,16),44:('X,T,θ',43,15),45:('DEL',32,13),
  51:('SIN',29,13),52:('COS',33,13),53:('TAN',34,13),54:('ln',18,15),55:('log',28,17),
  61:('X²',28,19),62:('Xʸ',30,19),63:('(',10,19),64:(')',10,19),65:('÷',21,20),
  71:(',',5.5,8.5),72:('7',18,22),73:('8',17,22),74:('9',18,22),75:('×',17,18),
  81:('ALPHA',51,13),82:('4',18,22),83:('5',18,22),84:('6',18,22),85:('−',19,4),
  91:('SHIFT',44,13),92:('1',10,22),93:('2',17,22),94:('3',17,22),95:('+',17,18),
  101:('ON',36,18),102:('0',17,22),103:('•',5,5),104:('(-)',29,28),105:('ENTER',51,13),
}

# In Large photo units, centred on the cap. The narrower side moulds
# use the same reduction for both directions. Reflect each master at its pivot.
side_triangle = 'M -12.5 0 L 12.5 -14 L 12.5 14 Z'
up_triangle = 'M 0 -13 L -15 13 L 15 13 Z'
for code in buttons:
    group = groups[code]
    first = group.splitlines()[0]
    f.add(f'key {code} {first}')
    if code >= 121:
        continue
    socket, _ = group[len(first)+1:].split(f'when key {code} 0 ',1)
    f.add(socket.replace('#bed1db','#575b70').rstrip())
    pale = code<40 or code==101
    black = code>=65 and code not in (71,81,91,101)
    colours = ('#666865','#bcbfba','#a4a7a1') if pale else (
        ('#151418','#383238','#292629') if black else ('#444347','#858487','#69686b'))
    x,y,w,h = hit(code)
    cx,cy = x+w/2,y+h/2
    for state in (0,1):
        when = f'when key {code} {state} '
        layers = (when+group.split(when,1)[1]).split('# artwork primary',1)[0]
        colour_iter = iter(colours)
        f.add(re.sub(r'(when key \d+ [01] path )#[a-f0-9]{6}',
                     lambda m:m[1]+next(colour_iter),layers).rstrip())
        if code < 20:
            continue
        with f.artwork(cx,cy,'primary'):
            if code>=110:
                side = code in (110,112)
                size = scale*(.88 if side else 1)
                tr = Identity.translate(cx,cy+(2 if side else 0)).scale(
                    -size if code==110 else size, -size if code==111 else size)
                draw_path(f,side_triangle if side else up_triangle,tr,blue,(cx,cy),when)
            else:
                ink = orange if black or code==81 else blue if code==91 else white
                word,width,height = primary[code]
                legend(word,cx,cy,width,height,ink,when)

# Match the theta master's ink to the regular alphabet.
for code,word,w,h,offset,ink in [(101,'CANCEL',52,10,0,white),(102,'θ',8.4,12.6,26,orange),
                                (103,':',6,14,26,orange),(104,';',8,16,26,orange)]:
    x,y,kw,kh = hit(code)
    cx,cy = x+kw/2+offset*scale,y+kh+28
    with f.artwork(cx,cy):
        legend(word,cx,cy,w,h,ink)
for line in base.splitlines():
    if line.startswith(('compact ','compact-collapse ','compact-hide ','compact-move corner')):
        f.add(line)
(output/(prefix+'.face')).write_text('\n'.join(f.lines)+'\n',encoding='utf-8')
write_scripts(args.realcalcs,output,photo,prefix,kml,args.model,original_size='Large Full')
layout.finish()
