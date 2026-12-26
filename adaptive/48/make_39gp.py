#!/usr/bin/env python3
"""Build HP 39g+, 39gs and 40gs layouts from the Large Full skins."""
import argparse
from pathlib import Path

import layout
import re
import shutil
import sys

import numpy as np
import pathops
from PIL import Image
from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

parser = argparse.ArgumentParser(description=__doc__)
for name in ('realcalcs', 'pioneer', 'support'):
    parser.add_argument(name, type=Path)
parser.add_argument('--model', choices=('39g+', '39gs', '40gs'), default='39g+')
args = parser.parse_args()
sys.path.insert(0, str(args.pioneer.resolve()))
from make_face import coords, read_blocks
from make_pioneer_dual_shift import draw_path
from realcalcs import KeyboardFace, stacked_dots, tint_49gp_well, write_scripts
from legends_49g import read_masters

skins = layout.stage()
donor = skins / 'real48gii-l'
stem = 'real'+args.model.replace('+', 'p')
photo_name = stem+'-l'
gs = args.model.endswith('gs')
output = skins / photo_name
output.mkdir(exist_ok=True)
prefix = stem+'-adaptive'
kml = (args.realcalcs / (photo_name+'.kml')).read_text(encoding='cp1252')
# All three models use the same legend geometry. Register it once from the blue keyboard.
registration = skins/'real39gp-l' if gs else args.realcalcs
photo = np.asarray(Image.open(registration / 'real39gp-l.png').convert('RGB'), dtype=int)
base = (donor / 'real48gii-adaptive.face').read_text()
f = KeyboardFace()
# Positions below are in the Large photograph. Retain the design resolution
# of the 48gII so its screen, emblem and motion distances are shared exactly.
sx, sy = 1102/538, 2330/1137
sheen = ' texture sheen 14 2 4201'


def sample(box, condition=None):
    x, y, w, h = box
    pixels = photo[y:y+h, x:x+w].reshape(-1, 3)
    if condition:
        pixels = pixels[condition(*pixels.T)]
    return '#' + bytes(np.round(np.median(pixels, axis=0)).astype('uint8')).hex()


def tone(rgb, delta):
    return '#' + bytes(max(0, min(255, c+delta)) for c in bytes.fromhex(rgb[1:])).hex()


shell = sample((9,440,11,30))
# The lower-right panel supplies a dark blue midtone for the uniform coat.
plate = tone(sample((487,930,8,8)), -9)
bezel = sample((460,375,8,8))
soft = sample((70,444,32,17))
middle_cap = sample((68,645,50,5))
lower_cap = sample((158,830,12,28))
alpha_cap = sample((68,891,51,9))
shift = sample((68,962,50,8))
orange = sample((141,482,37,15), lambda r,g,b: r-b>110)
ink = sample((74,510,26,12), lambda r,g,b: g<58)
white = sample((411,1034,58,20), lambda r,g,b: g>200)

# Medians of the reference case materials. For print, select the dark
# or bright end of the sample so the background cannot dilute thin strokes.
def material(box, quantile=.5):
    x,y,w,h = box
    region = reference[y:y+h,x:x+w].reshape(-1,3)
    region = region[np.argsort(region.sum(axis=1), kind='stable')]
    return '#' + bytes(region[int(len(region)*quantile)].astype('uint8')).hex()

alpha_ink, cancel_ink, model_ink = ink, white, white
if gs:
    reference = np.asarray(Image.open(args.realcalcs / (photo_name+'.png')).convert('RGB'), dtype=int)
    near_white = args.model == '39gs'
    shell = material((12,438,9,24))
    plate = material((480,850,12,16))
    bezel = material((450,372,12,12))
    soft = material((80,445,22,10))  # lavender on 39gs, light grey on 40gs
    middle_cap = '#51565d'  # 49g+ middle keys
    lower_cap = plate if near_white else '#2e2928'  # 48gII lower keys on 40gs
    alpha_cap = material((67,892,45,31))  # ALPHA key
    shift = material((67,960,45,31))
    alpha_ink = material((116,672,21,18), .05 if near_white else .96)
    orange = material((141,481,36,13), .03 if near_white else .97)
    model_ink = material((64,42,29,28), .04 if near_white else .96)
    white = material((63,506,44,18), .97)
    ink = material((67,1028,52,29), .03)
    cancel_ink = material((64,1064,54,22), .07) if near_white else '#965757'

# The two hardware photos show a cool slate coat under different lighting.
# The surrounding shell and matte insert use the shared 50g materials.
if args.model == '40gs':
    plate, bezel = '#74767a', '#222225'
    soft = tone(middle_cap, 48)

for filename in ('BezelSans-Regular.ttf', 'BezelSans-Medium.ttf', 'BezelSans-Bold.ttf', 'OFL-Jost.txt'):
    shutil.copyfile(donor/filename, output/filename)
for filename in ('keyb3940.kmi', 'patch.39g', stem[4:]+'.ico'):
    shutil.copyfile(args.support/filename, output/filename)

fonts = {w: TTFont(donor / f'BezelSans-{w.title()}.ttf') for w in ('medium','bold','regular')}
masters = read_masters(skins / 'real49gp-xxxl')


def path_from_face(line):
    drawing = RecordingPen()
    commands = line[line.index(' M ')+1:]
    parse_path(commands.replace(' M ', ' Z M ')+' Z', drawing)
    return drawing


# The 38G generator constructed theta, including its two counters, as the
# final three contours of X,T,theta. The bare radical is the first path of
# its indexed-root group. Reuse those curves at the new printed dimensions.
old = (skins/'real38g-xxxl/real38g-adaptive.face').read_text().replace('\npath+ ', ' ')
composite = re.search(r'^when key 45 0 path primary .*$', old, re.M)[0]
masters['θ'] = path_from_face(' M '+' M '.join(composite.split(' M ')[-3:]))
masters['√'] = path_from_face(re.search(r'^path aqua uniform 916 1335 .*$', old, re.M)[0])
# Use the finished shifted TAN and right-shift SPC outlines. The latter
# has two separately painted contours (rays and interior angle mark).
def shifted_paths(model, anchor):
    source = (skins/f'real{model}-xxxl'/f'real{model}-adaptive.face').read_text()
    group = source.split(f'\nstretch-anchor {anchor}\n', 1)[1].split('\nstretch-anchor none', 1)[0]
    return [path_from_face(line) for line in group.replace('\npath+ ', ' ').splitlines()]


shift_symbols = {'∫': shifted_paths('49gp', '950.5 1413.5'),
                 '∠': shifted_paths('48gx', '729.0 2081')}

# The chassis, screen and badge follow the current 48gII master. Its display
# definition includes the shared six annunciators. Only the nameplate and
# the two plastic materials change.
header = base.split('# artwork legend\n', 1)[0]
case, nameplate = header.split('compact-group nameplate\n')
materials = {
    '#514c4b texture grain 12 4 5917 adaptive': tone(shell,-17),
    '#635e5b texture grain 12 4 5917 adaptive': shell,
    '#c7c4c2': tone(plate,24), '#dfdcda': plate,
    '#68696d': tone(bezel,-14), '#87888e texture sheen 12 1 1387': bezel,
}
if args.model == '40gs':
    for colour, black in (('#514c4b','#302e30'),('#635e5b','#444244')):
        materials[colour+' texture grain 12 4 5917 adaptive'] = black+' texture grain 12 4 5917 adaptive'
    materials['#68696d'] = '#131315'
for before, after in materials.items():
    case = case.replace(before,after)
# No green/yellow 48gII alpha ink is used by this keyboard.
case = re.sub(r'^color (?:white|orange|yellow|dark) .*\n', '', case, flags=re.M)
if args.model == '39gs':
    case = case.replace(sheen, '')
f.add(case.rstrip())
f.add('compact-group nameplate')


ON_EM, ON_LEFT = 43.012, 33.903


def draw_text(word, box, color, weight, when='', *, cap_height=None):
    """Fit the actual Jost ink, including the lowercase descenders."""
    x,y,w,h = box
    font = fonts[weight]
    glyphs, cmap = font['glyf'], font.getBestCmap()
    bounds = []
    pen = 0
    for char in word:
        glyph = glyphs[cmap[ord(char)]]
        if glyph.numberOfContours:
            bounds.append((pen+glyph.xMin,glyph.yMin,pen+glyph.xMax,glyph.yMax))
        pen += font['hmtx'][cmap[ord(char)]][0]
    left,bottom = np.min(bounds, axis=0)[:2]
    right,top = np.max(bounds, axis=0)[2:]
    cx,cy = (x+w/2)*sx, (y+h/2)*sy
    if cap_height is not None:
        unit = cap_height/glyphs['H'].yMax
        w,h = (right-left)*unit,(top-bottom)*unit
        x,y = cx/sx-w/2,cy/sy-h/2
    scale_x,scale_y = w*sx/(right-left), h*sy/(top-bottom)
    px = x*sx-left*scale_x
    py = y*sy+(top-glyphs['H'].yMax/2)*scale_y
    em = scale_x*font["head"].unitsPerEm
    ratio = scale_y/scale_x
    if word == 'ON':
        # The ON legend is one size on every faceplate, larger than the photographed
        # ink, on the same centre and line.
        px, em = cx - ON_LEFT, ON_EM
    style = '' if weight=='regular' else weight
    f.add(f'{when}text {px:.3f} {py:.3f} {em:.3f} '
          f'{color} left {style} yscale {ratio:.5f} uniform {cx:g} {cy:g} "{word}"')


def glyph(word, box, color, when=''):
    x,y,w,h = box
    paths = shift_symbols[word] if word in shift_symbols else [masters[word]]
    bounds = BoundsPen(None)
    for path in paths:
        path.replay(bounds)
    l,t,r,b = bounds.bounds
    cx,cy = (x+w/2)*sx, (y+h/2)*sy
    fx,fy = w*sx/(r-l), h*sy/(b-t)
    if word in shift_symbols:
        fx = fy = min(fx,fy)
    fit = Identity.translate(cx,cy).scale(fx,fy).translate(-(l+r)/2,-(t+b)/2)
    for path in paths:
        draw_path(f,path,fit,color,(cx,cy),when)


# Both marks use the dot diameter of the alphabet's regular period.
period = fonts['regular']['glyf'][fonts['regular'].getBestCmap()[ord('.')]]
alpha_dot = (period.xMax-period.xMin)*12*sx/fonts['regular']['glyf']['H'].yMax


def legend(word, box, color, weight='medium', when=''):
    x,y,w,h = box
    def part(a,b,c,d):
        return x+a*w,y+b*h,c*w,d*h
    with f.artwork((x+w/2)*sx,(y+h/2)*sy,'primary' if when else 'legend'):
        if word in (':',';'):
            cx,cy = (x+w/2)*sx,(y+h/2)*sy
            stacked_dots(f,(cx,cy-5*sy),(cx,cy+2.5*sy),alpha_dot,color,(cx,cy),comma_tail=(word == ';'))
        elif word in masters or word in shift_symbols:
            glyph(word,box,color,when)
        elif word=='X,T,θ':
            draw_text('X,T,',part(0,.06,.72,.94),color,weight,when)
            glyph('θ',part(.75,0,.25,.85),color,when)
        elif word in ('X²','Xʸ','x⁻¹'):
            draw_text(word[0],part(0,.30,.52,.70),color,weight,when)
            exponent = {'X²':'2','Xʸ':'Y','x⁻¹':'−1'}[word]
            draw_text(exponent,part(.58,0,.42,.51),color,weight,when)
        elif word=='ⁿ√':
            glyph('√',part(.04,.13,.96,.87),color,when)
            draw_text('n',part(0,0,.28,.39),color,weight,when)
        else:
            draw_text(word,box,color,weight,when)


with f.artwork(74,148,'model'):
    if gs:
        y = 47 if near_white else 43
        draw_text('HP '+args.model,(65,y,80,23),model_ink,'regular')
        draw_text('Graphing Calculator',(65,y+26,196,24),model_ink,'regular')
    else:
        draw_text('hp',(65,42,26,25),white,'bold')
        draw_text('39g+',(101,43,56,25),white,'regular')
        draw_text('graphing calculator',(65,69,206,25),white,'regular')
if args.model != '40gs':
    x = 262 if gs else 226
    with f.artwork(x*sx,38*sy,'alignment'):
        draw_path(f,f'M {x-5} 42 L {x} 33 L {x+5} 42 Z',Identity.scale(sx,sy),
                  '#171716' if gs else '#ffffff',None)
emblem = nameplate.split('# artwork emblem\n',1)[1]
if gs:
    master = (skins/'real50g-xxxl/real50g-adaptive.face').read_text()
    badge = master.split('# artwork emblem\n',1)[1].split('compact-group none',1)[0]
    emblem = badge + 'compact-group none' + emblem.split('compact-group none',1)[1]
f.add('# artwork emblem\n'+(emblem if gs else emblem.replace(sheen,'')).rstrip())

# Primary legends occupy the interior of each KML hit rectangle. Use the
# strong ink separation to register the lettering, never to trace its edge.
primary = {
    21:'SYMB',22:'PLOT',23:'NUM',31:'HOME',32:'APLET',33:'VIEWS',
    41:'VARS',42:'MATH',43:'d/dx',44:'X,T,θ',45:'DEL',
    51:'SIN',52:'COS',53:'TAN',54:'ln',55:'log',61:'X²',62:'Xʸ',63:'(',64:')',65:'÷',
    71:',',72:'7',73:'8',74:'9',75:'×',81:'ALPHA',82:'4',83:'5',84:'6',85:'−',
    91:'SHIFT',92:'1',93:'2',94:'3',95:'+',101:'ON',102:'0',103:'•',104:'(-)',105:'ENTER',
}
if gs:
    primary.update({54:'LN', 55:'LOG'})
shift_rows = [
    (551,567, ['MODES','NOTE','SKETCH']),
    (617,637, ['CHARS','CMDS','∫','EEX','CLEAR']),
    (680,697, ['ASIN','ACOS','ATAN','e^x','10^x']),
    (739,758, ['√','ⁿ√','ABS','ARG','x⁻¹']),
    (802,819, ['MEMORY','LIST','{','}','!']),
    (865,886, ['alpha','MATRIX','[',']','∠']),
    (934,953, [None,'PROGRAM','SYNTAX','π','∑']),
    (1003,1021,['OFF','NOTEPAD','=','AND','ANS']),
]


def ink_box(rect, selection):
    x,y,w,h = rect
    r,g,b = photo[y:y+h,x:x+w].transpose(2,0,1)
    iy,ix = np.nonzero(selection(r,g,b))
    if not ix.size:
        raise ValueError(f'No printed ink in {rect}')
    return x+ix.min(), y+iy.min(), np.ptp(ix)+1, np.ptp(iy)+1


# Read the actual socket extents, including the bowed lower edge. Row
# spacing and key widths vary, especially across the directional pad.
holes = {}
for match in re.finditer(r'^key (\d+) .*?\n([^\n]*)',base,re.M):
    code = int(match[1])
    if code >= 121:
        continue
    line = match[2]
    if line.startswith('path '):
        bounds = BoundsPen(None)
        path_from_face(line).replay(bounds)
        holes[code] = bounds.bounds
    else:
        x,y,w,h = map(float,line.split()[1:5])
        holes[code] = x,y,x+w,y+h


font = fonts['medium']
em = 26.0
unit = em/font['head'].unitsPerEm
cap_half = font['glyf']['H'].yMax*unit/2


def hole_midpoint(code):
    l,t,r,_ = holes[code]
    above = max(b for x,_,right,b in holes.values() if x<r and right>l and b<t)
    return (above+t)/2


# Preserve the bottom row's clearance to the extent allowed by the tightest
# pair of sockets. Compare the true ink center of each word to that midpoint.
bottom_row = range(101,106)
bottom_origin = max(map(hole_midpoint,bottom_row)) + 1.5
baseline_gap = holes[101][1] - bottom_origin - cap_half
row_words = [[None,'SETUP']] + [words for _,_,words in shift_rows]
for row, words in enumerate(row_words,2):
    for col, word in enumerate(words,1):
        if word and word.isascii() and word.isalpha():
            glyphs = [font['glyf'][font.getBestCmap()[ord(c)]] for c in word]
            ink_center = (max(g.yMax for g in glyphs) + min(g.yMin for g in glyphs))*unit/2
            code = row*10+col
            baseline_gap = min(baseline_gap, holes[code][1]-hole_midpoint(code)-ink_center)
# Round toward the keys so serialization keeps the limiting word below halfway.
baseline_gap = np.floor(baseline_gap*100)/100


def row_middle(row):
    return holes[row*10+1][1] - baseline_gap - cap_half


def row_word(word, cx, middle):
    # The face text origin is half a capital below its top. Centre the
    # actual run horizontally using its bearings and unmodified advances.
    advance = 0
    bounds = BoundsPen(font.getGlyphSet())
    for ch in word:
        name = font.getBestCmap()[ord(ch)]
        font.getGlyphSet()[name].draw(TransformPen(bounds, Identity.translate(advance,0)))
        advance += font['hmtx'][name][0]
    left,_,right,_ = bounds.bounds
    x = cx - (left+right)*unit/2
    with f.artwork(cx,middle):
        f.add(f'text {x:.3f} {middle:.3f} {em:g} {orange} left medium uniform {cx:g} {middle:g} "{word}"')


# A single Bezel Sans Medium opening brace supplies both impressions.
brace = RecordingPen()
font.getGlyphSet()[font.getBestCmap()[ord('{')]].draw(brace)
bounds = BoundsPen(None)
brace.replay(bounds)
bl,_,br,_ = bounds.bounds
for row,(y,end,words) in enumerate(shift_rows,3):
    columns = (64,137,205) if row==3 else (54,140,228,316,402)
    middle = row_middle(row)
    for col,(x,word) in enumerate(zip(columns,words),1):
        if not word:
            continue
        x0,_,w,h = ink_box((x,y,66,end-y),lambda r,g,b: (r-g>56)&(r-b>90))
        cx = (x0+w/2)*sx
        if row == 3:
            l,_,r,_ = holes[row*10+col]
            cx = (l+r)/2
        if (word.isascii() and word.isalpha()) or word in ('!', '[', ']'):
            row_word(word,cx,middle)
        elif word in ('{','}'):
            # Face paths store hundredths. An integral origin keeps every
            # rounded control point reflected exactly at both positions.
            cx = round(cx)
            baseline = middle + font['glyf']['H'].yMax*unit/2
            tr = Identity.translate(cx,baseline).scale(unit if word=='{' else -unit,-unit)
            with f.artwork(cx,middle):
                draw_path(f,brace,tr.translate(-(bl+br)/2,0),orange,(cx,middle))
        elif word == 'ⁿ√':
            # Fit the radical to the plain root's 13-pixel ink height.
            # Align their feet, leaving room for the index above the bar.
            height = 13/.87
            y0 = middle/sy + 6.5 - height
            legend(word,(x0,y0,w,height),orange)
        else:
            legend(word,(x0,middle/sy-h/2,w,h),orange)
setup_y = row_middle(2)
row_word('SETUP',159*sx,setup_y)
for x,w in ((87,50),(181,51)):
    f.rect(x*sx,setup_y,w*sx,1.1*sy,'fill '+orange)
for x in (87,231):
    f.rect(x*sx,setup_y,1.1*sx,6*sy,'fill '+orange)

# Alphabet legends are printed BELOW their assigned keys, and stay on the
# plate during travel. SPACE, theta and punctuation have their own positions.
def alpha_text(word, cx, cy):
    with f.artwork(cx*sx,cy*sy):
        draw_text(word,(cx,cy,0,0),alpha_ink,'regular',cap_height=12)


for y,letters in ((678,'ABCD'),(739,'EFGHI'),(801,'JKLMN'),(867,'OPQRS'),
                  (936,' TUVW'),(1001,' XYZ')):
    for x,char in zip((126,215,301,389,475), letters):
        if char!=' ':
            box = ink_box((x-8,y-1,18,16),lambda r,g,b: (g<69)&(b<93))
            cx,cy = box[0]+box[2]/2, box[1]+box[3]/2
            alpha_text(char,cx,cy)
alpha_text('SPACE',469.5,1008.5)
# The two-counter theta uses the alphabet's stem thickness.
for word,box in [('θ',(211.85,1071.4,6.3,10.2)),(':',(298,1070,4,12)),
                 (';',(386,1070,4,14)),('CANCEL',(70,1071,50,11))]:
    legend(word,box,cancel_ink if word=='CANCEL' else alpha_ink)

# Keep the 49g+ pad, hit boxes, sockets and three moving cap layers at
# their original coordinates. Only the carrier is painted in plate colours.
keyboard = (skins/'real49gp-xxxl/real49gp-adaptive.face').read_text()
well = keyboard.split('\nkey ',1)[0].rsplit('stretch-anchor none\n',1)[1]
well = re.sub(r'#[0-9a-f]{6}', lambda m: tint_49gp_well(m[0],plate), well)
f.add((well.replace(sheen,'') if args.model=='39gs' else well).rstrip())


def cap_layers(group, code, state):
    prefix = f'when key {code} {state} '
    start = group.index(prefix)
    end = group.index('# artwork primary',start)
    return [line.removeprefix(prefix) for line in group[start:end].splitlines()]


master_buttons = dict(read_blocks((registration/'real39gp-l.kml').read_text(encoding='cp1252'), 'Button'))
for code,block in read_blocks(kml,'Button'):
    if code>=121:
        f.add(re.search(rf'^key {code} .*$',base,re.M)[0])
        continue
    group = re.search(rf'^key {code} .*?(?=^key )',base if code < 110 else keyboard,re.M|re.S)[0].rstrip()
    if code>=110:
        if not gs:
            group = group.replace('#767477 #151416', '#35597f #080e17').replace(' texture sheen 30 1 7031', '')
        f.add(group)
        continue
    hit, socket = group.splitlines()[:2]
    f.add(hit)
    f.add(socket)
    pale = code<65 or code==71
    surface = middle_cap if pale else {81:alpha_cap,91:shift}.get(code,lower_cap)
    primary_ink = ink if pale else white
    if gs:
        if code == 71 and not near_white:
            surface = lower_cap
        if near_white:
            dark_print = code >= 65 and code not in (71,81,91)
        else:
            dark_print = code in (81,91)
        primary_ink = ink if dark_print else white
    if code>=20:
        # Sample only the size of the printed legend. Its position is set by
        # the visible top surface, which is slightly asymmetric in the socket.
        x,y = coords(master_buttons[code],'Offset')
        w,h = coords(master_buttons[code],'Size')
        _,_,iw,ih = ink_box((x+8,y+8,w-16,h-18),
                (lambda r,g,b: (g<88)&(b<100)) if pale else (lambda r,g,b: (g>165)&(r>155)))
    if gs and code in (54,55):
        # LN and LOG are capitals on these two models.
        x,y = coords(block,'Offset')
        w,h = coords(block,'Size')
        region = reference[y+8:y+h-9,x+8:x+w-8]
        iy,ix = np.nonzero(np.min(region, axis=2)>185)
        iw,ih = np.ptp(ix)+1, np.ptp(iy)+1
    for state in (0,1):
        when = f'when key {code} {state} '
        rim, top, shine = cap_layers(group, code, state)
        if code<20:
            for layer, stops in [(rim,[tone(soft,-18),tone(soft,-32)]),
                                 (top,[tone(soft,15),soft]),(shine,[tone(soft,26),soft])]:
                f.add(when+layer.split('gradient ')[0]+'gradient '+' '.join(stops))
            continue
        rim_ink = tone(surface,-24)
        if gs:
            # A lighter edge distinguishes the mould from its socket.
            rim_ink = tone(surface,-10)
        f.add(when+re.sub(r'^path #[0-9a-f]{6}', 'path '+rim_ink,rim))
        if code>=71 and (gs or code in (71,91)):
            # Shadow only the upper three units. Preserve the coloured
            # side and lower bevels on the shared 48gII rim.
            rim_path = pathops.Path()
            path_from_face(rim).replay(rim_path.getPen())
            l,t,r,_ = rim_path.bounds
            strip = pathops.Path()
            parse_path(f'M {l} {t} H {r} V {t+3} H {l} Z',strip.getPen())
            lip = RecordingPen()
            pathops.op(rim_path,strip,pathops.PathOp.INTERSECTION).draw(lip)
            draw_path(f,lip,Identity,'#19191c',None,when)
        f.add(when+re.sub(r'^path #[0-9a-f]{6}', 'path '+surface,top))
        f.add(when+shine.split('gradient ')[0]+f'gradient {tone(surface,26)} {surface}')
        bounds = BoundsPen(None)
        path_from_face(top).replay(bounds)
        left,upper,right,lower = bounds.bounds
        box = ((left+right)/(2*sx)-iw/2, (upper+lower)/(2*sy)-ih/2, iw, ih)
        legend(primary[code],box,primary_ink,'bold',when)

for line in base.splitlines():
    if line.startswith(('compact ', 'compact-hide ', 'compact-collapse ')):
        f.add(line)
(output/f'{prefix}.face').write_text('\n'.join(f.lines)+'\n',encoding='utf-8')
write_scripts(args.realcalcs,output,photo_name,prefix,kml,args.model,original_size='Large Full')

layout.finish()
