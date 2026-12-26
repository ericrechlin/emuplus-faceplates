#!/usr/bin/env python3
"""Build the 50g, 50g Blue, 49g+ and 48gII Full and Compact from the inputs listed in the skin README."""
import argparse
from itertools import islice
from pathlib import Path

import layout
import shutil
import sys
from xml.etree import ElementTree

import numpy as np
from PIL import Image
from fontTools import subset
from fontTools.misc.roundTools import otRound
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from bezel_sans import revise_outlines

parser = argparse.ArgumentParser(description=__doc__)
for directory in ('source', 'pioneer', 'jost', 'emulator_assets'):
    parser.add_argument(directory, type=Path)
parser.add_argument('--plain-jost', action='store_true',
                    help='use the upstream Jost glyph shapes for comparison')
parser.add_argument('--model', choices=('50g', '50g Blue', '49g+', '48gII'), default='50g')
args = parser.parse_args()
sys.path.insert(0, str(args.pioneer.resolve()))
from make_face import coords, read_blocks, svg_paths
from make_fonts import outline, set_glyph
from make_42s import fit_glyph
from make_pioneer_dual_shift import draw_path
from annunciator_art import size_annunciators
from realcalcs import KeyboardFace, tint_49gp_well, trace, write_adaptive_scripts, write_photo_script, write_scripts
import shift_legend
import program_symbols

# Paint of the 50g family. Where the silver-plate branches of the 49g+ and
# 48gII do not choose their own color, they keep the 50g values. `shifted` is
# the ink of the right-shifted functions, `alpha` the ink of the alpha letters
# and `primary` the ink of the key labels. `nameplate` is the ink of the model
# caption, `marker` the ink of the alignment marker, `emblem` the (frame,
# recess, plate, light edge, dark edge, ink) of the HP emblem and `pad_ring`
# the lit lip around a direction key's socket.
# The Blue colors follow the photograph of the blue 50g on Wikipedia
# (https://upload.wikimedia.org/wikipedia/commons/3/3e/HP_50G_azul.JPG),
# white-balanced to the paper beside the calculator. Its light keys carry dark
# printing, green alpha letters, yellow right-shifted functions, a dark green
# ALPHA key, a teal left shift and an orange right shift. The light aqua insert
# around the glass carries the nameplate, the marker and the emblem in the dark
# printing ink, as in the photograph.
THEMES = {
    '50g': {
        'white': '#fcfaf4', 'shifted': '#ff9a60', 'alpha': '#fff16b', 'dark': '#262526', 'primary': 'white',
        'plate': '#37373a', 'floor': '#343437', 'bezel': '#222225', 'plate_edge': '#161517',
        'bezel_edge': '#131315', 'shell': '#302e30', 'shell_light': '#444244',
        'socket': '#19191c', 'pad_socket': '#151416', 'pad_dish': '#979699 #faf9f5',
        'pad_arrow': ('#58595c', '#faf8f2'), 'menu': ('#7f7e87', '#a4a2aa', '#bebbc3'),
        'menu_body': ('#74737a', '#48474f'), 'function': ('#51565d', '#42464c', '#8b8e93'),
        'alpha_key': ('#efc75c', '#9a7939', '#ffe490'), 'left_shift': ('#f4f3f0', '#bcbabb', '#ffffff'),
        'right_shift': ('#ee8d62', '#af553c', '#ffbd91'), 'numeric': ('#303034', '#222226', '#626165'),
        'alpha_primary': 'dark', 'wall_light': '#838286', 'wall_dark': '#222226', 'cancel': '#94c8f4',
        'nameplate': 'white', 'marker': '#c6c6c9', 'emblem': ('#121215 #535355', '#252527', '#f3f0ed #a6a5a7', '#f5f3f1', '#77777a', '#262628'),
        'pad_ring': '#767477'},
    '50g Blue': {
        'white': '#fcfaf4', 'shifted': '#fff16b', 'alpha': '#1e6e4b', 'dark': '#292318', 'primary': 'dark',
        'plate': '#115480', 'floor': '#104f79', 'bezel': '#b9ded5', 'plate_edge': '#072133',
        'bezel_edge': '#004167', 'shell': '#04638b', 'shell_light': '#0379aa',
        'socket': '#0b3e64', 'pad_socket': '#093454', 'pad_dish': '#ccc1b5 #f5e8d9',
        'pad_arrow': ('#fffaf3', '#22333d'), 'menu': ('#f5ebe1', '#fff4ea', '#ffffff'),
        'menu_body': ('#e0d7ce', '#8b8580'), 'function': ('#f8eee6', '#c7bfb8', '#fff5ed'),
        'alpha_key': ('#203d34', '#152721', '#234137'), 'left_shift': ('#b1dada', '#88a8a8', '#ffffff'),
        'right_shift': ('#ffbe60', '#bc8c46', '#ffd991'), 'numeric': ('#f9f2eb', '#c8c1bc', '#fff8f1'),
        'alpha_primary': 'white', 'wall_light': '#5da0cc', 'wall_dark': '#0a344f', 'cancel': '#94c8f4',
        'nameplate': 'dark', 'marker': 'dark', 'emblem': ('#add0c8 #a9c6be', '#a9c6be', '#ede7d3 #fffcea', '#fffcea', '#9b9788', 'dark'),
        'pad_ring': '#1c628f'},
}
silver_plate = args.model in ('49g+', '48gII')
is_48gii = args.model == '48gII'
# The Blue variant repeats the contours and wiring of the 50g.
blue = args.model == '50g Blue'
geometry = '50g' if blue else args.model
stem = {'50g': 'real50g', '50g Blue': 'real50gblue', '49g+': 'real49gp', '48gII': 'real48gii'}[args.model]
photo, prefix = stem + ('-l' if is_48gii else '-xxxl'), stem + '-adaptive'
skin = layout.stage() / photo
skin.mkdir(exist_ok=True)
theme = THEMES['50g' if silver_plate else args.model]
# Keyboard geometry, legend masks and annunciator outlines share the 50g master.
src = (args.source / 'real50g-xxxl.kml').read_text(encoding='cp1252')
pixels = np.asarray(Image.open(args.source / 'real50g-xxxl.png').convert('RGB'), dtype=int)
f = KeyboardFace()
add, rect = f.add, f.rect
sheen = ' texture sheen 14 2 4201'
grain = ' texture grain 12 4 5917 adaptive'
# The 48gII has the same keyboard tooling as the 49g+, with different inks.
glass_rgb = (168, 192, 176)
alpha_ink = '#35584a' if is_48gii else theme['alpha']
add(f'''face 1
size 1102 2330
aspect free
background #7f7f7f
color white {theme['white']}
color orange {theme['shifted']}
color yellow {alpha_ink}
color dark {theme['dark']}
color lcd #{bytes(glass_rgb).hex()}''')


def font_filename(weight, plain_jost):
    if plain_jost:
        return f'{prefix}-{weight}.ttf'
    return f'BezelSans-{weight.title()}.ttf'


fonts = {}
for weight, value in [('regular', 400), ('medium', 525), ('bold', 650)]:
    font = instantiateVariableFont(TTFont(args.jost / 'Jost.ttf', recalcTimestamp=False),
                                   {'wght': value}, inplace=True)
    # Resolve the upstream ss01 substitution before dropping layout tables.
    gsub = font['GSUB'].table
    feature = next(r.Feature for r in gsub.FeatureList.FeatureRecord if r.FeatureTag == 'ss01')
    lookup = gsub.LookupList.Lookup[feature.LookupListIndex[0]]
    single_a = lookup.SubTable[0].mapping[font.getBestCmap()[ord('a')]]
    for table in font['cmap'].tables:
        if table.isUnicode():
            table.cmap[ord('a')] = single_a
    options = subset.Options()
    options.layout_features = []
    options.drop_tables += ['GSUB', 'GPOS', 'GDEF', 'STAT']
    options.name_IDs = ['*']
    sub = subset.Subsetter(options=options)
    sub.populate(text=''.join(map(chr, range(32, 127))) + 'π∑∂∫×÷−≠∞√²•')
    sub.subset(font)
    if not args.plain_jost:
        revise_outlines(font, weight)
    family = 'Jost' if args.plain_jost else 'Bezel Sans'
    # Static subsets need no upstream variation PostScript prefix.
    font['name'].removeNames(nameID=25)
    style = weight.title()
    for name_id, name in [(1, family), (2, style), (3, family + ' ' + style + ' 3.710'),
                          (4, family + ' ' + style), (6, family.replace(' ', '') + '-' + style),
                          (16, family), (17, style)]:
        font['name'].removeNames(nameID=name_id)
        font['name'].setName(name, name_id, 3, 1, 0x409)
    fonts[weight] = font
    add(f'font {weight} "{font_filename(weight, args.plain_jost)}"')
shutil.copyfile(args.jost / 'OFL.txt', skin / 'OFL-Jost.txt')

# Fit the Jost ink box, including ascenders, descenders and sidebearings.
def label(message, box, color, weight='medium', when='', *, cap_height=None, width_scale=1):
    x, y, w, h = box
    font = fonts[weight]
    left = bottom = float('inf')
    right = top = -left
    pen = 0
    for char in message:
        glyph, (advance, bearing) = outline(font, char)
        if glyph.numberOfContours:
            left = min(left, pen + bearing)
            right = max(right, pen + bearing + glyph.xMax - glyph.xMin)
            bottom, top = min(bottom, glyph.yMin), max(top, glyph.yMax)
        pen += advance
    sx, sy = w / (right-left), h / (top-bottom)
    cap = outline(font, 'H')[0].yMax
    if cap_height is not None:
        sy = cap_height / cap
        sx = sy * width_scale
        # Keep the centre measured from the photo, with common type metrics.
        x += (w - (right-left)*sx) / 2
        y += (h - (top-bottom)*sy) / 2
        w, h = (right-left)*sx, (top-bottom)*sy
    style = '' if weight == 'regular' else weight
    px, em = x-left*sx, sx*font["head"].unitsPerEm
    if message == 'ON':
        # One size on every faceplate, larger than the photographed ink, on the same
        # centre and line.
        px, em = x+w/2 - 32.888, 41.795
    add(f'{when}text {px:.3f} {y+(top-cap/2)*sy:.3f} '
        f'{em:.3f} {color} left {style} '
        f'yscale {sy/sx:.5f} uniform {x+w/2:g} {y+h/2:g} "{message}"')


def shape(path, paint, transform=Transform(), when=''):
    draw_path(f, path, transform, paint, None, when)


# Plate and well share their base coat, including behind the Compact crop.
plate_color, floor = ('#c8c5b9','#ceccbe') if silver_plate else (theme['plate'], theme['floor'])
if is_48gii:
    plate_color = '#dfdcda'
plate_paint = plate_color + sheen
bezel_paint = '#c6bcb8 texture sheen 32 1 1387' if silver_plate else theme['bezel']
if is_48gii:
    bezel_paint = '#87888e texture sheen 12 1 1387'

# A gently tapered shell, turned bottom corners and a bowed top/bottom edge.
shell = ('M 85 20 Q 546 -17 1018 20 Q 1080 26 1089 98 '
         'Q 1121 1158 1040 2166 Q 1033 2286 926 2304 '
         'Q 548 2356 170 2304 Q 58 2284 47 2166 Q -23 1225 14 98 Q 16 35 85 20 Z')
plate = ('M 104 53 Q 548 11 997 53 Q 1032 56 1038 93 '
         'Q 1049 520 1019 843 Q 1009 965 1032 1090 '
         'Q 1083 1535 1014 2160 Q 1007 2266 911 2282 '
         'Q 548 2324 184 2282 Q 88 2266 80 2160 '
         'Q 17 1560 65 1100 Q 82 956 71 847 Q 43 505 52 99 Q 52 61 104 53 Z')
# Compact supplies a straight keyboard surface behind the full-only moulding.
# The grey canvas restores the Full background outside the tapered shell.
rect(72,199,958,2036,'fill ' + plate_paint)
bezel_bottom = 727 if is_48gii else 762
rect(72,199,958,bezel_bottom-199,'fill ' + bezel_paint)
add('compact-group moulding')
rect(0,0,1102,2330,'fill #7f7f7f')
shape(shell, ('#514c4b' if is_48gii else theme['shell']) + grain)
shape(shell, ('#635e5b' if is_48gii else theme['shell_light']) + grain, Transform().translate(550,1165).scale(.984,.994).translate(-550,-1165))
plate_edge = '#b4ac9b' if silver_plate else theme['plate_edge']
shape(plate, '#c7c4c2' if is_48gii else plate_edge)
shape(plate, plate_paint, Transform().translate(548,1150).scale(.988,.995).translate(-548,-1150))

# The 50g glass is almost flush with its broad matte insert. A shallow lip
# replaces the taller wall between the 48-series panel and screen.
matte = ('M 102 75 Q 549 49 985 75 Q 1015 76 1016 105 Q 1022 478 992 790 '
         'Q 990 818 968 820 Q 546 861 119 821 Q 96 820 93 797 '
         'Q 65 491 74 105 Q 75 79 102 75 Z')
bezel_edge = '#899088' if silver_plate else theme['bezel_edge']
shape(matte, '#68696d' if is_48gii else bezel_edge)
shape(matte, bezel_paint, Transform().translate(545,447).scale(.989,.989).translate(-545,-447))
add('compact-group none')
# Centre the 48gII lip on its 786-wide matrix and give the bottom
# the same (839 - 786) / 2 clearance as either side.
glass_left, glass_top, glass_height = (125.5, 241, 464.5) if is_48gii else (127, 205, 555)
rect(glass_left,glass_top,839,glass_height,'gradient #111215 #636063 horizontal',24)
# Offset nested contours follow the rounded glass even at the corners.
# The shadow fades fastest at the bottom and reaches clear glass before
# the active dot matrix. Both layouts paint this same recess.
def glass(shade):
    return '#' + ''.join(f'{round(channel * (1 - shade)):02x}' for channel in glass_rgb)


for inset in range(13):
    remaining = (1 - inset/12)**2
    side, bottom = inset*.8, inset*.45
    rect(glass_left+4+side,glass_top+4+inset,831-2*side,glass_height-7-inset-bottom,
         f'gradient {glass(.38*remaining)} {glass(.24*remaining)}',20-side)
add('compact-group nameplate')
with f.artwork(74,148,'model'):
    if silver_plate:
        ink = '#353238' if is_48gii else '#382d31'
        label('hp', (129,95,48,48), ink, 'bold')
        label(args.model, (198,97,103,46), ink, 'regular')
        label('graphing calculator', (129,142,383,49), ink, 'regular')
    else:
        label('HP 50g',(131,108,148,46),theme['nameplate'],'regular')
        label('Graphing Calculator',(131,153,399,48),theme['nameplate'],'regular')
with f.artwork(545,89,'alignment'):
    shape('M 521 98 L 532 78 L 544 98 Z','#393035' if silver_plate else theme['marker'])
# The first four paths in the 1979 master are the complete HP emblem.
svg = ElementTree.parse(args.pioneer / 'hp-logo-1979-wordmark.svg').getroot()
emblem_frame, emblem_recess, emblem_plate, emblem_light, emblem_shade, emblem_ink = theme['emblem']
with f.artwork(1017,138,'emblem'):
    rect(812,86,155,98,'gradient #655f5a #aaa9a2' if silver_plate else 'gradient ' + emblem_frame,11)
    rect(814,88,151,94,'fill #403e3d' if silver_plate else 'fill ' + emblem_recess,9)
    if silver_plate:
        rect(816,90,147,90,'gradient #f0f0ef #9c9ea3' + sheen,9)
        # Join the inward-facing curves of the master's two silver panels.
        # The hp contours wind the other way, exposing the metal underneath.
        transform = Transform().translate(816,90).scale(.64)
        right, left, h, p = (list(path) for path in islice(svg_paths(svg,transform),4))
        disc = RecordingPen()
        disc.moveTo(right[1][1][0])
        disc.value.extend(right[2:6])
        disc.value.extend(left[5:10])
        disc.closePath()
        disc.value.extend(h)
        disc.value.extend(p)
        shape(disc,'#faf9f5',Transform().translate(0,1))
        shape(disc,'#656776',Transform().translate(-1,-1))
        shape(disc, '#3d5592' + sheen)
    else:
        rect(816,90,147,90,'gradient ' + emblem_plate + ' horizontal' + sheen,9)
        # Three inverse silhouettes leave a fine light and shadow along the
        # edges, including the letters inside the disc. Keep the recess visible.
        for dx, dy, paint in [(1,1,emblem_light),(-1,-1,emblem_shade),(0,0,emblem_ink)]:
            outer = [('M', [(825,89)]), ('Q', [(815,89),(815,99)]),
                     ('L', [(815,171)]), ('Q', [(815,181),(825,181)]),
                     ('L', [(954,181)]), ('Q', [(964,181),(964,171)]),
                     ('L', [(964,99)]), ('Q', [(964,89),(954,89)]),
                     ('L', [(825,89)])]
            transform = Transform().translate(816+dx,90+dy).scale(.64)
            for path in islice(svg_paths(svg,transform),4):
                outer.extend(({'moveTo':'M','lineTo':'L','curveTo':'C'}[op],points)
                             for op,points in path if op!='closePath')
            f.path(outer,paint)
add('compact-group none')
# Keep the same top and left registration of the annunciators and matrix
# within the lip. Menu and edge targets follow the last seven dot rows.
rows_lcd = 64 if is_48gii else 80
lcd_offset = glass_top - 205
add(f'display 152 {259+lcd_offset} 786 {rows_lcd*6} lcd #141410')
add(f'matrix 131 {rows_lcd}')

for code, block in read_blocks(src,'Annunciator'):
    x, y = coords(block,'Offset')
    w, h = coords(block,'Size')
    dx, dy = coords(block,'Down')
    mask = pixels[dy:dy+h,dx:dx+w,0] < 65
    if code in (1,2):
        drawing = shift_legend.outline(right=code==2)
    else:
        drawing = trace(mask, corner=1, tolerance=.35)
    bounds = BoundsPen(None)
    drawing.replay(bounds)
    x0,y0,x1,y1 = bounds.bounds
    iy,ix = np.nonzero(mask)
    scale = min((np.ptp(ix)+1)/(x1-x0),(np.ptp(iy)+1)/(y1-y0))
    font = fonts['regular']
    cap = outline(font,'H')[0].yMax
    char = chr(0xe120 + code)
    units = 32
    fit = (Transform().translate(units*(ix.max()+ix.min()+1)/2,
                                 cap/2 + units*(h-iy.max()-iy.min()-1)/2)
           .scale(units*scale,-units*scale).translate(-(x0+x1)/2,-(y0+y1)/2))
    pen = TTGlyphPen(None)
    drawing.replay(TransformPen(Cu2QuPen(pen,1),fit))
    glyph = pen.glyph()
    glyph.recalcBounds(font['glyf'])
    set_glyph(font,char,glyph,(w*units,glyph.xMin))
    add(f'annunciator {code} {x} {y+lcd_offset} {w} {h} {font["head"].unitsPerEm/units:g} "{char}"')

size_annunciators(fonts['regular'])
for weight, font in fonts.items():
    font.recalcTimestamp = False
    font.save(skin / font_filename(weight, args.plain_jost))

# Only math variables come from the Voyager outlines in the finished SX.
donor = TTFont(skin.parent / 'real48sx-xxxl/real48sx-adaptive-heros-medium.ttf')
def variable(char, box, ink, when):
    x,y,w,h = box
    fit_glyph(f,donor,{'x':'\ue118','y':'\ue131'}[char],x+w/2,y+h/2,w,h,ink,when)


def italic(char, box, ink, weight):
    # Shear the actual Jost outline first, then fit its inclined ink box.
    glyphs = fonts[weight].getGlyphSet()
    drawing = RecordingPen()
    glyphs[fonts[weight].getBestCmap()[ord(char)]].draw(
        TransformPen(drawing, Transform(1, 0, .25, 1, 0, 0)))
    bounds = BoundsPen(None)
    drawing.replay(bounds)
    left, bottom, right, top = bounds.bounds
    x, y, w, h = box
    shape(drawing, ink, Transform().translate(x,y+h).scale(w/(right-left),-h/(top-bottom))
          .translate(-left,-bottom))


def math_label(message, box, ink, weight, when=''):
    x,y,w,h = box
    def part(a,b,c,d):
        return x+a*w,y+b*h,c*w,d*h
    if message == 'Y^X':
        label('Y',part(0,.24,.65,.76),ink,weight,when)
        label('X',part(.62,0,.38,.44),ink,weight,when)
    elif '^' in message:
        base, exponent = message.split('^')
        lower, upper = part(0,.28,.55,.72), part(.61,0,.39,.49)
        for char, target in [(base,lower),(exponent,upper)]:
            if char in ('x', 'y'):
                variable(char,target,ink,when)
            elif char == 'e':
                italic(char,target,ink,weight)
            else:
                label(char,target,ink,weight,when)
    elif message in ('√X','x√y'):
        radical = part(.10 if message=='x√y' else 0,.03,.90 if message=='x√y' else 1,.97)
        shape('M 0 55 L 15 48 L 27 75 L 42 0 L 100 0 L 100 8 L 49 8 '
              'L 30 100 L 12 59 L 2 64 Z', ink,
              Transform().translate(*radical[:2]).scale(radical[2]/100,radical[3]/100),when)
        if message=='√X':
            label('X',part(.49,.20,.42,.74),ink,weight,when)
        else:
            variable('y',part(.49,.29,.45,.65),ink,when)
            variable('x',part(0,0,.26,.34),ink,when)
    elif message == '1/X':
        label('1',part(0,.07,.18,.86),ink,weight,when)
        label('/',part(.26,0,.34,1),ink,weight,when)
        label('X',part(.63,.07,.37,.86),ink,weight,when)
    elif message == '+/−':
        # The photographed plus is 22 by 22 in a 64-wide mark. Fitting
        # the whole string distorts its two arms because the slash is taller.
        for char, dx, width, height in [('+',11,22,22),('/',32,15,28),('−',52,22,5)]:
            fit_glyph(f,fonts[weight],char,x+dx,y+h/2,width,height,ink,when)
    elif message == '÷':
        rect(x,y+h/2-3,w,6,'fill '+ink,3,when)
        for dy in (0,h-8):
            add(f'{when}ellipse {x+w/2-4} {y+dy} 8 8 fill {ink}')
    elif message == "'":
        shape('M 1 0 L 5 0 Q 6 0 6 1 L 5.4 15 L .6 15 L 0 1 Q 0 0 1 0 Z',
              ink,Transform().translate(x,y),when)
    elif message in ('×','−','+','•'):
        fit_glyph(f,fonts[weight],message,x+w/2,y+h/2,w,h,ink,when)
    else:
        label(message,box,ink,weight,when)


# Width, height and clearance follow the shifted ink on each keyboard.
def comparison(symbol, cx, cy, ink):
    width, height, gap, rule = {
        '50g': (16,19,3,4), '49g+': (15,18,3,3), '48gII': (16,17,3,3)
    }[geometry]
    char = '<' if symbol == '≤' else '>'
    font = fonts['medium']
    glyph = outline(font,char)[0]
    x = cx - width/2
    y = cy - (height+gap+rule)/2
    # The printed comparison glyphs have a single straight-sided contour.
    # Use the same integer font coordinates as the shipped TrueType subset.
    coords = glyph.getCoordinates(font['glyf'])[0]
    points = [(x + (otRound(px)-glyph.xMin)*width/(glyph.xMax-glyph.xMin),
               y + (glyph.yMax-otRound(py))*height/(glyph.yMax-glyph.yMin))
              for px,py in coords]
    f.polygon(ink,*points)

    # At each end copy the lower edge of the angle. Translating this
    # edge by the same gap at both ends keeps the rule exactly parallel.
    left, right = (max(py for px,py in points if px == edge) + gap
                   for edge in (x,x+width))
    f.polygon(ink,(x,left),(x+width,right),(x+width,right+rule),(x,left+rule))


# Horizontal extents separate adjacent inks on the crowded keyboard.
# Each row gives the bottom of the photo sample and the printed baseline.
# Separate these so slash overhang and perspective do not move letters.
rows = [
    (894,888,[(156,188,'Y='),(289,348,'WIN'),(422,510,'GRAPH'),(576,653,'2D/3D'),(719,801,'TBLSET'),(871,942,'TABLE')]),
    (1024,1020,[(102,154,'FILES'),(166,235,'BEGIN'),(241,338,'CUSTOM'),(352,402,'END'),(421,429,'i'),(507,513,'I')]),
    (1167,1163,[(100,166,'UPDIR'),(179,245,'COPY'),(269,311,'RCL'),(326,375,'CUT'),(399,455,'PREV'),(474,538,'PASTE')]),
    (1312,1307,[(112,170,'CMD'),(185,262,'UNDO'),(291,337,'PRG'),(357,437,'CHARS'),(459,535,'MTRW'),(558,620,'EQW'),(647,701,'MTH'),(738,784,'CAT'),(825,869,'DEL'),(889,960,'CLEAR')]),
    (1435,1429,[(120,154,'e^x'),(225,255,'LN'),(294,325,'x^2'),(391,432,'x√y'),(470,528,'ASIN'),(585,608,'∑'),(647,718,'ACOS'),(767,784,'∂'),(824,888,'ATAN'),(940,960,'∫')]),
    (1557,1553,[(122,165,'10^x'),(204,255,'LOG'),(294,320,'≠'),(406,432,'='),(470,490,'≤'),(591,609,'<'),(647,666,'≥'),(766,784,'>'),(824,871,'ABS'),(907,961,'ARG')]),
    (1679,1678,[(109,168,'USER'),(182,256,'ENTRY'),(276,334,'S.SLV'),(344,451,'NUM.SLV'),(465,553,'EXP&LN'),(561,613,'TRIG'),(632,739,'FINANCE'),(749,801,'TIME'),(825,852,'[ ]'),(931,962,'quotes')]),
    (1814,1812,[(294,358,'CALC'),(383,431,'ALG'),(440,553,'MATRICES'),(563,616,'STAT'),(626,741,'CONVERT'),(748,816,'UNITS'),(825,850,'( )'),(935,961,'−')]),
    (1953,1952,[(285,352,'ARITH'),(363,440,'CMPLX'),(470,516,'DEF'),(578,609,'LIB'),(648,677,'#'),(729,785,'BASE'),(825,852,'{ }'),(895,961,'≪≫')]),
    (2089,2087,[(114,187,'CONT'),(209,257,'OFF'),(293,339,'∞'),(386,431,'→'),(470,495,'::'),(564,609,'↵'),(648,674,'π'),(773,786,','),(818,873,'ANS'),(878,901,'→NUM-arrow'),(908,969,'NUM')])
]


def separation(x0,y0,x1,y1, ink):
    r,g,b = pixels[y0:y1,x0:x1].transpose(2,0,1)
    if ink=='orange':
        return (r>185)&(r-b>48)&(r-g>18)
    if ink=='dark':
        return (r<82)&(g<82)&(b<82)
    return (r>178)&(g>178)&(b>173)&(abs(r-b)<35)


def shift_word(message, cx, baseline, color, height):
    font = fonts['medium']
    sy = height / outline(font, 'H')[0].yMax
    sx = sy * .78 * 1.05
    # Position individual glyphs to tighten tracking only on shifted words.
    # All letters use the same stretch anchor at any window aspect ratio.
    pen = 0
    letters = []
    for char in message:
        glyph, (advance, bearing) = outline(font, char)
        letters.append((char, pen, pen+bearing, pen+bearing+glyph.xMax-glyph.xMin))
        pen += advance - 24
    centre = (min(g[2] for g in letters) + max(g[3] for g in letters)) / 2
    cy = baseline - height/2
    for char, pos, _, _ in letters:
        add(f'text {cx+(pos-centre)*sx:.3f} {cy:g} {sx*font["head"].unitsPerEm:.3f} '
            f'{color} left medium yscale {sy/sx:.5f} uniform {cx:g} {cy:g} "{char}"')


for y, baseline, entries in rows:
    for i,(left,right,message) in enumerate(entries):
        color = 'white' if y==894 or i%2==0 else 'orange'
        if message in ('→NUM-arrow','NUM'):
            color='orange'
        top = y-34 if y==2089 else y-40
        mask = separation(left,top,right+1,y,color)
        if silver_plate:
            left_ink, right_ink = ('#40485c', '#ad4048') if is_48gii else ('#3a536c', '#9c3f42')
            color = right_ink if color == 'orange' else left_ink
        iy,ix=np.nonzero(mask)
        box = (left+ix.min(),top+iy.min(),np.ptp(ix)+1,np.ptp(iy)+1)
        word = (any(c.isascii() and c.isalpha() for c in message)
                and message not in ('quotes','x√y','→NUM-arrow') and '^' not in message)
        height = 24 if y == 894 else 21
        cx = box[0] + box[2]/2
        cy = baseline-height/2 if word else box[1]+box[3]/2
        with f.artwork(cx,cy):
            if message in ('≪≫', '↵', '→', '→NUM-arrow'):
                x, y0, w, h = box
                symbol = '→' if message == '→NUM-arrow' else message
                program_symbols.draw(f, symbol, (x, y0, x+w, y0+h), color)
            elif message == 'quotes':
                # Two double quotes. Each upright stroke narrows to its foot.
                for offset in (0,6,17,23):
                    shape('M 0 2 Q 0 0 2.5 0 Q 5 0 5 2 L 3.6 11 Q 2.5 12 1.4 11 Z',
                          color,Transform().translate(box[0]+offset,box[1]))
            elif message == '∑':
                x,y0,w,h = box
                fit_glyph(f,donor,'Σ',x+w/2,y0+h/2,w,h,color)
            elif message == ',':
                # A round bulb flows into a short, curved descender.
                shape('M 5 0 C 8 0 10 2.2 10 5 C 10 10 7 14 2 17 '
                      'L 1 15.5 Q 5.5 11 5.5 10 C 2.5 10.5 0 8.1 0 5 '
                      'C 0 2.2 2.2 0 5 0 Z',color,Transform().translate(box[0],box[1]))
            elif message == '∫':
                italic(message,(box[0]+box[2]/2-9,box[1],18,box[3]),color,'medium')
            elif message == '≠':
                label(message,box,color,'regular')
            elif message in ('≤','≥'):
                comparison(message,cx,cy,color)
            elif message == 'π':
                draw_path(f,trace(mask),Transform().translate(left,top),color,None)
            elif word:
                shift_word(message,cx,baseline,color,height)
            else:
                math_label(message,box,color,'medium')

# Direction-pad carrier with concave bridges between the four round buttons.
# The four sockets and their dishes use the same centres as the photo.
pad_centres = {110:(872,1136),111:(764,1218),112:(655,1135),113:(761,1055)}
# Clockwise quadratic segments, starting at the crown. The four extrema
# split the outline into lit and shaded halves for either light direction.
# The photographed shoulder turns close to each socket. Its bridge sits
# farther inboard than the crown, where the button covers the inner slope.
crown = (761,1009)
well = [
    ((799,1009),(805,1047)), ((812,1091),(859,1094)), ((919,1097),(919,1136)),
    ((919,1179),(862,1183)), ((811,1186),(804,1230)), ((798,1264),(764,1264)),
    ((726,1264),(720,1228)), ((713,1185),(663,1181)), ((601,1178),(601,1138)),
    ((601,1093),(657,1091)), ((708,1088),(712,1047)), ((718,1009),crown),
]
outline_path = RecordingPen()
outline_path.moveTo(crown)
for control, end in well:
    outline_path.qCurveTo(control, end)
outline_path.closePath()


def mix(first, last, t):
    channels = zip(bytes.fromhex(first[1:]), bytes.fromhex(last[1:]))
    return '#' + bytes(round(a + (b-a)*t) for a,b in channels).hex()


def well_paint(colour):
    return (tint_49gp_well(colour,plate_color) if is_48gii else colour) + sheen


well_base = '#c8c5b9' if silver_plate else plate_color
for step in range(9):
    t = step / 8
    scale = 1 - 2*t
    inset = Transform().translate(760,1136).scale(1+.045*scale,1+.055*scale)
    shape(outline_path, well_paint(mix(well_base, floor, t*t*(3-2*t))), inset.translate(-760,-1136))

# Sample the curved wall along its normal. Each band is one light level of
# the same 24-pixel wall, attenuated at grazing incidence.
def reflection(start, light, colour):
    positions, normals = [], []
    point = np.array(well[start-1][1])
    for control,end in (well + well)[start:start+6]:
        control, end = np.array(control), np.array(end)
        t = np.linspace(0,1,17)[:,None]
        positions.extend((1-t)**2*point + 2*t*(1-t)*control + t**2*end)
        tangent = (1-t)*(control-point) + t*(end-control)
        normals.extend(tangent[:,[1,0]] * [1,-1] / np.linalg.norm(tangent,axis=1)[:,None])
        point = end
    centres = np.array(positions)
    normals = np.array(normals)
    incidence = np.maximum(normals @ light, 0)
    midtone = mix(well_base,floor,.5)
    for level in range(1,17):
        intensity = (level-.5)/16
        active = incidence > intensity
        # Retain one vertex at each end of a lit arc so it closes on the
        # centreline. Separate arcs where the wall turns away from the light.
        boundaries = np.flatnonzero(np.diff(active, prepend=False, append=False))
        for first,stop in boundaries.reshape(-1,2):
            arc = slice(max(0,first-1), min(len(centres),stop+1))
            # The bands narrow towards a grazing angle on the curved wall.
            strength = np.maximum(incidence[arc], intensity)
            first_level = .5/16
            half_span = 12 * np.arccos(2*first_level/strength-1) / np.pi
            ratio = (intensity-first_level) / np.maximum(strength-first_level, 1e-9)
            # In a nominal 24 px wall the light changes sharply at the lip,
            # peaks four pixels in and eases towards the floor over twenty.
            outer = half_span * (1 - np.maximum(0, (ratio-.40)/.60)/3)
            inner = half_span * (-1 + 5/3 * np.arccos(1-2*ratio)/np.pi)
            edges = np.concatenate((centres[arc]+normals[arc]*outer[:,None],
                                    (centres[arc]+normals[arc]*inner[:,None])[::-1]))
            band = RecordingPen()
            band.moveTo(edges[0])
            for vertex in edges[1:]:
                band.lineTo(vertex)
            band.closePath()
            shape(band, well_paint(mix(midtone,colour,level/16)))


if silver_plate:
    reflection(9, (0,-1), '#50483b')  # upper wall
    reflection(3, (0,1), '#f3f4e9')   # lower wall
else:
    reflection(6, (-1,0), theme['wall_light'])  # left wall
    reflection(0, (1,0), theme['wall_dark'])    # right wall

primary = {**dict(zip(range(11,17),['F1','F2','F3','F4','F5','F6'])),
           21:'APPS',22:'MODE',23:'TOOL',31:'VAR',32:'STO',33:'NXT',
           41:'HIST',42:'EVAL',43:"'",44:'SYMB',45:'back',51:'Y^X',52:'√X',
           53:'SIN',54:'COS',55:'TAN',61:'EEX',62:'+/−',63:'X',64:'1/X',65:'÷',
           71:'ALPHA',72:'7',73:'8',74:'9',75:'×',81:'shift',82:'4',83:'5',
           84:'6',85:'−',91:'shift',92:'1',93:'2',94:'3',95:'+',
           101:'ON',102:'0',103:'•',104:'SPC',105:'ENTER'}
alpha = dict(zip([*range(11,17),21,22,23,31,32,33,*range(41,45),*range(51,56),
                  *range(61,66)], 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'))

def cap(x,y,w,h,paint,when=''):
    # The lower corners rise three units from r9. The centre of the quadratic stays
    # at (91 + 108) / 2 = 99.5, preserving the height of every layer.
    shape('M 12 0 L 88 0 Q 100 0 100 14 L 100 79 Q 100 88 93 91 '
          'Q 51 108 8 91 Q 0 89 0 78 L 0 14 Q 0 0 12 0 Z',
          paint,Transform().translate(x,y).scale(w/100,h/100),when)

for code,block in read_blocks(src,'Button'):
    x,y = coords(block,'Offset')
    w,h = coords(block,'Size')
    if 11 <= code <= 16:
        w = 115
    travel = 5 if code in pad_centres else -5
    cover = f' cover {x-5} {y-25} {w+10} {h+50} travel {travel}' if code<121 else ''
    if code >= 121:
        y += lcd_offset - (80 - rows_lcd)*6
    if code in (127,128):
        add(f'compact-group edge{code}')
    add(f'key {code} {x} {y} {w} {h}{cover}')
    if code in (127,128):
        add('compact-group none')
    if code>=121:
        continue
    cx,cy = x+w/2,y+h/2
    if code in pad_centres:
        # KML boxes touch corner-to-corner. Centre each dish on its photo disk.
        dx,dy = pad_centres[code]
        radius = 45
        socket = theme['pad_socket']
        dish = theme['pad_dish']
        f.add(f'ellipse {dx-radius-5} {dy-radius-5} 100 100 gradient {theme["pad_ring"]} {socket}')
        for state in (0,1):
            when = f'when key {code} {state} '
            for rad,paint in [(46,'fill '+socket),(42,'gradient '+dish+' horizontal texture sheen 30 1 7031')]:
                add(f'{when}ellipse {dx-rad} {dy-rad} {2*rad} {2*rad} {paint}')
            with f.artwork(dx,dy,'direction'):
                transform=Transform().translate(dx,dy).rotate({110:0,111:1,112:2,113:3}[code]*np.pi/2)
                shape('M -17 -18 L 17 0 L -17 18 Z',theme['pad_arrow'][0],transform,when)
                shape('M -15 -15 L 14 0 L -15 15 Z',theme['pad_arrow'][1],transform,when)
        continue
    # Shorten the four lower rows symmetrically inside their KML hit areas.
    if code >= 71:
        y += 4
        h -= 8
    message = primary[code]
    socket = theme['socket']
    if code<20:
        # Center each identical menu cap and socket inside its hit area.
        fx, fy, fw, fh = x + 10, y + 12, 95, 53
        rect(fx-6,fy-7,fw+12,fh+14,'fill '+socket,13)
    else:
        cap(x+2,y+2,w-4,h-1,socket)
    # The lower caps' dark three-pixel rim reads as part of the socket.
    # Drop the brighter medium rims by that amount for the same visible
    # gap above the key, including during the five-pixel press travel.
    seat = 3 if 20 < code < 70 else 0
    y += seat
    cy += seat
    function_base, function_edge = theme['menu_body']
    primary_ink = theme['primary']
    function_ink = 'dark'
    alpha_primary = theme['alpha_primary']
    if is_48gii:
        if code < 20:
            surface, rim, shine = '#c2c9d7', '#969daa', '#dce1ec'
            function_base, function_edge = '#b6bdcb', '#7e8592'
            function_ink = '#34405e'
        elif code < 65:
            surface, rim, shine = '#d6d5d8', '#a7a4a8', '#efedf0'
            primary_ink = '#302e35'
        else:
            surface, rim, shine = {
                71: ('#35584a', '#233e33', '#698575'),
                81: ('#45546e', '#333e53', '#718199'),
                91: ('#cd272d', '#a41c24', '#e55a5c'),
            }.get(code, ('#2e2928', '#211e1d', '#534d4b'))
            alpha_primary = 'white'
    elif code<20:
        surface, rim, shine = theme['menu']
    elif code<70 and code!=65:
        surface, rim, shine = theme['function']
    else:
        surface,rim,shine = {
            71:theme['alpha_key'],81:(('#036885','#045468','#3794ab') if silver_plate else theme['left_shift']),
            91:(('#a02736','#760c1d','#d05a65') if silver_plate else theme['right_shift'])
        }.get(code,theme['numeric'])
    for state in (0,1):
        when = f'when key {code} {state} '
        if code<20:
            # Keep the measured outer bounds in both states. The exposed
            # lower edge narrows as the cap travels into the socket.
            edge = 3 if state else 6
            rect(fx,fy,fw,fh,'gradient '+rim+' '+function_edge,10,when)
            rect(fx+2,fy+2,fw-4,fh-edge-2,'gradient '+surface+' '+function_base,8,when)
            rect(fx+9,fy+2,fw-18,3,'gradient '+shine+' '+surface,1.5,when)
        else:
            cap(x+8,y+7,w-16,h-14,rim,when)
            cap(x+10,y+10,w-21,h-21,surface,when)
            rect(x+18,y+10,w-37,4,f'gradient {shine} {surface}',2,when)
        with f.artwork(cx,cy,'primary'):
            if code in alpha:
                if code<20:
                    ax, ay = fx+fw*.73, fy+fh/2
                elif code<40:
                    ax, ay = cx, cy+(15 if code==31 else 18)  # J descends below the baseline
                else:
                    ax, ay = x+w-28, cy+1
                # Register the ink center and keep the font's natural proportions.
                if alpha[code] == 'W':
                    ax -= 4  # clear the rounded right edge of the cap
                label(alpha[code],(ax,ay,0,0),'yellow','bold',when,cap_height=24)
            if message == 'shift':
                # One smooth solid mark, reflected for orange shift. The 50g
                # uses a pointed wedge, a level shoulder and a squared stem.
                transform = Transform().translate(cx-3,cy-2).scale(-1 if code==91 else 1,1)
                shift_arrow = ('#c3d0e8' if code == 81 else '#e2d2e4') if silver_plate else 'dark'
                if is_48gii:
                    shift_arrow = 'white'
                shape('M -28 -7 L 1 -17 Q 2 -17.4 2 -16 L 2 -11 L 24 -11 '
                      'Q 27 -11 27 -8 L 27 20 L 22 20 L 22 -4 L 2 -4 '
                      'L 2 2 Q 2 3 1 2.6 L -28 -6.5 Z',
                      shift_arrow,transform,when)
            elif message == 'back':
                width, height = {'50g': (57,35), '49g+': (57,34), '48gII': (58,32)}[geometry]
                # One seven-sided arrow, centred on the measured key legend.
                transform = Transform().translate(cx+3-width/2,cy-1.5-height/2).scale(width,height)
                shape('M 0 .5 L .38 0 L .38 .25 L 1 .25 L 1 .75 L .38 .75 L .38 1',
                      primary_ink,transform,when)
            else:
                if code<20:
                    label(message,(fx+fw*.315,fy+fh/2,0,0),function_ink,'bold',when,
                          cap_height=26,width_scale=.83)
                    continue
                elif code<40:
                    box=(cx-(9 if code==32 else 0),y+(25 if code==31 else 30),0,0)
                    label(message,box,primary_ink,'bold',when,cap_height=24 if code==22 else 26,width_scale=.76)
                    if code==32:
                        shape('M 0 0 L 16 10 L 0 21 Z',primary_ink,Transform().translate(x+w-32,y+18),when)
                    continue
                elif message in ('SIN','COS','TAN','EEX','SPC','ENTER'):
                    centre = x+62 if code<70 else cx
                    label(message,(centre,cy,0,0),primary_ink,'bold',when,cap_height=28,width_scale=.80)
                    continue
                elif code<70:
                    width={'HIST':64,'EVAL':69,"'":5,'SYMB':75,'Y^X':34,'√X':52,
                           '+/−':64,'X':21,'1/X':59,'÷':37}[message]
                    height = {"'":15,'Y^X':35,'√X':36,'1/X':32,'÷':30}.get(message,27)
                    centre = cx if message=='÷' else x+62
                    if message == '+/−':
                        centre -= 11  # Match the clear strip between EEX and V.
                    box=(centre-width/2,cy-height/2,width,height)
                else:
                    width={'ALPHA':100,'ON':52,'1':14,
                           '×':36,'−':38,'+':36,'•':15}.get(message,30)
                    height={'ALPHA':26,'ON':29,'−':7,'•':15,'+':35,'×':34}.get(message,41)
                    box=(cx-width/2,cy-height/2,width,height)
                math_label(message,box,alpha_primary if code==71 else primary_ink,'bold',when)

with f.artwork(182,2210):
    cancel = '#362927' if silver_plate else theme['cancel']
    label('CANCEL',(130,2199,102,23),'#4d4847' if is_48gii else cancel,'medium')
crop_top = 220 if is_48gii else 199
add(f'compact 72 {crop_top} 958 {2235-crop_top}')
add('compact-move edge127 44 0')
add('compact-move edge128 -36 0')
add('compact-hide nameplate')
add('compact-hide moulding')
band_end = 846 if is_48gii else 838
add(f'compact-collapse y {bezel_bottom} {band_end-bezel_bottom}')
(skin / f'{prefix}.face').write_text('\n'.join(f.lines)+'\n',encoding='utf-8')
for name in ('50g.ico' if blue else stem.removeprefix('real') + '.ico', 'keyb4950.kmi'):
    shutil.copyfile(args.emulator_assets/name, skin/name)
if is_48gii:
    write_photo_script(args.emulator_assets, skin, 'real48gii-l', args.model, 'Large Full',
                       "Eric's Real HP 48gII, Photo")
    # Use the stock Model 2 global and the 49g+ key order and actions.
    stock = (args.emulator_assets / 'real48gii-l.kml').read_text(encoding='cp1252')
    wiring = (args.source / 'real49gp-xxxl.kml').read_text(encoding='cp1252')
    global_block = stock[:stock.index('Background')].replace('This Real 48gII', 'This Real HP 48gII')
    lcd = stock[stock.index('Lcd\n'):stock.index('Annunciator 1\n')]
    buttons = wiring[wiring.index('Button '):]

    write_adaptive_scripts(skin, prefix, global_block + lcd + buttons, args.model)
elif blue:
    # The Blue variant ships without a photograph: the 50g wiring under the
    # 50g contours, in the Blue theme.
    write_adaptive_scripts(skin, prefix, src, args.model, name='50g Blue')
else:
    photo_script = (args.source / (photo + '.kml')).read_text(encoding='cp1252')
    write_scripts(args.source,skin,photo,prefix,photo_script,args.model)
# Remove the previous variant's generated subsets after switching the face.
for weight in fonts:
    (skin / font_filename(weight, not args.plain_jost)).unlink(missing_ok=True)
layout.finish()
