#!/usr/bin/env python3
"""Regenerate the 48SX or 48GX artwork from RealCalcs/48, Emu42/skins and Nonpareil/tools.

Use the source revisions listed in the skin README. Requires the Pioneer font
tools, Pillow, numpy and potrace (for the SX alpha, busy and I/O annunciators).
"""
from pathlib import Path

import layout
import argparse
import json
import re
import shutil
import sys
from types import SimpleNamespace
from xml.etree import ElementTree

import numpy as np
from PIL import Image
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gx', action='store_true', help='build the HP 48GX skin')
for directory in ('source', 'pioneer', 'nonpareil'):
    parser.add_argument(directory, type=Path)
args = parser.parse_args()
source, pioneer, nonpareil = args.source.resolve(), args.pioneer.resolve(), args.nonpareil.resolve()
model = '48GX' if args.gx else '48SX'
sys.path.insert(0, str(pioneer))
# Emu42+'s drawing modules find their fonts through a module of theirs that is also called
# layout: give them one that answers with the folder given, and put ours back.
our_layout = sys.modules.pop('layout')
sys.modules['layout'] = SimpleNamespace(stage=lambda: pioneer)
from make_face import TRIANGLES, coords, read_blocks, svg_paths
from make_fonts import add_path, outline, set_glyph, source as donor_font
from make_42s import fit_glyph
from make_pioneer_dual_shift import draw_path, voyager_root_y
from nameplate import draw_nameplate_text, outlines
sys.modules['layout'] = our_layout

sys.path.insert(0, str(nonpareil))
from face_fonts import medium as full_heros_medium

import artwork_48gx as gx
import shift_legend
from annunciator_art import size_annunciators
from make_landscape import translate
from realcalcs import KeyboardFace, trace, write_scripts
photo = f'real{model.lower()}-xxxl'
skin = layout.stage() / photo
donor = pioneer / 'real42s-xxxl'
prefix = f'real{model.lower()}-adaptive'
src = (source / f'{photo}.kml').read_text(encoding='cp1252')
image = np.asarray(Image.open(source / f'{photo}.png').convert('RGB'), dtype=int)


f = KeyboardFace()
add, rect = f.add, f.rect


GRAIN = ' texture grain 22 6 5917 adaptive'
SHEEN = ' texture sheen 9 2 4201'

def ink(box, tone, pixels=image):
    x, y, width, height = box
    rgb = pixels[y:y + height, x:x + width]
    r, g, b = rgb.transpose(2, 0, 1)
    if tone == 'lavender':
        return (b > 158) & (b - g > 17) & (g - r < 20) & (r > 135)
    if tone == 'cyan':
        return (g > 146) & (g - r > 32) & (b > 151)
    if tone == 'orange':
        return (r - b > 44) & (r > 143)
    if tone == 'blue':
        return (b - r > 29) & (b > 145)
    if tone == 'dark':
        return r < 65
    return (r > 170) & (g > 164) & (b > 150)


def ink_bounds(box, tone, pixels=image):
    """Use the photo for position and ink size only."""
    ys, xs = np.nonzero(ink(box, tone, pixels))
    return box[0] + xs.min(), box[1] + ys.min(), np.ptp(xs) + 1, np.ptp(ys) + 1


# SX alpha, hand fitted to the 28 × 28 ink box. The second contour is the counter.
SX_ALPHA = (
    'M 0 16 C 0 8 5 0 11 0 C 16 0 18 4 19 9 '
    'Q 23 4 23 0.5 L 27 0.5 Q 26 7 21 14 '
    'C 20 20 20 28 26 22 L 28 24 C 24 29 18 30 16.5 23 '
    'C 12 30 0 32 0 16 Z '
    'M 4 16 C 3 24 8 28 13 22 C 16 18 17 13 16 9 '
    'C 15 2 11 1 8 5 Q 4 10 4 16 Z'
)
ALPHA, POWER_Y, POWER_E = '\ue130', '\ue131', '\ue132'
# GX consumes the finished SX fonts, including its fitted HP symbols. Only
# the SX generator builds those masters from the Pioneer and Voyager donors.
sx_skin = skin.parent / 'real48sx-xxxl'
font_master = sx_skin / 'real48sx-adaptive' if args.gx else donor / 'real42s-adaptive'
fonts = {weight: TTFont(f'{font_master}-heros-{weight}.ttf') for weight in ('bold', 'medium')}
medium = fonts['medium']
voyager = donor_font(nonpareil, 'voyager', '15c')
bold_voyager = donor_font(nonpareil, 'voyager', '15c', '-Bold')
root_y = voyager_root_y(bold_voyager)
if args.gx:
    shutil.copyfile(f'{font_master}-heros-medium.ttf', skin / f'{prefix}-heros-medium.ttf')
else:
    heros_source = full_heros_medium()
    for char, source_font, source_char in (
        (POWER_Y, voyager, '\ue104'), (POWER_E, voyager, '\ue117'),
        ('∂', heros_source, '∂'), ('_', heros_source, '_'),
    ):
        set_glyph(medium, char, *outline(source_font, source_char))
    for char, points in TRIANGLES.items():
        path = 'M ' + ' L '.join(f'{x+1} {y+1}' for x, y in points) + ' Z'
        add_path(medium, char, path, scale=360)
    add_path(medium, ALPHA, SX_ALPHA, scale=26)
    medium.recalcTimestamp = False
    medium.save(skin / f'{prefix}-heros-medium.ttf')


def print_in_box(message, box, color, weight='medium', when=''):
    """Fit Heros ink to a measured rectangle, including dots and subscripts."""
    x, y, w, h = box
    tt = fonts[weight]
    pen = 0
    bounds = []
    for char in message:
        glyph, (advance, bearing) = outline(tt, char)
        if glyph.numberOfContours:
            bounds.append((pen + bearing, glyph.yMin,
                           pen + bearing + glyph.xMax - glyph.xMin, glyph.yMax))
        pen += advance
    left = min(b[0] for b in bounds)
    bottom = min(b[1] for b in bounds)
    right = max(b[2] for b in bounds)
    top = max(b[3] for b in bounds)
    sx, sy = w / (right-left), h / (top-bottom)
    cap = outline(tt, 'H')[0].yMax
    add(f'{when}text {x-left*sx:.3f} {y+(top-cap/2)*sy:.3f} '
        f'{sx*tt["head"].unitsPerEm:.3f} {color} left {weight} '
        f'yscale {sy/sx:.5f} uniform {x+w/2:g} {y+h/2:g} "{message}"')


# The faceplate printing is imprecise. Print within CENTRING units of the
# centre of its key (or of the keys it spans) is centred on it; print further
# off is placed as photographed.
CENTRING = 5

# The ink of the printing above each key, the left-shift and right-shift
# legends together, measured in face_paint renders at 4x: the centre of
# the ink at half coverage, less the centre of the key's KML rectangle.
SHIFT_OFFSET = {
    '48GX': {21: .625, 22: 0, 23: .375, 24: -1, 25: -.875, 26: -1.25, 31: -.625,
             32: -3.125, 33: -3, 34: -2.125, 35: -2.25, 36: -1.5, 41: 1.625,
             42: .125, 43: .375, 44: -.25, 45: -4.375, 46: -.375, 51: -1, 52: -1,
             53: 2.5, 54: -2.375, 55: -.5, 61: 6.5, 62: .5, 63: 1.375, 64: -.5,
             65: -2.75, 72: -.875, 73: -.125, 74: .375, 75: -2.25, 82: .75,
             83: .875, 84: .5, 85: -2.625, 91: .75, 92: 6.125, 93: 1.25, 94: -1,
             95: -2.5},
    '48SX': {21: 1, 22: 2, 23: .5, 24: -1.5, 25: -1.5, 26: 1, 31: 1.875, 32: .25,
             33: 0, 34: -1, 35: -1.5, 36: 0, 41: -1, 42: -5.375, 43: -.75,
             44: 3.125, 45: -.125, 46: 0, 51: -.5, 52: -.75, 53: -2.25, 54: -2.5,
             55: -1, 61: 6, 62: -.5, 63: -.5, 64: 0, 65: -2, 72: -.5, 73: -1.5,
             74: -.5, 75: -2, 82: 7.375, 83: -3.375, 84: 9.125, 85: -1.875,
             91: -.75, 92: -2.125, 93: -2, 94: -2, 95: -1.75},
}


def centre_print(start, dx, anchors=False, limit=CENTRING):
    """Move the print added since start across by dx, if it is within
    CENTRING units of centre.

    The key-top print keeps its photographed size and height, but the ink
    sits up to seven units right of the centre of its KML key; its stretch
    anchor stays at the centre of the key. The print above a key moves
    with its stretch anchors."""
    if abs(dx) > limit:
        return
    keep = ('#', 'stretch-anchor none') if anchors else ('#', 'stretch-anchor')
    f.lines[start:] = ['\n'.join(line if line.startswith(keep) else translate(line, (dx, 0))
                                 for line in entry.split('\n'))
                       for entry in f.lines[start:]]


def restyle(label, middle=None):
    """NXT is centred on its key rather than on its photographed ink, and ON is one size on
    every faceplate: change the text just written."""
    words = f.lines[-1].split()
    i = words.index('text')
    u = words.index('uniform')
    if label == 'NXT':
        words[i+1], words[i+5], words[u+1] = f'{middle:.1f}', 'center', f'{middle:.1f}'
    else:
        words[i+1], words[i+3] = f'{float(words[u+1])-ON_LEFT:.3f}', f'{ON_EM:.3f}'
    f.lines[-1] = ' '.join(words)


ON_EM, ON_LEFT = 35.836, 26.509
NXT_MIDDLE = {'48GX': 904, '48SX': 902.5}


def shift_print(start, dx, keep=('#', 'stretch-anchor none')):
    """Move everything added since start across by dx, by default its stretch anchors too."""
    if not dx:
        return

    def number(old):
        # Keep the decimal places it was written with; a fractional move needs at least one.
        places = len(old.partition('.')[2])
        if isinstance(dx, float):
            places = max(places, 1)
        return f'{float(old) + dx:.{places}f}'

    def shift(line):
        if line.startswith(keep):
            return line
        moved = translate(line, (dx, 0)).split()
        return ' '.join(new if old == new else number(old)
                        for old, new in zip(line.split(), moved))

    f.lines[start:] = ['\n'.join(map(shift, entry.split('\n'))) for entry in f.lines[start:]]


class EmblemPlacement:
    """Apply a single scale and translation to the Pioneer emblem coordinates."""
    scale = .636

    def point(self, p):
        return (111 + (p[0]-120)*self.scale, 68 + (p[1]-83)*self.scale)

    def rect(self, x, y, w, h, paint, radius):
        f.rect(*self.point((x, y)), w*self.scale, h*self.scale, paint, radius*self.scale)

    def path(self, commands, paint, anchor):
        f.path(((op, [self.point(p) for p in points]) for op, points in commands),
               paint, self.point(anchor))


def draw_sx_emblem(face, *, well_depth=11, badge_rise=6.2):
    """Depths in Pioneer design pixels, before the SX placement scale."""
    if not 0 < badge_rise < well_depth:
        raise ValueError('the badge top must lie between the well floor and the faceplate')
    logo_rise = well_depth - badge_rise

    # Bring the lip halfway towards the badge without moving the badge or
    # changing its relief. The inside lip is lit opposite to the raised edge.
    clearance = 1.75
    inset = well_depth / 2 + clearance
    x, y, w, h = 120 + inset, 83 + inset, 452 - 2*inset, 123 - 2*inset
    face.rect(x, y, w, h, 'gradient #2f2b2f #4d484d', 14)
    face.rect(x+1.5, y+1.5, w-3, h-3.5, 'gradient #151316 #312d31', 12)
    fx, fy = x+well_depth/2, y+well_depth/2
    fw, fh = w-well_depth, h-well_depth+1
    face.rect(fx, fy, fw, fh, 'gradient #272326 #322d30 horizontal', 8)

    # A strip of floor is visible around the smooth badge. Its shadow
    # falls left and down. The upper surface sits inside its bevel.
    bx, by = fx+clearance, fy+clearance
    bw, bh = fw-2*clearance, fh-2*clearance
    bevel = badge_rise * .32
    face.rect(bx-bevel, by+bevel, bw, bh, 'fill #171415', 6)
    face.rect(bx, by, bw, bh, 'gradient #786f69 #302b2a', 6)
    face.rect(bx+bevel, by+bevel*.60, bw-1.4*bevel, bh-2*bevel,
              'gradient #504b49 #494443', 4.5)

    # Keep the SX logo registration and the original embossed height.
    # Its upper surface reaches the faceplate plane.
    svg = ElementTree.parse(pioneer / 'hp-logo-1979-wordmark.svg').getroot()
    paths = list(svg_paths(svg, Transform().translate(148, 107).scale(.544, .543)))
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    for offset, paint in ((-logo_rise, '#161211'), (logo_rise*2.1/4.8, '#ffffff46'),
                          (0, '#f0eadf')):
        for path in paths:
            face.path(((operations[op], [(px+offset, py-offset) for px, py in points])
                       for op, points in path if op != 'closePath'), paint, (344, 145))


if args.gx:
    left_shift, right_shift = 'lavender', 'cyan'
    left_ink, right_ink = '#d0d3ff', '#98f6ff'
else:
    left_shift, right_shift = 'orange', 'blue'
    left_ink, right_ink = '#e59778', '#94bedc'
add(f'''face 1
size 1045 2326
aspect free
background #7f7f7f
color white #f7f5ec
color {left_shift} {left_ink}
color {right_shift} {right_ink}
color lcd #a8c0b0
font regular "{prefix}-heros-regular.ttf"
font medium "{prefix}-heros-medium.ttf"
font bold "{prefix}-heros-bold.ttf"''')
if args.gx:
    from make_42s import NEW_STYLE_GREEN_CASE
    case_fill = 'fill #' + bytes(NEW_STYLE_GREEN_CASE).hex()
    case_edge = 'gradient #424743 #151816'
    lower_plate = 'fill #2e383e'
    upper_top = upper_bottom = '#424d55'
    upper_plate = 'fill ' + upper_top
    menu_plate = upper_plate
    step_finish = 'gradient #424d55 #253035'
    plate_texture = ''
    well_finish = 'gradient #1a2225 #354148'
    cap_rim = 'gradient #35423f #111a19'
    cap_face = 'gradient #24302e #192423'
else:
    case_fill = 'fill #2d2825'
    case_edge = 'gradient #49443f #201c19'
    lower_plate = 'gradient #514e4b #3d3937'
    upper_top, upper_bottom = '#555150', '#4c4948'
    upper_plate = f'gradient {upper_top} {upper_bottom}'
    menu_plate = 'gradient #4d4947 #524d4b'
    step_finish = 'gradient #504c49 #312e2d'
    plate_texture = SHEEN
    well_finish = 'gradient #262220 #635c58'
    cap_rim = 'gradient #434343 #111111'
    cap_face = 'gradient #272727 #191919'

# The small-radius upper piece fills the corners behind the full-height
# shell. Its lower corners are completely covered. Grain has a face-wide
# origin, so both pieces sample the same material across their overlap.
top_radius, bottom_radius = 44, 98
cap_height = bottom_radius * 2
_, start, end = case_edge.split()
start_rgb, end_rgb = (bytes.fromhex(c[1:]) for c in (start, end))
cap_end = bytes(round(a + (b-a) * cap_height/2326) for a, b in zip(start_rgb, end_rgb))
rect(0, 0, 1045, cap_height, f'gradient {start} #{cap_end.hex()}' + GRAIN, top_radius)
rect(0, 0, 1045, 2326, case_edge + GRAIN, bottom_radius)
rect(8, 6, 1029, cap_height, case_fill + GRAIN, top_radius-7)
rect(8, 6, 1029, 2311, case_fill + GRAIN, bottom_radius-8)
# Moulded alignment triangle in the case above the nameplate, in the case's own colour.
with f.artwork(390, 18, 'alignment'):
    f.polygon('#171a18' if args.gx else '#181513', (371, 33), (390, 3), (407, 33))
    f.polygon('#333835' if args.gx else '#3a3532', (377, 31), (391, 5), (405, 31))
# Smooth recessed lip between the grained case and the faceplate.
rect(47, 36.5, 951, 2228, 'gradient #141210 #282421', 36)
rect(52, 42, 941, 2215, lower_plate, 28)
rect(53, 43, 939, 800, upper_plate + plate_texture, 26)
if args.gx:
    rect(53, 810, 939, 23, upper_plate)
add('compact-group separator')
rect(53, 832, 939, 19, step_finish + plate_texture, 3)
add('compact-group none')
rect(53, 852, 939, 145, menu_plate + plate_texture)
rect(53, 992, 939, 19, step_finish + plate_texture, 3)
# The 20S HYBRID recess slopes directly to the glass. Both end walls
# turn inside the rounded side gradient, including at the lower corners.
# Sample the upper faceplate gradient at the recess midpoint. Model the
# bevel lighting with equal RGB offsets to keep the same plastic colour.
def recess_shade(light):
    t = ((199 + 551/2) - 43) / 800
    top, bottom = (bytes.fromhex(c[1:]) for c in (upper_top, upper_bottom))
    return '#' + bytes(round(a + (b-a)*t) + light for a, b in zip(top, bottom)).hex()


rect(85, 199, 881, 551, f'gradient {recess_shade(22)} {recess_shade(-22)} horizontal' + plate_texture, 29)
rect(88, 204, 875, 541, f'gradient {recess_shade(37)} {recess_shade(-22)} horizontal' + plate_texture, 25)
f.path((
    ('M', ((118, 204),)), ('L', ((933, 204),)),
    ('Q', ((961, 204), (961, 232))), ('L', ((932, 245),)),
    ('L', ((119, 245),)), ('L', ((90, 232),)),
    ('Q', ((90, 204), (118, 204))),
), recess_shade(-15) + plate_texture)
f.path((
    ('M', ((90, 716),)), ('L', ((119, 686),)),
    ('L', ((932, 686),)), ('L', ((961, 716),)),
    ('Q', ((961, 744), (933, 744))), ('L', ((118, 744),)),
    ('Q', ((90, 744), (90, 716))),
), recess_shade(4) + plate_texture)
rect(109, 226, 832, 476, 'fill ' + recess_shade(-43) + plate_texture, 18)
rect(113, 231, 824, 466, 'fill lcd', 15)
rect(113, 231, 824, 26, 'gradient #626b5f48 #626b5f00', 12)
add('compact-group nameplate')
if args.gx:
    gx.nameplate(f, image, trace, pioneer)
else:
    with f.artwork(53, 107, 'emblem'):
        draw_sx_emblem(EmblemPlacement())
    # Only SX letters missing from the donor are stored locally, with its weight
    # expansion. The donor supplies the 4 counter, S terminals, and fitted slant.
    for style, letters in json.loads(Path(__file__).with_name('48sx-nameplate-outlines.json').read_text()).items():
        outlines()[style].update(letters)
    with f.artwork(53, 172, 'model'):
        for char, bounds in zip('48SX', [(119,159,30,25), (151,159,30,25),
                                         (183,160,31,24), (216,160,34,24)]):
            draw_nameplate_text(f, char, *bounds, 'white', style='pioneer')
    with f.artwork(992, 172, 'description'):
        for word, bounds in [('SCIENTIFIC', (530,159,179,25)), ('EXPANDABLE', (717,159,212,26))]:
            draw_nameplate_text(f, word, *bounds, 'white', style='pioneer-caption')
add('compact-group none')
lcd_block = src.split('Lcd\n')[1].split('\nEnd')[0]
lcd_x, lcd_y = coords(lcd_block, 'Offset')
zoom = int(re.search(r'Zoom\s+(\d+)', lcd_block)[1])
add(f'display {lcd_x} {lcd_y} {131*zoom} {64*zoom} lcd #141410')
add('matrix 131 64')

keys = sorted(read_blocks(src, 'Button'))
# Both keyboards use the approved SX cap printing and alphabet. Read their
# registration from the same master, independently of the GX hit rectangles.
sx_keys = dict(keys)
sx_image = image
if args.gx:
    sx_kml = (source / 'real48sx-xxxl.kml').read_text(encoding='cp1252')
    sx_keys = dict(read_blocks(sx_kml, 'Button'))
    sx_image = np.asarray(Image.open(source / 'real48sx-xxxl.png').convert('RGB'), dtype=int)
ann_font = TTFont(donor / 'real42s-adaptive-annunciators-regular.ttf')
em = ann_font['head'].unitsPerEm
cap = ann_font['glyf'][ann_font.getBestCmap()[ord('H')]].yMax
# Fit the shared masters inside the original lit sprite bounds. Glyph space
# has positive y upwards, while the Pioneer paths and SX artwork use y down.
def annunciator_outline(code, mask):
    if code in (5, 6):
        return trace(mask)  # SX-specific hourglass and I/O mark
    shape = RecordingPen()
    if code in (1, 2):
        shape = shift_legend.outline(right=code == 2)
    elif code == 3:
        # Fit a smooth outline directly to the lit SX sprite. Its broader
        # curves need fewer control points than the small hourglass and I/O.
        return trace(mask, corner=1.2, tolerance=0.7)
    else:
        master, _ = outline(ann_font, '\ue124')
        master.draw(TransformPen(shape, (1, 0, 0, -1, 0, 0)), ann_font['glyf'])
    bounds = BoundsPen(None)
    shape.replay(bounds)
    left, top, right, bottom = bounds.bounds
    ys, xs = np.nonzero(mask)
    width, height = np.ptp(xs) + 1, np.ptp(ys) + 1
    sx = sy = min(width / (right-left), height / (bottom-top))
    fit = (Transform().translate(xs.min() + width/2, ys.min() + height/2)
           .scale(sx, sy).translate(-(left+right)/2, -(top+bottom)/2))
    fitted = RecordingPen()
    shape.replay(TransformPen(fitted, fit))
    return fitted


for code, block in read_blocks(src, 'Annunciator'):
    x,y = coords(block,'Offset')
    w,h = coords(block,'Size')
    char = chr(0xe120 + code)
    # Even-width centring keeps the shared alpha on its sprite origin at 1x.
    sprite_w = w
    if code == 3:
        w += w % 2
    if not args.gx:
        mask = ink((*coords(block, 'Down'), sprite_w, h), 'dark')
        pen = annunciator_outline(code, mask)
        glyph = TTGlyphPen(None)
        # Resolve the first four outlines to one font unit. Preserve the original
        # conversion tolerance for the hourglass and I/O sprites.
        tolerance = 1 / 40 if code <= 4 else 1
        pen.replay(Cu2QuPen(TransformPen(glyph,(40,0,0,-40,0,(cap+h*40)/2)),tolerance))
        glyph = glyph.glyph()
        glyph.recalcBounds(ann_font['glyf'])
        set_glyph(ann_font, char, glyph, (w*40, glyph.xMin))
    add(f'annunciator {code} {x} {y} {w} {h} {em/40:g} "{char}"')
regular = skin / f'{prefix}-heros-regular.ttf'
if args.gx:
    # Both models use the six approved SX annunciator masters at this size.
    shutil.copyfile(sx_skin / 'real48sx-adaptive-heros-regular.ttf', regular)
else:
    size_annunciators(ann_font, sx_master=True)
    ann_font.recalcTimestamp = False
    ann_font.save(regular)

# Each KML button has up to two legends, in orange then blue.
shifts = {
    21: ('PRINT',''), 22: ('I/O',''), 23: ('MODES',''), 24: ('MEMORY',''),
    25: ('LIBRARY',''), 26: ('PREV',''), 31: ('UP','HOME'), 32: ('DEF','RCL'),
    33: ('→Q','→NUM'), 34: ('GRAPH',''), 35: ('REVIEW',''), 36: ('SWAP',''),
    41: ('ASIN','∂'), 42: ('ACOS','∫'), 43: ('ATAN','Σ'), 44: ('x²','x-root-y'),
    45: ('10ˣ','LOG'), 46: ('eˣ','LN'), 51: ('EQUATION','MATRIX'),
    52: ('EDIT','VISIT'), 53: ('2D','3D'), 54: ('PURGE',''), 55: ('DROP','CLR'),
    61: ('USR','ENTRY'), 62: ('SOLVE',''), 63: ('PLOT',''), 64: ('ALGEBRA',''),
    65: ('( )','#'), 72: ('TIME',''), 73: ('STAT',''), 74: ('UNITS',''),
    75: ('[ ]','_'), 82: ('RAD','POLAR'), 83: ('STACK','ARG'), 84: ('CMD','MENU'),
    85: ('≪ ≫','double quotes'), 91: ('CONT','OFF'), 92: ('=','→'),
    93: (',','return'), 94: ('π','angle'), 95: ('{ }','::'),
}
backed = {21,22,23,24,25,62,63,64,72,73,74}
primary_text = {
    21:'MTH', 22:'PRG', 23:'CST', 24:'VAR', 25:'▲', 26:'NXT',
    31:"'", 32:'STO', 33:'EVAL', 34:'◀', 35:'▼', 36:'▶',
    41:'SIN', 42:'COS', 43:'TAN', 44:'\ue11b',
    51:'ENTER', 53:'EEX', 54:'DEL', 55:'←',
    61:ALPHA, 62:'7', 63:'8', 64:'9', 65:'÷',
    72:'4', 73:'5', 74:'6', 75:'×', 82:'1', 83:'2', 84:'3', 85:'−',
    91:'ON', 92:'0', 93:'•', 94:'SPC', 95:'+',
}

# Separated ink boxes preserve the SX's baselines and spacing for composites.
# The root with a y comes directly from the 32SII generator. The return
# reuses the Pioneer backspace with the SX's short vertical tail.
SPECIAL = {
    '→Q': [('→',385,1176,19,12), ('Q',410,1169,17,21)],
    '→NUM': [('→',438,1175,20,13), ('NUM',462,1170,51,21)],
    'x²': [('\ue118',548,1322,22,19), ('2',576,1311,10,17)],
    'x-root-y': [('\ue103',604,1307,22,17), ('root-y',622,1314,40,27)],
    '10ˣ': [('10',699,1321,23,20), ('\ue118',725,1315,16,14)],
    'eˣ': [(POWER_E,859,1323,18,18), ('\ue118',881,1313,17,14)],
    '( )': [('(',841,1618,9,23), (')',873,1618,8,23)],
    '[ ]': [('[',841,1772,9,21), (']',872,1773,8,20)],
    '≪ ≫': [('≪',826,1924,26,18), ('≫',860,1925,26,17)],
    'double quotes': [('″',904,1921,12,14), ('″',933,1922,13,12)],
    'return': [('←',529,2079,32,14), ('stem',557,2078,4,9)],
    '{ }': [('{',833,2071,11,23), ('}',866,2071,11,23)],
    '::': [(':',903,2074,7,20), (':',932,2075,7,19)],
}


def legend(box, label, color, baseline):
    if label in SPECIAL:
        for glyph, x, y, w, h in SPECIAL[label]:
            if glyph == 'root-y':
                draw_path(f, root_y, Transform().translate(x,y).scale(w,h), color, (x+w/2,y+h/2))
            elif glyph == ':':
                for dot_y in (y, y+h-w):
                    rect(x, dot_y, w, w, 'fill ' + color, w/2)
            elif glyph == 'stem':
                rect(x,y,w,h,'fill ' + color)
            else:
                print_in_box(glyph,(x,y,w,h),color)
    elif label:
        x,y,w,h = ink_bounds(box,color)
        if label == '∫':
            gx.draw_integral(f, medium, x+w/2, baseline, color)
        elif label in ('∂','Σ','#','_','=','→',',','π','angle'):
            print_in_box({'angle':'∠', ',':'\ue119'}.get(label,label),(x,y,w,h),color)
        else:
            # The 42S shift capitals all share one cap height and width scale.
            cap = outline(medium, 'H')[0].yMax
            em = 20 * .88 * medium['head'].unitsPerEm / cap
            f.text(label,x+w/2,y+h/2,w,20,color,'medium',em=em,yscale=1/.88)


if args.gx:
    gx.numeric_panels(f)

for code, block in keys:
    # All five HP 48s have the same keys: the SX's, on the GX too.
    x,y = coords(sx_keys[code],'Offset')
    w,h = coords(sx_keys[code],'Size')
    # Where the key is in this model's own photo (the GX's differs by a few units), and how
    # far the shared table moves it from there. The print is placed against the former and
    # then moved with the key.
    own_x = coords(block,'Offset')[0]
    own_w = 118 if args.gx and 11 <= code <= 16 else coords(block,'Size')[0]
    own_mid = own_x + own_w/2
    move = x + w/2 - own_mid
    if move == int(move):
        move = int(move)        # whole moves leave whole coordinates whole
    # The menu row needs less repaint margin above it and abuts the
    # shortened Compact gap. Keep its lower margin and all hit boxes.
    above = 10 if code < 20 else 28
    cover = f' cover {x-3} {y-above} {w+6} {h+above+27} travel -5' if code < 100 else ''
    if code in (107,108):
        add(f'compact-group edge{code}')
    add(f'key {code} {x} {y} {w} {h}{cover}')
    if code in (107,108):
        add('compact-group none')
    if code >= 100:
        continue
    # Each GX lip takes its highlight from the material directly around it.
    lip = well_finish
    if args.gx and code < 20:
        lip = 'gradient #252e34 #4a565f'
    elif args.gx and code in gx.PANEL_KEYS:
        lip = 'gradient #232b30 #424e56'
    rect(x+1,y+2,w-2,h-1,lip,17)
    rect(x+3,y+3,w-6,h-5,'fill #0d0b0a',16)
    # The renderer applies travel to the complete pressed cap and its legend.
    # All caps, the white menu keys included, have the same plain finish.
    rest = 2
    cap_y = y + rest
    sx, sy = coords(sx_keys[code], 'Offset')
    sw, sh = coords(sx_keys[code], 'Size')
    for state in (0,1):
        when = f'when key {code} {state} '
        rect(x+9,cap_y+7,w-18,h-17,cap_rim,14,when)
        rect(x+12,cap_y+11,w-24,h-26,cap_face,11,when)
        rect(x+13,cap_y+11,w-26,8,'gradient #5e5e5ea0 #5e5e5e00',4,when)
        rect(x+12,cap_y+15,13,h-35,'gradient #02020270 #02020200 horizontal',6,when)
        rect(x+w-25,cap_y+15,11,h-36,'gradient #99999900 #99999942 horizontal',5,when)
        if code < 20:
            rect(x+20,cap_y+18,w-40,h-42,'fill white',8,when)
            continue
        start = len(f.lines)
        if code in (71,81):
            # The four photographed fields measure 73–75 by 51–53 pixels.
            shift_legend.draw_key(f, draw_path, x+23, y+(19 if code==71 else 17), 75, 52,
                                  code == 81, left_shift if code == 71 else right_shift,
                                  '#202a28' if args.gx else '#202020', when)
            centre_print(start, w/2 - (23 + 75/2))
            continue
        # The horizontal extent of the photographed ink, to centre it on the key.
        if code == 45:
            ink_span = 730, 758+23
        elif code == 46:
            ink_span = 886-12/2, 922.5+23/2
        elif code == 52:
            ink_span = 418, 461+21
        with f.artwork(x + w/2, y + h/2, 'primary'):
            if code == 45:
                print_in_box(POWER_Y,(730,1383+rest,24,31),'white',when=when)
                print_in_box('\ue118',(758,1374+rest,23,22),'white',when=when)
            elif code == 46:
                # Stagger 1 and x around the Voyager slash as on the 42S.
                for tt, char, cx, cy, w_ink, h_ink in (
                    (medium, '1', 886,1388,12,26), (bold_voyager, '\ue107', 904,1395.5,26,41),
                    (voyager, '\ue103', 922.5,1404.5,23,23),
                ):
                    fit_glyph(f,tt,char,cx,cy+rest,w_ink,h_ink,'white',when)
            elif code == 52:
                fit_glyph(f,bold_voyager,'\ue107',450,1548.5+rest,24,31,'white',when)
                for glyph, box in [('+',(418,1532+rest,21,22)), ('−',(461,1552+rest,21,5))]:
                    print_in_box(glyph,box,'white',when=when)
            else:
                label = primary_text[code]
                weight = 'bold' if label.isascii() and label.isalpha() else 'medium'
                bx,by,bw,bh = ink_bounds((sx+12,sy+12,sw-24,sh-28),'white',sx_image)
                by += rest
                ink_span = bx, bx+bw
                if label in ("'", '÷', '×', '−', '+'):
                    # The 42S fits the Heros operator outlines directly. Large
                    # font em boxes would overlap neighboring key repaint areas.
                    fit_glyph(f,medium,label,bx+bw/2,by+bh/2,bw,bh,'white',when)
                else:
                    print_in_box(label,(bx,by,bw,bh),'white',weight,when)
                if label == 'NXT':
                    restyle(label, NXT_MIDDLE[model])
                elif label == 'ON':
                    restyle(label)
        if code != 26:      # NXT is already placed
            # DEL is a plain word on a plain cap: centred even where the GX's photo
            # has it further off than CENTRING.
            centre_print(start, own_mid - (ink_span[0]+ink_span[1])/2,
                         limit=2*CENTRING if code == 54 else CENTRING)
            shift_print(start, move, keep=('#', 'stretch-anchor'))     # the cap's anchor stays
        if isinstance(move, float) and move:     # written like the print moved with it
            f.lines[start:] = [re.sub(r'^(stretch-anchor )(\d+)( )', r'\1\2.0\3', line)
                               for line in f.lines[start:]]
    around = len(f.lines)     # the print around the key
    if 11 <= code <= 46 or code in (52,53):
        letter = chr(ord('A') + (code//10-1)*6 + code%10-1) if code < 50 else ('Y' if code==52 else 'Z')
        bx, by, bw, bh = ink_bounds((sx+sw, sy+sh-40, 33, 42), 'white', sx_image)
        add(f'text {bx+bw/2:g} {by+bh/2:g} 21 white center medium yscale 1.35 "{letter}"')
    start = len(f.lines)
    if args.gx:
        gx.shift_legends(f, code, y, ink_bounds, medium, root_y)
    elif code in shifts:
        # Adjacent columns have 152 or 185 design pixels of pitch.
        extra = 13 if code<60 else 14
        box=(x-extra,y-48,w+2*extra,43)
        for label, color in zip(shifts[code], ('orange', 'blue')):
            if not label:
                continue
            left, top, width, height = ink_bounds(box, color)
            with f.artwork(left + width/2, top + height/2):
                if code in backed and color == 'orange':
                    rect(left+(width-w-6)/2, top+height/2-14, w+6, 28, 'fill #383536', 4)
                legend(box, label, color, y-14)
    centre_print(start, -SHIFT_OFFSET[model].get(code, 0), anchors=True)
    shift_print(around, move)
if args.gx:
    # CANCEL sits one unit left of the ON key.
    start = len(f.lines)
    print_in_box('CANCEL', ink_bounds((75,2197,135,40), 'white'), 'white')
    centre_print(start, 2)     # and one more with the ON key, as above
else:
    # LAST groups STACK, ARG, CMD and MENU; ATTN is printed below ON. The
    # bracket sits 2.5 units right of the middle of keys 2 and 3.
    start = len(f.lines)
    with f.artwork(613, 1908):
        print_in_box('LAST',(590,1900,45,16),'white')
        for x in (429,649):
            rect(x,1906,148,2,'fill white')
        for x in (429,795):
            rect(x,1906,2,11,'fill white')
    centre_print(start, -2.5, anchors=True)
    print_in_box('ATTN',(115,2204,58,19),'white')
add('compact 54 195 939 2041')
add('compact-move edge107 54 0')
add('compact-move edge108 -52 0')
add('compact-hide nameplate')
add('compact-hide separator')
add('compact-collapse y 750 132')
(skin / f'{prefix}.face').write_text('\n'.join(f.lines)+'\n',encoding='utf-8')

for name in ('GUST-FONT-LICENSE.txt','LPPL-1.3c.txt','README-TeX-Gyre-Heros.txt'):
    shutil.copyfile(donor / name, skin / name)
shutil.copyfile(f'{font_master}-heros-bold.ttf',skin / f'{prefix}-heros-bold.ttf')
write_scripts(source, skin, photo, prefix, src, model)
layout.finish()
