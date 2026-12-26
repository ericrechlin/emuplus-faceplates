#!/usr/bin/env python3
"""Build the Model X faces from the pinned 49G photograph and KML."""
import argparse
from functools import partial
from hashlib import sha256
from math import ceil, floor
from pathlib import Path

import layout
import shutil
import sys
from xml.etree import ElementTree

import numpy as np
import pathops
from PIL import Image, ImageDraw, ImageFilter
from fontTools import subset
from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

parser = argparse.ArgumentParser(description=__doc__)
for directory in ('source', 'pioneer', 'jost', 'emulator_assets'):
    parser.add_argument(directory, type=Path)
parser.add_argument('ascender', type=Path, nargs='?',
                    help='external Ascender Uni W01 Regular, for the nameplate G outline; without it '
                         'the model name already in the portrait face is kept')
parser.add_argument('--adaptive-photo', type=Path, required=True,
                    help='the RealCalcs b797047b real49g-xxxl.png that the Adaptive faces are measured from')
args = parser.parse_args()
sys.path.insert(0, str(args.pioneer.resolve()))
from make_face import coords, read_blocks, svg_paths
from make_fonts import outline, set_glyph
from make_pioneer_dual_shift import draw_path
import program_symbols
from legends_49g import LIGHTER, lighten, read_masters
from annunciator_art import size_annunciators
from realcalcs import KeyboardFace, trace, write_scripts

photo, prefix = 'real49g-xxxl', 'real49g-adaptive'
skin = layout.stage() / photo
skin.mkdir(exist_ok=True)
masters = read_masters(skin.parent / 'real49gp-xxxl')
font_file = args.jost / 'Jost-Italic.ttf'
# The Photo entry ships the current RealCalcs photograph. The Adaptive faces keep
# the measurements, lighting and ink of the scan they were reviewed from.
for path, digest in [
    (args.source / (photo + '.png'), 'ac6831abf337ef5b5b576e5536f4c9c91cff40c5a36749c9d6534de948e72151'),
    (args.adaptive_photo, 'a9d57135ff420519d100b189a8818dda6df96a53eb6af47cd0511004b9dad787'),
    (args.source / (photo + '.kml'), '18e117d6f3be7c2f9766136f159ad8ab157c63a55dc5c746af670c2be7e34675'),
    (font_file, '15a6f7e3e11f9e8e338a583a6fe03e8f6b1d9ce877efa3fe579282b6c1cb15fe'),
]:
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Unexpected source bytes: {path}')
if args.ascender and sha256(args.ascender.read_bytes()).hexdigest() != 'f9d856926342eb8ea4b85bee48f62439c7d1d5a327755ac654fb070bf9c530ce':
    raise ValueError(f'Unexpected source bytes: {args.ascender}')

src = (args.source / (photo + '.kml')).read_text(encoding='cp1252')
sheet = Image.open(args.adaptive_photo).convert('RGB')
panel = sheet.crop((0, 0, 1478, 3192))
pixels = np.asarray(panel.filter(ImageFilter.MedianFilter(3)), dtype=np.int16)
buttons = {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
           for code, block in read_blocks(src, 'Button')}
f = KeyboardFace()
f.add('face 1\nsize 1478 3192\naspect free\nbackground #7f7f7f\ncolor lcd #a8c0b0')
metal = ' texture sheen 32 1 4919'
silver = '#acb6be texture sheen 30 1 4907'
white, blue, red = '#f9fbff', '#485b90', '#845d7b'


def shape(drawing, paint, transform=Identity, when='', anchor=None):
    draw_path(f, drawing, transform, paint, anchor, when)


def bbox(drawing):
    pen = BoundsPen(None)
    drawing.replay(pen)
    return pen.bounds


def smooth(mask, radius=.8):
    # Retain the annunciator sprite details at larger scales.
    bitmap = Image.fromarray(np.uint8(mask)*255)
    hi = bitmap.resize((bitmap.width*3, bitmap.height*3), Image.Resampling.BICUBIC)
    curve = trace(np.asarray(hi.filter(ImageFilter.GaussianBlur(3*radius))) > 127,
                  corner=1, tolerance=.45)
    result = RecordingPen()
    curve.replay(TransformPen(result, Identity.scale(1/3)))
    return result


def ink_box(bounds, tone):
    x, y, right, bottom = bounds
    r, g, b = pixels[y:bottom, x:right].transpose(2, 0, 1)
    if tone == white:
        mask = (np.minimum(np.minimum(r, g), b) > 215)
    elif tone == blue:
        mask = (g < 121) & (b-g > 34) & (g-r > 4)
    else:
        mask = (r-g > 15) & (b-g > 13) & (g < 133)
    # Registration only. Suppress isolated photo noise before measuring ink.
    bounds = Image.fromarray(mask).filter(ImageFilter.MedianFilter(3)).getbbox()
    if not bounds:
        raise ValueError(f'No ink in {x,y,right,bottom}')
    l,t,r,b = bounds
    return x+l,y+t,x+r,y+b


def fit_legend(word, box, color, when=''):
    curve = masters[word]
    inclined = RecordingPen()
    slant = 0 if word == '∫' else -.035 if word in ('+', '−', '×', '÷') else -.12
    curve.replay(TransformPen(inclined, Identity.skew(slant)))
    l,t,r,b = bbox(inclined)
    x,y,right,bottom = box
    transform = Identity.translate(x,y).scale((right-x)/(r-l),(bottom-y)/(b-t)).translate(-l,-t)
    if word in LIGHTER:
        inclined = lighten(inclined,transform,LIGHTER[word]*min(right-x,bottom-y))
        l,t,r,b = bbox(inclined)
        transform = Identity.translate(x,y).scale((right-x)/(r-l),(bottom-y)/(b-t)).translate(-l,-t)
    shape(inclined,color,transform,when,anchor=((x+right)/2,(y+bottom)/2))


fonts = {}
for weight, value in [('regular', 475), ('medium', 575), ('bold', 690)]:
    font = instantiateVariableFont(TTFont(font_file, recalcTimestamp=False), {'wght': value}, inplace=True)
    options = subset.Options()
    options.layout_features = []
    options.drop_tables += ['GSUB', 'GPOS', 'GDEF', 'STAT']
    options.name_IDs = ['*']
    sub = subset.Subsetter(options=options)
    sub.populate(text=" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789i=./&")
    sub.subset(font)
    family, style = 'Bezel Sans', weight.title() + ' Italic'
    for idx, name in [(1, family), (2, style), (3, family+' '+style+' 3.710'),
                      (4, family+' '+style), (6, 'BezelSans-'+style.replace(' ', '')),
                      (16, family), (17, style)]:
        font['name'].removeNames(nameID=idx)
        font['name'].setName(name, idx, 3, 1, 0x409)
    font['name'].removeNames(nameID=25)
    fonts[weight] = font
    f.add(f'font {weight} "BezelSans-{weight.title()}Italic.ttf"')


def install_glyph(font, char, curve, transform, advance):
    pen = TTGlyphPen(None)
    curve.replay(TransformPen(Cu2QuPen(pen, 1), transform))
    glyph = pen.glyph()
    glyph.recalcBounds(font['glyf'])
    set_glyph(font, char, glyph, (advance, glyph.xMin))


# Retain the complete O outline in Q. The short stroke leaves its lower
# right quadrant, dips below the baseline, then turns up at the terminal.
for font in fonts.values():
    bowl, tail = pathops.Path(), pathops.Path()
    glyphs = font.getGlyphSet()
    o_name = font.getBestCmap()[ord('O')]
    glyphs[o_name].draw(bowl.getPen())
    parse_path('M 381 62 Q 428 108 470 76 Q 560 -8 607 -34 '
               'Q 683 -75 751 27 L 766 -17 Q 693 -175 584 -148 '
               'Q 514 -132 438 -40 Z', tail.getPen())
    curve = RecordingPen()
    pathops.op(bowl, tail, pathops.PathOp.UNION).draw(curve)
    install_glyph(font, 'Q', curve, Identity, font['hmtx'][o_name][0])

    curve = RecordingPen()
    parse_path('M 8 0 H 16 L 8 54 H 0 Z', curve)
    original, (advance, bearing) = outline(font, '1')
    scale = (original.yMax-original.yMin)/54
    transform = Identity.translate(bearing, original.yMax).scale(scale, -scale)
    install_glyph(font, '\ue101', curve, transform, advance + round(16*scale) - (original.xMax-original.xMin))


def label(word, box, color, weight, when='', baseline=None, em=None, natural_width=False, primary_size=None):
    """Fit the static Jost ink, preserving the position of the photographed run."""
    font = fonts[weight]
    pen = RecordingPen()
    advance = 0
    glyphs = font.getGlyphSet()
    for ch in word:
        name = font.getBestCmap()[ord(ch)]
        glyphs[name].draw(TransformPen(pen, Identity.translate(advance, 0)))
        advance += font['hmtx'][name][0]
    l, b, r, t = bbox(pen)
    x0, y0, x1, y1 = box
    sx, sy = (x1-x0)/(r-l), (y1-y0)/(t-b)
    cx, cy = (x0+x1)/2, (y0+y1)/2
    units = font['head'].unitsPerEm
    cap = outline(font, 'H')[0].yMax
    if primary_size is not None:
        sx, sy = (dimension/units for dimension in primary_size)
        x0 = cx - (r-l)*sx/2
        y0 = cy - (t-b)*sy/2
    if baseline is not None:
        sy = em/units
        if natural_width:
            sx = sy
            x0 = cx - (r-l)*sx/2
        y0 = baseline-t*sy
        cy = baseline-cap*sy/2
    style = '' if weight == 'regular' else ' '+weight
    f.add(f'{when}text {x0-l*sx:.3f} {y0+(t-cap/2)*sy:.3f} '
          f'{sx*units:.3f} {color} left{style} '
          f'yscale {sy/sx:.6f} uniform {cx:.2f} {cy:.2f} "{word}"')


def compound_legend(word, when):
    # The 49g+ sign master draws the two bars of its plus first, then
    # the slash and minus. The reciprocal starts with the digit and slash.
    contours = []
    for op, points in masters[word].value:
        if op == 'moveTo':
            contours.append(RecordingPen())
        contours[-1].value.append((op, points))

    # Each placement gives the horizontal shear (dx/dy) and the final
    # portrait ink box. Work in donor coordinates before fitting bounds.
    if word == '1/X':
        parts = [(contours[:1], -.081, (919.6,2197.8,929.4,2226.3)),
                 (contours[1:2], .230, (932.5,2198.6,949.5,2241.6))]
    else:
        parts = [(contours[:2], 0, (420.6,2200.5,451.4,2231.2)),
                 (contours[2:3], .19, (451.3,2199.5,468.4,2243.1)),
                 (contours[3:], -.37, (466.3,2224.2,494.3,2232.6))]
    for strokes, shear, (x,y,right,bottom) in parts:
        curve = RecordingPen()
        for stroke in strokes:
            stroke.replay(TransformPen(curve, Identity.transform((1,0,shear,1,0,0))))
        l,t,r,b = bbox(curve)
        transform = Identity.translate(x,y).scale((right-x)/(r-l),(bottom-y)/(b-t)).translate(-l,-t)
        shape(curve, white, transform, when, anchor=((x+right)/2,(y+bottom)/2))
    if word == '1/X':
        # Use the same Jost Medium Italic X and fitting code as key 63.
        label('X', (951.5,2210.7,984.5,2242.3), white, 'medium', when)


def model_name():
    # Keep the original run transform and advances, including H, P and 9.
    font = fonts['bold']
    glyphs = font.getGlyphSet()
    original, revised = RecordingPen(), RecordingPen()
    advance = 0
    for char in 'HP 49G':
        name = font.getBestCmap()[ord(char)]
        move = Identity.translate(advance, 0)
        glyphs[name].draw(TransformPen(original, move))
        if char == '4':
            # Clip the acute left corner to a vertical end on the crossbar.
            parse_path('M 77 126 L 629 125 L 653 266 H 509 L 488 246 H 247 '
                       'L 425 449 L 380 187 L 360 176 L 330 0 H 501 L 621 700 '
                       'H 497 L 77 209 Z', TransformPen(revised, move))
        elif char == 'G':
            with TTFont(args.ascender) as source:
                g = RecordingPen()
                italic = Identity.skew(.17)
                source.getGlyphSet()[source.getBestCmap()[ord('G')]].draw(TransformPen(g, italic))
            # Bring the Regular stroke up to the weight of the adjacent bold 9.
            # Work in Jost cap units so this offset also scales with the nameplate.
            normalized = pathops.Path()
            _,bottom,_,top = bbox(g)
            g.replay(TransformPen(normalized.getPen(), Identity.scale(700/(top-bottom))))
            border = pathops.Path(normalized)
            border.stroke(72, pathops.LineCap.BUTT_CAP, pathops.LineJoin.MITER_JOIN, 4)
            g = RecordingPen()
            pathops.op(normalized, border, pathops.PathOp.UNION).draw(g)
            left, bottom, right, top = bbox(g)
            donor = RecordingPen()
            glyphs[name].draw(donor)
            l, b, r, t = bbox(donor)
            tr = move.translate(l,b).scale((r-l)/(right-left),(t-b)/(top-bottom)).translate(-left,-bottom)
            g.replay(TransformPen(revised, tr))
        else:
            glyphs[name].draw(TransformPen(revised, move))
        advance += font['hmtx'][name][0]
    l,b,r,t = bbox(original)
    shape(revised, silver, Identity.translate(616,1064).scale(254/(r-l),-55/(t-b)).translate(-l,-b),
          anchor=(743,1036.5))


def solid_mask(mask):
    """Fill the inside of a closed photographic rim, retaining its silhouette."""
    im = Image.fromarray(np.uint8(np.pad(mask, 1))*255).copy()
    ImageDraw.floodfill(im, (0, 0), 120)
    return np.asarray(im)[1:-1, 1:-1] != 120


# Recover the broad reflected light on the blue metal as smooth vector contours.
# Exclude every cap, bezel and printing before sampling the finish. Normalized
# blurs extend the surrounding plate underneath the opaque moving artwork.
def draw_plate():
    small = (185, 399)
    r, g, b = pixels.transpose(2, 0, 1)
    shell = np.max(np.abs(pixels-127), axis=2) > 5
    shell = solid_mask(shell)
    usable = shell & (b > r+12) & (g > r+10) & (b-g < 37)
    usable[140:1162, 90:1388] = False
    # Keep the band immediately above and to each side of the bezel.
    for code, (x, y, w, h) in buttons.items():
        if code < 121:
            usable[y-4:y+h+4, x-4:x+w+4] = False
    def down(channel):
        return Image.fromarray(channel.astype('uint8')).resize(small, Image.Resampling.BOX)
    weights = down(usable*255)
    light = down(np.where(usable, g, 0))
    field = np.full(small[::-1], 155.)
    for blur in (20, 8, 3, 1.6):
        den = np.asarray(weights.filter(ImageFilter.GaussianBlur(blur)))
        num = np.asarray(light.filter(ImageFilter.GaussianBlur(blur)))
        np.divide(num*255., den, out=field, where=den > 36)
    field = np.array(Image.fromarray(field.astype('uint8')).filter(ImageFilter.GaussianBlur(1.4)))
    # Interpolate the low-frequency illumination inside one continuous shell.
    # The crown and the base share horizontal tangents at their extrema.
    shell_path = ('M 739 0 C 920 0 1150 21 1281 42 C 1375 57 1405 88 1421 170 '
                  'C 1443 281 1478 430 1478 554 C 1478 658 1453 753 1453 819 '
                  'C 1453 1395 1422 1850 1422 2190 L 1422 2960 '
                  'C 1422 3054 1369 3133 1258 3155 C 1118 3180 888 3191 735 3191 '
                  'C 582 3191 353 3180 212 3155 C 101 3133 44 3054 44 2960 '
                  'L 44 2190 C 44 1860 21 1370 21 819 C 21 750 1 650 1 554 '
                  'C 1 434 35 273 58 167 C 75 88 98 56 191 39 C 341 13 556 0 739 0 Z')
    light = Image.fromarray(field).resize((93,200), Image.Resampling.BILINEAR)
    shape(shell_path, f'#678097 texture sheen 26 1 4919 signed 174 fade-height 2000 '
                      f'light-grid {light.width} {light.height} {light.tobytes().hex()}')


draw_plate()
# Follow the actual outer cubic on each side from its widest point.
# The return curves join the case along its vertical tangent at y=819.
for bumper in (
    'M 12 429 Q 1 486 1 554 C 1 650 21 750 21 819 '
    'C 21 750 9 626 10 554 Q 10 480 12 429 Z',
    'M 1466 429 Q 1478 491 1478 554 C 1478 658 1453 753 1453 819 '
    'C 1453 752 1470 624 1469 554 Q 1469 480 1466 429 Z',
):
    shape(bumper, '#4c5050 texture grain 8 4 4901 adaptive')

bezel = ('M 182 163 Q 719 91 1292 161 Q 1345 168 1357 221 '
         'Q 1382 430 1388 963 Q 1393 1078 1312 1126 Q 1288 1141 1247 1146 '
         'Q 733 1200 223 1146 Q 84 1134 86 993 Q 85 559 115 238 Q 119 176 182 163 Z')
for scale, color in [(1.007, '#c0d2dd'), (1.002, '#415363'), (1, '#262c30'), (.994, '#0b0f10')]:
    shape(bezel, color, Identity.translate(737, 648).scale(scale).translate(-737, -648))
# The Compact crop starts above where the case's edge layers close in on the bezel: two strips in the
# bezel's own colour cover them at the upper corners. They lie out of sight under the glass in the full
# view and are moved to the corners in Compact.
for side, x in (('left', 300), ('right', 500)):
    f.add(f'compact-group corner{side}\nrect {x} 294 24 360 fill #0b0f10')
f.add('compact-group none')
for x in (149, 1317):
    f.rect(x, 213, 17, 865, 'gradient #404346 #151818 horizontal', 8)
    f.rect(x+4, 218, 9, 854, 'gradient #272b2c #171b1c horizontal', 4)
glass = ('M 203 312 H 1271 Q 1283 312 1285 331 Q 1294 582 1295 922 '
         'Q 1296 949 1276 949 H 203 Q 185 949 185 923 Q 187 618 194 340 Q 195 312 203 312 Z')
shape(glass, '#a8c0b0')
f.add('compact-group badge')
with f.artwork(741, 218, 'nameplate'):
    svg = ElementTree.parse(args.pioneer / 'hp-logo-1979-wordmark.svg').getroot()
    for commands in svg_paths(svg, Identity.translate(603, 190).scale(.386)):
        logo = RecordingPen()
        logo.value = commands
        shape(logo, silver, anchor=(741, 218))
f.add('compact-group none')
for x, end in [(268,1110), (452,1126), (642,1133), (840,1133), (1030,1126), (1213,1110)]:
    for start, stop in ([(962, 998), (1071, end)] if x in (642, 840) else [(962, end)]):
        f.rect(x-5, start, 10, stop-start, 'gradient #a3aeb8 #c1cad1 horizontal'+metal, 1)
with f.artwork(741, 1038, 'model'):
    if args.ascender:
        model_name()
    else:
        committed = (skin / (prefix + '.face')).read_text(encoding='utf-8')
        group = committed.split('# artwork model\n', 1)[1].split('\nstretch-anchor none', 1)[0]
        for line in group.splitlines()[1:]:  # after its stretch-anchor
            f.add(line)
f.add('display 213 408 1048 512 lcd #101410\nmatrix 131 64')

# Fit each original sprite within its KML annunciator rectangle, including
# the bearing above the other five symbols on the hourglass artwork.
regular = fonts['regular']
for code, block in read_blocks(src, 'Annunciator'):
    x, y = coords(block, 'Offset')
    dx, dy = coords(block, 'Down')
    w, h = coords(block, 'Size')
    crop = sheet.crop((dx, dy, dx+w, dy+h)).convert('L')
    curve = smooth(np.asarray(crop) < 93)
    units = 24
    char = chr(0xe120+code)
    cap = outline(regular, 'H')[0].yMax
    transform = Identity.translate(0, cap/2+units*h/2).scale(units, -units)
    install_glyph(regular, char, curve, transform, w*units)
    f.add(f'annunciator {code} {x} {y} {w} {h} {regular["head"].unitsPerEm/units:g} "{char}"')

# Centred construction masters. A change of key code within a class only
# translates the outline. The hit box encloses the enlarged body at rest.
# The F-key top curves out like its bottom: in the 66a46cfb photograph the
# two edges of F1-F6 fall away from the middle alike, within half a pixel.
function_cap = ('M 0 -41 C 40 -41 69 -36 75 -24 C 81 -12 81 12 75 24 '
                'C 69 36 40 41 0 41 C -40 41 -69 36 -75 24 '
                'C -81 12 -81 -12 -75 -24 C -69 -36 -40 -41 0 -41 Z')
row_cap = ('M 0 -49 C 74 -49 88 -48 92 -35 C 95 -25 95 16 91 28 '
           'C 87 43 52 50 0 50 C -52 50 -87 43 -91 28 '
           'C -95 16 -95 -25 -92 -35 C -88 -48 -74 -49 0 -49 Z')
bottom_cap = ('M 0 -57 C 76 -57 90 -57 94 -40 C 96 -27 96 20 92 35 '
              'C 89 49 54 59 0 59 C -54 59 -89 49 -92 35 '
              'C -96 20 -96 -27 -94 -40 C -90 -57 -76 -57 0 -57 Z')
# The arrow sockets follow the 66a46cfb photograph within their previous
# extents, so the hit boxes stay. The photo outlines (the outer edge of
# the dark rim) of each pair, flipped into one orientation and averaged,
# were scaled to those extents. Up and down: a fitted rounded triangle with
# curved sides and a straight base. Left and right: a closed spline
# through 24 points of the smoothed outline.
arrow_up = ('M 0 -48 C 29.9 -48 41.6 -29.9 78 0.6 L 79.5 1.9 C 88.5 9.4 '
            '114.2 52 34.6 52 H -34.6 C -114.2 52 -88.5 9.4 -79.5 1.9 L -78 '
            '0.6 C -41.6 -29.9 -29.9 -48 0 -48 Z')
arrow_left = ('M -85.00 0.00 C -85.00 -6.38 -85.17 -13.57 -82.70 -19.13 C '
              '-80.22 -24.69 -75.28 -29.90 -70.16 -33.35 C -65.03 -36.80 '
              '-58.13 -38.02 -51.94 -39.82 C -45.75 -41.61 -39.35 -42.78 '
              '-33.03 -44.13 C -26.70 -45.48 -20.37 -46.78 -14.00 -47.91 C '
              '-7.64 -49.05 -1.25 -50.09 5.16 -50.94 C 11.57 -51.79 18.00 '
              '-52.49 24.44 -53.01 C 30.88 -53.54 37.42 -54.51 43.80 -54.10 C '
              '50.18 -53.69 57.30 -53.37 62.71 -50.55 C 68.12 -47.73 72.88 '
              '-42.42 76.27 -37.18 C 79.67 -31.93 81.46 -25.28 83.08 -19.08 C '
              '84.70 -12.89 86.00 -6.36 86.00 0.00 C 86.00 6.36 84.70 12.89 '
              '83.08 19.08 C 81.46 25.28 79.67 31.93 76.27 37.18 C 72.88 '
              '42.42 68.12 47.73 62.71 50.55 C 57.30 53.37 50.18 53.69 43.80 '
              '54.10 C 37.42 54.51 30.88 53.54 24.44 53.01 C 18.00 52.49 '
              '11.57 51.79 5.16 50.94 C -1.25 50.09 -7.64 49.05 -14.00 47.91 '
              'C -20.37 46.78 -26.70 45.48 -33.03 44.13 C -39.35 42.78 -45.75 '
              '41.61 -51.94 39.82 C -58.13 38.02 -65.03 36.80 -70.16 33.35 C '
              '-75.28 29.90 -80.22 24.69 -82.70 19.13 C -85.17 13.57 -85.00 '
              '6.38 -85.00 0.00 Z')


# Offset the triangular perimeter along its normal. Scaling about the
# centre pinches the two broad corners where the sloping sides meet the base.
def inset_arrow(distance):
    socket = pathops.Path()
    parse_path(arrow_up, socket.getPen())
    rim = pathops.Path(socket)
    rim.stroke(2*distance, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    rim.convertConicsToQuads(.02)
    cap = RecordingPen()
    pathops.op(socket, rim, pathops.PathOp.DIFFERENCE).draw(cap)
    return cap


upright_layers = [inset_arrow(inset) for inset in (5.72, 7.2, 8.8)]


def body_geometry(code):
    x,y,w,h = buttons[code]
    cx,cy = x+w/2,y+h/2
    if code >= 110:
        socket = arrow_up if code in (111,113) else arrow_left
    else:
        socket = function_cap if code < 20 else row_cap if code < 60 else bottom_cap
    origin = Identity.translate(cx,cy).scale(-1 if code == 110 else 1, -1 if code == 111 else 1)
    if code in (111,113):
        cap = RecordingPen()
        upright_layers[0].replay(TransformPen(cap, origin))
        return socket, origin, Identity, bbox(cap)
    rest = Identity.translate(0,2).transform(origin).scale(.94,.79)
    curve = RecordingPen()
    parse_path(socket, TransformPen(curve, rest))
    l,t,r,b = bbox(curve)
    up,down = (5,2) if code < 20 else (6,3)
    if 60 <= code < 110:
        well = RecordingPen()
        parse_path(socket, TransformPen(well, origin))
        left, top, _, bottom = bbox(well)
        gap = l-left
        up, down = t-top-gap, bottom-b-gap
    # Apply this affine transform to all three layers of the moving mould.
    grow = Identity.translate(0,t-up).scale(1,(b-t+up+down)/(b-t)).translate(0,-t)
    return socket, origin, grow, (l,t-up,r,b+down)


# Use the original FILES baseline over APPS after enlarging the moving cap.
legend_gap = body_geometry(21)[3][1] - 1416
def above_key(box, baseline):
    l,t,r,b = box
    return l,baseline-(b-t),r,baseline


# Cells contain the left- and right-shift inks. Some long words cross the
# edge of their key. Separate by colour first, then measure the entire run.
shift_rows = [
    (1172,1215, [11,12,13,14,15,16], 'Y= WIN GRAPH 2D/3D TBLSET TABLE', ''),
    (1370,1426, [21,22,23], 'FILES CUSTOM i', 'BEGIN END I'),
    (1540,1591, [31,32,33], 'UPDIR RCL PREV', 'COPY CUT PASTE'),
    (1782,1828, [41,42,43,44,45], 'CMD PRG MTRW MTH DEL', "UNDO CHARS ’ EVAL CLEAR"),
    (1945,1990, [51,52,53,54,55], 'e^x x^2 ASIN ACOS ATAN', 'LN x√y ∑ ∂ ∫'),
    (2106,2155, [61,62,63,64,65], '10^x ≠ ≤ ≥ ABS', 'LOG = < > ARG'),
    (2290,2339, [71,72,73,74,75], 'USER S.SLV EXP&LN FINANCE []', 'ENTRY NUM.SLV TRIG TIME quotes'),
    (2473,2520, [82,83,84,85], 'CALC MATRICES CONVERT ()', 'ALG STAT UNITS _'),
    (2654,2705, [92,93,94,95], 'ARITH DEF # {}', 'CMPLX LIB BASE ≪≫'),
    (2838,2886, [101,102,103,104,105], 'CONT ∞ :: π ANS', 'OFF → ↵ , →NUM'),
]
for top, bottom, codes, left, right in shift_rows:
    for color, words in [(blue, left.split()), (red, right.split())]:
        for code, word in zip(codes, words):
            baseline = body_geometry(code)[3][1] - legend_gap
            x, _, w, _ = buttons[code]
            area = (x-18, top, x+w+18, bottom)
            if code == 105 and color == red:
                box = above_key(ink_box((1205, top, 1250, bottom), color), baseline)
                with f.artwork(1230, baseline):
                    program_symbols.draw(f, '→', box, color, model_x=True)
                word, area = 'NUM', (1250, top, 1335, bottom)
            box = above_key(ink_box(area, color), baseline)
            cx, cy = (box[0]+box[2])/2, (box[1]+box[3])/2
            with f.artwork(cx, baseline):
                if word in ('≪≫', '→', '↵'):
                    program_symbols.draw(f, word, box, color, model_x=True)
                elif word in ('≤','≥'):
                    # The Model X puts a short parallel rule under the lower arm.
                    x,y,r,b = box
                    fit_legend('<' if word == '≤' else '>', (x,y,r,b-(b-y)*.24), color)
                    width,height = r-x,b-y
                    points = [(0,.61),(.94,.90),(.91,1),(0,.71)]
                    f.polygon(color,*[(x+(a if word=='≤' else 1-a)*width,y+v*height) for a,v in points])
                elif word in masters:
                    fit_legend(word,box,color)
                else:
                    label(word,box,color,'medium',baseline=baseline,
                          em=39 if code < 20 else 32, natural_width=code < 20)


# One triangle and three lines trail each blue arrow. The red arrows have
# a single line ahead of the tip. Centres and orientation come from the scan.
for x, y, quarter, color in [
    (959,1405,0,blue), (1262,1391,0,red), (911,1472,-1,blue), (1313,1474,1,blue),
    (889,1672,-1,red), (1323,1673,1,red), (959,1737,2,blue), (1262,1755,2,red),
]:
    mark = ('M 0 -23 L 21 1 H -21 Z M -21 3 H 21 V 9 H -21 Z '
            'M -21 11 H 21 V 16 H -21 Z M -21 19 H 21 V 23 H -21 Z'
            if color == blue else 'M -21 -17 H 21 V -13 H -21 Z M 0 -10 L 20 17 H -20 Z')
    with f.artwork(x,y):
        shape(mark,color,Identity.translate(x,y).rotate(quarter*np.pi/2),anchor=(x,y))

primary = {**dict(zip(range(11,17), ['F\ue101','F2','F3','F4','F5','F6'])),
           21:'APPS',22:'MODE',23:'TOOL',31:'VAR',32:'STO',33:'NXT',
           41:'HIST',42:'CAT',43:'EQW',44:'SYMB',45:'back',51:'Y^X',52:'√X',
           53:'SIN',54:'COS',55:'TAN',61:'EEX',62:'+/−',63:'X',64:'1/X',65:'÷',
           71:'ALPHA',72:'7',73:'8',74:'9',75:'×',81:'shift',82:'4',83:'5',
           84:'6',85:'−',91:'shift',92:'\ue101',93:'2',94:'3',95:'+',
           101:'ON',102:'0',103:'•',104:'SPC',105:'ENTER'}
alpha = dict(zip([*range(11,17),21,22,23,31,32,33,*range(41,45),
                  *range(51,56),*range(61,66)], 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'))

patch = ('M -23 25 C -29 13 -25 -8 -14 -18 C -4 -27 14 -28 24 -26 '
         'C 27 -12 27 6 24 18 C 13 23 -9 27 -23 25 Z')


# Horizontal and vertical em sizes in the XXXL design. The pale caps use
# the original COS transform, including its slight horizontal compression.
gray_size = (35.516, 35.516*1.231667)
function_size = (39, 47)
number_size = (63, 75)
command_size = (44, 48)


# Use the photographed O as the scale reference for the whole alphabet.
# Center Q on its bowl so its tail can extend below the other capitals.
o_left,o_top,o_right,o_bottom = ink_box((766,1860,820,1914),white)
alpha_font = fonts['bold']


def alpha_bounds(char):
    pen = RecordingPen()
    alpha_font.getGlyphSet()[alpha_font.getBestCmap()[ord(char)]].draw(pen)
    return bbox(pen)


o_left_ink,o_bottom_ink,o_right_ink,o_top_ink = alpha_bounds('O')
alpha_sx = (o_right-o_left)/(o_right_ink-o_left_ink)
alpha_sy = (o_bottom-o_top)/(o_top_ink-o_bottom_ink)
alpha_size = tuple(v*alpha_font['head'].unitsPerEm for v in (alpha_sx,alpha_sy))


def alphabet_label(char, cx, cy, when):
    if char == 'Q':
        l,b,r,t = alpha_bounds(char)
        cx += (l+r-o_left_ink-o_right_ink)*alpha_sx/2
        cy -= (t+b-o_top_ink-o_bottom_ink)*alpha_sy/2
    elif char == 'W':
        # Follow the asymmetric patch edge without condensing the diagonals.
        cx += 3
        cy += 3
    label(char,(cx,cy,cx,cy),white,'bold',when,primary_size=alpha_size)


def cap_art(code, x, y, w, h):
    cx, cy = x+w/2, y+h/2
    socket, origin, grow, body = body_geometry(code)
    def layer(sx,sy,dy,paint,when=''):
        transform = Identity.translate(0,dy).transform(origin).scale(sx,sy)
        if when:
            transform = grow.transform(transform)
        if code < 20:
            # Quantize one local mold before translating to each column. Half
            # hundredths otherwise round differently at different magnitudes.
            mold = RecordingPen()
            local = Identity.translate(-cx, 0).transform(transform)
            parse_path(socket, TransformPen(RoundingPen(mold, roundFunc=partial(round, ndigits=2)), local))
            shape(mold, paint, Identity.translate(cx, 0), when)
        else:
            shape(socket, paint, transform, when)

    layer(1.025,1.045,1,'#bed1db')
    layer(1,1,0,'#11181b')
    dark, top, base = '#263338', '#64747c', '#4b5962'
    if code < 20 or code in (65,75,85,95,105) or code >= 110:
        dark, top, base = '#243d45', '#627e85', '#496770'
    elif 20 < code < 65 or code == 101:
        dark, top, base = '#515853', '#adb5ad', '#919c96'
    elif code == 71:
        dark, top, base = '#00766f', '#26bca9', '#05a796'
    elif code == 81:
        dark, top, base = '#494380', '#9789ec', '#7971d8'
    elif code == 91:
        dark, top, base = '#8e454d', '#f58d8a', '#df736f'
    area = (x+15, y+15, x+w-15, y+h-16)
    if code in alpha:
        r,g,b = pixels[y:y+h,x:x+w].transpose(2,0,1)
        _,green_x = np.nonzero((g-r > 75) & (g-b > 7))
        gx = x+int(green_x.min())
        letter_box = ink_box((gx+1,area[1],area[2],area[3]),white)
        area = (area[0],area[1],gx+1,area[3])
        px = (letter_box[0]+letter_box[2])/2
        py = (letter_box[1]+letter_box[3])/2
        if code < 20:
            # The six narrower keys share a patch centre as well as a mould.
            px,py = cx+39,cy+2
    if code == 101:
        area = (180,2912,304,2988)
    box = ink_box(area,white)
    # Slightly strengthen top light and bottom shadow around the same base paint.
    surface = base+' texture sheen 0 1 4921 signed 0 light-grid 2 2 8e8e7070'
    for state in (0,1):
        when = f'when key {code} {state} '
        if code in (111,113):
            for curve, paint in zip(upright_layers, (dark, top, surface)):
                shape(curve, paint, origin, when)
        else:
            layer(.94,.79,2,dark,when)
            layer(.925,.76,1,top,when)
            layer(.91,.73,2,surface,when)
        with f.artwork(cx,cy,'primary'):
            if code in alpha:
                shape(patch,'#009a87',Identity.translate(px,py),when,anchor=(cx,cy))
                alphabet_label(alpha[code],px,py,when)
            word = primary.get(code)
            if code == 32:
                text_area = (area[0], area[1], 483, area[3])
                sto_box = ink_box(text_area,white)
                label('STO',sto_box,white,'medium',when,primary_size=gray_size)
                l,t,r,b = ink_box((484,area[1],area[2],area[3]),white)
                l,r = l+4,r+4
                # The 49g+ STO pointer is a single right-facing triangle.
                f.add(when+f'path {white} M {l} {t} L {r} {(t+b)/2} L {l} {b}')
            elif word == 'back':
                l,t,r,b = box
                mid = (body[1]+body[3])/2
                draw_backspace(l,mid-(b-t)/2,r,mid+(b-t)/2,when)
            elif code >= 110:
                l,t,r,b = box
                mx,my = (l+r)/2,(t+b)/2
                triangle = {110:((l,t),(r,my),(l,b)),112:((r,t),(l,my),(r,b)),
                            111:((l,t),(mx,b),(r,t)),113:((l,b),(mx,t),(r,b))}[code]
                f.add(when+'path '+white+' '+' '.join(f'{op} {a} {v}' for op,(a,v) in zip('MLL',triangle)))
            elif word in ('1/X', '+/−'):
                compound_legend(word, when)
            elif word in masters:
                fit_legend(word,box,white,when)
            elif word == 'shift':
                arrow = ('M 1 24 L 23 1 Q 25 -1 28 1 Q 30 3 28 6 L 21 21 '
                         'H 59 Q 72 21 72 34 V 64 Q 72 67 69 66 L 65 64 '
                         'Q 63 63 63 60 V 35 Q 63 29 58 29 H 21 L 28 44 '
                         'Q 30 48 27 50 Q 25 52 22 49 L 1 28 Q -1 26 1 24 Z')
                l,t,r,b = box
                transform = Identity.translate(l if code == 81 else r,t).scale(
                    (r-l)/72*(1 if code == 81 else -1),(b-t)/66)
                shape(arrow,white,transform,when,anchor=(cx,cy))
            elif word == 'ON':
                # One size on every faceplate, larger than the photographed ink,
                # centred on the ink's box.
                l,t,r,b = box
                bx, by = (l+r)/2, (t+b)/2
                f.add(f'{when}text {bx-34.593:.3f} {by:.3f} 42.317 {white} left bold '
                      f'yscale 1.109854 uniform {bx:.2f} {by:.2f} "ON"')
            else:
                if code < 20:
                    size = function_size
                elif word == 'X':
                    # Fit to the photographed ink.
                    size = None
                elif code < 65 or word == 'SPC':
                    size = gray_size
                elif word.isdigit() or word == '\ue101':
                    size = number_size
                else:
                    size = command_size
                label(word,box,white,'bold' if code == 71 else 'medium',when,primary_size=size)


def draw_backspace(l,t,r,b,when):
    mid = (t+b)/2
    points = ((0,.50),(.68,0),(.68,.19),(1,.19),(1,.81),(.68,.81),(.68,1))
    f.add(when+f'path {white} uniform {(l+r)/2} {mid} '+' '.join(
        f'{op} {l+x*(r-l):.3f} {t+y*(b-t):.3f}'
        for op,(x,y) in zip('MLLLLLL',points)))


for code, (x, y, w, h) in buttons.items():
    if code in (127,128):
        f.add(f'compact-group edge{code}')
    travel = -4 if code < 20 else -5
    cover = f' cover {x-14} {y-36} {w+28} {h+72} travel {travel}' if code < 121 else ''
    if code < 121:
        l,t,r,b = body_geometry(code)[3]
        hit = (floor(l),floor(t),ceil(r)-floor(l),ceil(b)-floor(t))
    else:
        hit = x,y,w,h
    f.add(f'key {code} ' + ' '.join(map(str,hit)) + cover)
    if code in (127,128):
        f.add('compact-group none')
    if code < 121:
        cap_art(code,x,y,w,h)

with f.artwork(245,3042):
    label('CANCEL',(169,3020,301,3052),white,'medium')
f.add('compact 100 294 1278 2774\ncompact-collapse y 954 222\ncompact-hide badge\ncompact-move edge127 74 0\ncompact-move edge128 -73 0\ncompact-move cornerleft -200 0\ncompact-move cornerright 854 0')
(skin / (prefix+'.face')).write_text('\n'.join(f.lines)+'\n',encoding='utf-8')
size_annunciators(fonts['regular'])
for weight, font in fonts.items():
    font.recalcTimestamp = False
    font.save(skin / f'BezelSans-{weight.title()}Italic.ttf')
shutil.copyfile(args.jost/'OFL.txt',skin/'OFL-Jost.txt')
for name in ('49g.ico','keyb49g.kmi'):
    shutil.copyfile(args.emulator_assets/name,skin/name)
write_scripts(args.source,skin,photo,prefix,src,'49G')
layout.finish()
