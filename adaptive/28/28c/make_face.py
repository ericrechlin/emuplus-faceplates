#!/usr/bin/env python3
"""Generate the Adaptive face and KMLs with fontTools and the checked-in assets.

python3 make_face.py --text-only OUTPUT_DIRECTORY

To also import the Photo skin and rebuild fonts from external sources, use

python3 make_face.py REALCALCS/28 NONPAREIL/tools EMU71_COMMA_FONT

The full build also needs the dependencies of Nonpareil's face_fonts.py.
"""
import argparse
import re
from contextlib import contextmanager
import sys
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree

from fontTools.misc.transform import Identity
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from make_fonts import PRIMARY_ALPHA, SHIFT_EM, make_fonts

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import layout

HERE = layout.stage() / 'real28c-xl'
FULL = (1552, 1288)
COMPACT = (38, 260, 1480, 992)
HINGE = (690, 174)
LCD = (926, 350, 548, 128)
LCD_TEXT = ('\ue110', '\ue111', '\ue112', '\ue113', '\ue114', '(2π)', '\ue116')
FONTS = {weight: f'real28c-adaptive-heros-{weight}.ttf' for weight in ('regular', 'bold', 'medium')}

# One row per physical row. The first six LCD targets have invisible hit areas.
RIGHT = (
    (11, ['', '', '', '', '', ''], ['INS', 'DEL', '▲', '▼', '◀', '▶']),
    (21, ['', 'four-way', 'TRIG', 'SOLV', 'USER', 'NEXT'], ['', 'MODE', 'LOGS', 'STAT', 'PLOT', 'PREV']),
    (31, ['ENTER', 'CHS', 'EEX', 'DROP', '←'], ['EDIT', 'VIEW ↑', 'VIEW ↓', 'ROLL', 'SWAP']),
    (41, ["'", '7', '8', '9', '÷'], ['VISIT', 'COMMAND', 'UNDO', 'LAST', '\ue117']),
    (51, ['STO', '4', '5', '6', '×'], ['RCL', 'PURGE', '∫', 'd/d\ue118', '^']),
    (61, ['EVAL', '1', '2', '3', '−'], ['→NUM', 'CONT', '%', '%CH', '√']),
    (71, ['ON', '0', '•', '\ue119', '+'], ['OFF', 'CLEAR', 'π', 'CONVERT', '\ue103²']),
)
LEFT = (
    (111, list('ABCDEF'), ['ARRAY', 'BINARY', 'CMPLX', 'STRING', 'LIST', 'REAL']),
    (121, list('GHIJKL'), ['STACK', 'STORE', '', 'ALGEBRA', '', 'PRINT']),
    (131, list('MNOPQR'), ['CTRL', 'BRANCH', 'TEST', '', 'CATALOG', 'UNITS']),
    (141, list('STUVWX'), ['≤', '≥', '→', 'Σ', '°', 'μ']),
    (151, list('YZ#{[('), ['<', '>', '″', '}', ']', ')']),
    (161, ['SPACE', '≪', '=', 'LC', PRIMARY_ALPHA], ['NEWLINE', '≫', '≠', '?', '\ue112 LOCK']),
)
CHART_EM = 21
CHART_TRACKING = 0.55
CHART = (
    (121, 'Data', '', ''),
    (149, 'Real Number', '', '1.23456E-25'),
    (175, 'Complex Number', '()', '(123.45, 678.90)'),
    (198, 'Binary Integer', '#', '#123AB'),
    (224, 'String', '″″', '″RESULT″'),
    (249, 'Vector', '[]', '[1.23 4.56 7.89]'),
    (274, 'Matrix', ('[[', ']]'), '[[1.23 4.56]'),
    (298, '', '', ' [6.54 3.21]]'),
    (325, 'List', '{}', '{1.23 ″ABC″ #45}'),
    (380, 'Names', '', ''),
    (407, 'Name', "''", "'CALC'"),
    (460, 'Procedures', '', ''),
    (486, 'Program', '≪≫', '≪ DUP  +  SWAP ≫'),
    (511, 'Algebraic', "''", "'X + 2 * Y = Z'"),
)


def read_blocks(script, kind):
    return [(int(code), body) for code, body in
            re.findall(rf'^{kind}\s+(\d+)[^\n]*\n(.*?)^End[ \t]*$', script, re.M | re.S)]


def coords(block, name):
    match = re.search(rf'^\s*{name}[ \t]+(\d+)[ \t]+(\d+)', block, re.M)
    return tuple(map(int, match.groups()))


class Face:
    def __init__(self, assets):
        self.assets = assets
        self.fonts = {weight: TTFont(assets / name) for weight, name in FONTS.items()}
        self.lines = []

    def add(self, line):
        self.lines.append(line)

    @contextmanager
    def artwork(self, x, y, role='legend', compact_x=None):
        self.add(f'# artwork {role}')
        self.add(f'stretch-anchor {x:g} {y:g}' + (f' compact {compact_x:g} {y:g}' if compact_x is not None else ''))
        yield
        self.add('stretch-anchor none')

    def rect(self, x, y, w, h, paint, radius=0, when=''):
        rounding = f' radius {radius:g}' if radius else ''
        self.add(f'{when}rect {x:g} {y:g} {w:g} {h:g}{rounding} {paint}')

    def text(self, message, cx, cy, w, h, color, weight='bold', when='', shrink=1, em=None):
        if not message:
            return
        tt = self.fonts[weight]
        cmap, advances, glyf = tt.getBestCmap(), tt['hmtx'].metrics, tt['glyf']
        pen, bounds = 0, []
        for char in message:
            name = cmap[ord(char)]
            glyph = glyf[name]
            advance, bearing = advances[name]
            if glyph.numberOfContours:
                bounds.append((pen + bearing, glyph.yMin,
                               pen + bearing + glyph.xMax - glyph.xMin, glyph.yMax))
            pen += advance
        x0 = min(box[0] for box in bounds)
        y0 = min(box[1] for box in bounds)
        x1 = max(box[2] for box in bounds)
        y1 = max(box[3] for box in bounds)
        cap = glyf[cmap[ord('H')]].yMax
        scale = min(h / (y1 - y0), w / (x1 - x0), 1.12 * h / cap)
        scale = em / tt["head"].unitsPerEm if em is not None else scale * shrink
        x = cx - scale * (x0 + x1 - pen) / 2
        y = cy - scale * (cap - y0 - y1) / 2
        style = '' if weight == 'regular' else ' ' + weight
        self.add(f'{when}text {x:.3f} {y:.3f} {scale * tt["head"].unitsPerEm:.3f} '
                 f'{color} center{style} "{message}"')

    def chart_text(self, message, x, y, weight='bold', align='left', tracking=CHART_TRACKING, size=CHART_EM):
        """A common em and baseline, with tracking measured in design pixels."""
        if not message:
            return
        tt = self.fonts[weight]
        cmap, advances, glyf = tt.getBestCmap(), tt['hmtx'].metrics, tt['glyf']
        scale = size / tt['head'].unitsPerEm
        first = advances[cmap[ord(message[0])]][1]
        last = glyf[cmap[ord(message[-1])]]
        width = sum(advances[cmap[ord(c)]][0] * scale for c in message[:-1])
        width += (advances[cmap[ord(message[-1])]][1] + last.xMax - last.xMin - first) * scale
        width += tracking * (len(message) - 1)
        x -= first * scale + {'left': 0, 'center': width / 2, 'right': width}[align]
        style = '' if weight == 'regular' else ' ' + weight
        anchor = f' uniform {x:.3f} {y:g}'
        for char in message:
            if char != ' ':
                self.add(f'text {x:.3f} {y:g} {size:g} chart left{style}{anchor} "{char}"')
            x += advances[cmap[ord(char)]][0] * scale + tracking


    def path(self, commands, paint, anchor=None, when=''):
        line = f'{when}path {paint}'
        if anchor:
            line += f' uniform {anchor[0]} {anchor[1]}'
        for op, points in commands:
            if len(line.split()) + 1 + 2 * len(points) > 60:
                self.add(line)
                line = 'path+'
            line += ' ' + op + ''.join(f' {x:.2f} {y:.2f}' for x, y in points)
        self.add(line)

    def polygon(self, paint, *points):
        self.path((('M' if i == 0 else 'L', (point,)) for i, point in enumerate(points)), paint)


GRAIN = ' texture grain 22 6 5917 adaptive'


def draw_case(f):
    f.add('''face 1
size 1552 1288
aspect free
color dark #100e0c
color white #edece1
color red #793f4b
color chart #acafa5
color lcd #a8c0b0
background #7f7f7f''')
    for weight, filename in FONTS.items():
        f.add(f'font {weight} "{filename}"')
    f.rect(7, 0, 766, 1288, 'gradient #514c48 #322d29', 27)
    f.rect(0, 9, 772, 1275, 'gradient #67635f #0b0908 horizontal', 24)
    f.rect(778, 0, 774, 1288, 'gradient #36332e #514c48 horizontal', 24)
    f.rect(784, 7, 762, 1275, 'gradient #0d0a08 #514b47 horizontal', 20)
    f.rect(802, 12, 60, 1261, 'gradient #2b2524 #4b4646 horizontal', 9)
    f.rect(695, 8, 69, 1265, 'gradient #524a48 #292521 horizontal', 9)
    f.rect(702, 151, 160, 974, 'fill #1a1714', 7)
    f.rect(702, 152, 156, 970, 'fill #1a1714' + GRAIN, 7)
    for x, width, shade in (
        (709, 30, 'gradient #110e0d #383434 horizontal'),
        (738, 26, 'gradient #514b47 #100d0b horizontal'),
        (764, 20, 'gradient #3f3a38 #494543 horizontal'),
        (784, 25, 'gradient #160f0e #0b0808 horizontal'),
        (808, 22, 'gradient #514b46 #251e1b horizontal'),
        (830, 24, 'gradient #12100e #27221d horizontal'),
    ):
        f.rect(x, 157, width, 961, shade + GRAIN, 5)
    # Keep the chart rim smooth and the narrow ledge above the keys grained.
    f.rect(21, 11, 678, 551, 'fill #171511', 15)
    f.rect(39, 38, 638, 524, 'fill #171511' + GRAIN)
    f.rect(36, 34, 650, 521, 'gradient #302e2b #4a4748', 3)
    f.rect(39, 39, 644, 66, 'gradient #13120f #3c3a3900', 3)
    f.rect(15, 555, 675, 724, 'gradient #211b19 #080705', 16)
    f.rect(39, 555, 638, 16, 'gradient #211b19 #201b19' + GRAIN)
    f.rect(24, 565, 659, 702, 'gradient #615952 #2b231c', 12)
    f.rect(39, 565, 638, 6, 'fill #615952' + GRAIN)
    f.rect(30, 574, 648, 684, 'fill #6a6760', 6)
    f.rect(38, 1254, 635, 5, 'gradient #656059 #2d2822', 2)
    f.rect(37, 570, 638, 683, 'gradient #969792 #a6a7a0', 3)
    f.rect(862, 9, 678, 563, 'gradient #514c4d #100e09', 12)
    # Keep grain on the screen panel and the band above the keys.
    f.rect(881, 16, 651, 545, 'gradient #504b4c #110f0a' + GRAIN)
    f.rect(872, 16, 656, 524, 'gradient #494649 #504b4b', 10)
    f.rect(878, 17, 642, 3, 'fill #675f5b', 1)
    f.rect(872, 507, 656, 32, 'gradient #524c4d00 #201c14', 5)
    # Paint the inset over the smooth surround so the translucent lip
    # keeps its original rounded corners at the outside edge.
    f.rect(881, 16, 647, 524, 'gradient #494649 #504b4b' + GRAIN, 10)
    f.rect(881, 17, 639, 3, 'fill #675f5b' + GRAIN, 1)
    f.rect(881, 507, 647, 32, 'gradient #524c4d00 #201c14' + GRAIN, 5)
    f.rect(897, 42, 606, 187, 'fill #272520', 11)
    f.rect(900, 45, 600, 181, 'gradient #4f4b4f #494649', 9)
    f.rect(894, 275, 612, 230, 'fill #302c20' + GRAIN, 9)
    f.polygon('#1c1a10' + GRAIN, (897, 278), (1502, 278), (1484, 307), (913, 307))
    f.polygon('#575253' + GRAIN, (897, 503), (1501, 503), (1483, 484), (916, 484))
    f.rect(913, 298, 572, 192, 'fill lcd', 12)
    f.rect(861, 551, 676, 720, 'gradient #0c0a07 #494442', 11)
    f.rect(881, 551, 638, 21, 'gradient #0c0a07 #0e0c09' + GRAIN)
    f.rect(877, 568, 644, 687, 'fill #524e47', 3)
    f.rect(881, 568, 638, 4, 'fill #524e47' + GRAIN)
    f.rect(881, 572, 637, 680, 'gradient #90918b #9b9c96', 2)
    f.rect(882, 573, 634, 25, 'gradient #74746c #92938e', 1)


def draw_chart(f):
    f.add('compact-group chart')
    for x, y, w, h, tab in ((73, 133, 580, 212, 84),
                             (73, 389, 580, 35, 118),
                             (73, 468, 580, 59, 152)):
        f.rect(x, y, w, h, 'fill #626164', 11)
        f.rect(x, y - 28, tab, 48, 'fill #626164', 11)
        for rule in (298, 417):
            f.rect(rule, y, 9, h, 'fill #434142')
    example_font = f.fonts['medium']
    space = example_font.getBestCmap()[ord(' ')]
    advance = example_font['hmtx'].metrics[space][0]
    example_indent = CHART_EM * advance / example_font['head'].unitsPerEm + CHART_TRACKING
    for text, x in (('Object Type', 178), ('Symbol', 356), ('Example', 537 + example_indent)):
        with f.artwork(x, 74):
            f.chart_text(text, x, 74, align='center', size=27)
    for y, kind, symbol, example in CHART:
        with f.artwork(86, y):
            f.chart_text(kind, 86, y, tracking=0.9 if kind == 'Binary Integer' else CHART_TRACKING)
        with f.artwork(355, y):
            if len(symbol) == 2:
                left, right = symbol
                f.chart_text(left, 329, y, align='center')
                f.chart_text(right, 383, y, align='center')
            else:
                f.chart_text(symbol, 355, y, align='center')
        tracking = {'Complex Number': 2.35, 'Program': 1}.get(kind, CHART_TRACKING)
        with f.artwork(429 + example_indent, y):
            f.chart_text(example, 429 + example_indent, y, 'medium', tracking=tracking)
    f.add('compact-group none')


def svg_paths(element, transform):
    attr = element.get('transform')
    if attr:
        operation, args = attr.rstrip(')').split('(')
        values = tuple(map(float, args.split()))
        transform = (transform.translate(*values) if operation == 'translate'
                     else transform.transform(values))
    tag = element.tag.rsplit('}', 1)[-1]
    if tag == 'path':
        pen = RecordingPen()
        parse_path(element.attrib['d'], TransformPen(pen, transform))
        yield pen.value
    elif tag == 'polygon':
        values = iter(map(float, element.attrib['points'].split()))
        points = [transform.transformPoint(point) for point in zip(values, values)]
        yield [('moveTo', (points[0],)), *[('lineTo', (point,)) for point in points[1:]]]
    for child in element:
        yield from svg_paths(child, transform)


def draw_logo(f):
    f.add('compact-group nameplate')
    svg = ElementTree.parse(f.assets / 'hp-logo-1979-wordmark.svg').getroot()
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    ink = '#a5aa9e'
    transform = Identity.translate(1113, 80).scale(.300, .282)
    with f.artwork(1503, 100, 'emblem', compact_x=686 + 930):
        for path in svg_paths(svg, transform):
            f.path(((operations[op], points) for op, points in path if op != 'closePath'),
                   ink, (1220, 100))
    # The numeral and letter strokes are the printed designation's own
    # wide, low lettering. Cubic curves keep the shoulders continuous.
    lettering = (
        'M 0 14 V 12 C 0 4 5 0 13 0 H 28 C 37 0 42 4 42 12 '
        'C 42 21 35 24 25 25 L 13 26 C 6 27 4 29 4 34 H 42 V 38 '
        'H 0 V 34 C 0 26 5 23 13 22 L 25 21 C 34 20 38 18 38 12 '
        'C 38 6 34 4 28 4 H 13 C 7 4 4 6 4 12 V 14 Z',
        'M 13 0 H 29 C 38 0 42 4 42 11 C 42 15 40 18 36 19 '
        'C 41 21 43 24 43 28 C 43 35 38 38 29 38 H 13 '
        'C 4 38 0 35 0 28 C 0 24 2 21 7 19 C 3 18 1 15 1 11 '
        'C 1 4 5 0 13 0 Z '
        'M 13 4 C 7 4 5 6 5 11 C 5 15 7 17 13 17 H 29 '
        'C 35 17 38 15 38 11 C 38 6 35 4 29 4 Z '
        'M 13 21 C 6 21 4 24 4 28 C 4 32 7 34 13 34 H 29 '
        'C 36 34 39 32 39 28 C 39 24 36 21 29 21 Z',
        'M 42 12 H 38 C 37 6 34 4 28 4 H 14 C 7 4 4 7 4 14 '
        'V 24 C 4 31 7 34 14 34 H 28 C 35 34 38 31 38 26 H 42 '
        'C 42 34 37 38 28 38 H 14 C 5 38 0 34 0 24 '
        'V 14 C 0 5 5 0 14 0 H 28 C 37 0 41 4 42 12 Z',
    )
    with f.artwork(1503, 102, 'model', compact_x=686 + 930):
        for x, outline in zip((1350, 1391, 1434), lettering):
            pen = RecordingPen()
            parse_path(outline, TransformPen(pen, Identity.translate(x, 87).scale(.91, .79)))
            f.path(((operations[op], points) for op, points in pen.value if op != 'closePath'),
                   ink, (1409, 102))
    f.add('compact-group none')


TRIANGLES = {
    '▲': ((0, -1), (1, 1), (-1, 1)),
    '▼': ((0, 1), (-1, -1), (1, -1)),
    '◀': ((-1, 0), (1, -1), (1, 1)),
    '▶': ((1, 0), (-1, 1), (-1, -1)),
}


def draw_triangle(f, char, x, y, width, height, paint, when=''):
    if char in '◀▶':
        width, height = height, width
    points = [(x + dx * width / 2, y + dy * height / 2) for dx, dy in TRIANGLES[char]]
    f.path((('M' if i == 0 else 'L', (p,)) for i, p in enumerate(points)),
           paint, (x, y), when)


def draw_keys(f, buttons):
    legends = {start + i: (cap, shifted) for start, caps, shifts in RIGHT + LEFT
               for i, (cap, shifted) in enumerate(zip(caps, shifts))}
    assert set(buttons) == set(legends) | set(range(1, 7))
    for code, (x, y, w, h) in buttons.items():
        if code < 10:
            f.add(f'key {code} {x} {y} {w} {h}')
            continue
        cap, shifted = legends[code]
        f.add(f'\n# Button {code}: {cap or shifted or "Shift"}')
        f.add(f'key {code} {x} {y} {w} {h} cover {x-10} {y-38} {w+20} {h+61}')
        # The body well stays fixed. Raised caps have a top glint, separately shaded
        # left and right edges, and a bevel cut across the front.
        f.rect(x - 3, y - 3, w + 6, h + 9, 'gradient #77736b #46433e', 5)
        f.rect(x - 1, y - 1, w + 2, h + 5, 'fill #100f0e', 5)
        light = 11 <= code <= 16 or 42 <= code <= 75 and code % 10 > 1 or code == 26
        if light:
            top, glint, left, right, front, ink = ('#d2d1c8','#e6e5d8','#9d9a91','#b9b7ac','#9a978e','#252423')
        elif code == 21:
            top, glint, left, right, front, ink = ('#78373a','#8e5050','#4d2322','#6f3833','#561c15','white')
        else:
            top, glint, left, right, front, ink = ('#585350','#716b64','#35312d','#69645b','#403c34','white')
        for state in (0, 1):
            when = f'when key {code} {state} '
            bevel = 18
            f.rect(x + 4, y + 5, w - 8, h - 6, 'fill ' + top, 7, when)
            f.rect(x + 6, y + 6, w - 12, 4, f'gradient {glint} {top}', 2, when)
            f.rect(x + 5, y + 11, 3, h - 17, 'fill ' + left, 1, when)
            f.rect(x + w - 8, y + 11, 3, h - 17, 'fill ' + right, 1, when)
            f.rect(x + 6, y + h - bevel - 2, w - 12, bevel,
                   'fill ' + front, 4, when)
            cx, cy = x + w / 2, y + (h - bevel) / 2 + 1
            with f.artwork(x + w / 2, y + h / 2, 'primary'):
                if code == 22:
                    for char, dx, dy in (('▲', 0, -5.75), ('▼', 0, 5.75), ('◀', -11.1, 0), ('▶', 11.1, 0)):
                        draw_triangle(f, char, cx + dx, cy + dy, 7.1, 8.8 if dy else 10.5, ink, when)
                else:
                    numpad = len(cap) == 1 and light
                    f.text(cap, cx, cy, w - 14,
                           25 if numpad else 21 if code in (31, 71, 161) else 20,
                           ink, 'regular' if cap.isdecimal() else 'medium', when,
                           shrink=.9 * 1.2 if cap in ('÷', '×', '−', '+') else .9,
                           em={35: 24.691, 74: 25.85, 163: 27.654 * 1.3, 165: 27.654}.get(code))
        with f.artwork(x + w / 2, y - 12):
            if shifted in TRIANGLES:
                draw_triangle(f, shifted, x + w / 2, y - 12, 12, 11, 'white')
            else:
                f.text(shifted, x + w / 2, y - 12, w + (22 if len(shifted) > 5 else 14),
                       20 if code == 143 else 15, 'white' if 11 <= code <= 16 else 'red', 'medium',
                       em={32: SHIFT_EM, 33: SHIFT_EM, 45: SHIFT_EM, 54: 20.027, 75: 20.747,
                           132: SHIFT_EM, 145: 23.045 * 1.4, 153: CHART_EM, 165: 19.506}.get(code))
    with f.artwork(215, 805):
        f.text('PROGRAM', 215, 805, 65, 10, 'red')
        f.add('line 84 821 84 803 2 red')
        f.add('line 84 803 175 803 2 red')
        f.add('line 253 803 348 803 2 red')
        f.add('line 348 803 348 821 2 red')
    f.text('ATTN', 966, 1224, 61, 15, 'white')


def font_characters():
    used = {c for _, caps, shifts in RIGHT + LEFT for label in caps + shifts for c in label}
    for _, kind, symbol, example in CHART:
        used.update(kind + ''.join(symbol) + example)
    used.update('Object TypeSymbolExamplePROGRAMATTNH ' + ''.join(LCD_TEXT))
    return used - TRIANGLES.keys()


def import_photo(reference):
    photo_kml = reference / 'real28c-xl.kml'
    photo = photo_kml.read_bytes().replace(b'"Eric\'s Real HP 28C"', b'"Eric\'s Real HP-28C, Photo (XL)"', 1)
    (HERE / photo_kml.name).write_bytes(photo)
    copyfile(reference / 'real28c-xl.png', HERE / 'real28c-xl.png')


def read_photo(directory):
    src = (directory / 'real28c-xl.kml').read_text(encoding='cp1252')
    if not re.search(r'^\s*Zoom\s+4\s*$', src, re.M):
        raise ValueError('Expected the Photo skin to use Zoom 4')
    return src


def write_adaptive(src, assets, output):
    output.mkdir(parents=True, exist_ok=True)
    buttons = {}
    for code, block in read_blocks(src, 'Button'):
        buttons[code] = (*coords(block, 'Offset'), *coords(block, 'Size'))
    annunciators = [(code, *coords(block, 'Offset'), *coords(block, 'Size'))
                    for code, block in read_blocks(src, 'Annunciator')]
    f = Face(assets)
    draw_case(f)
    draw_chart(f)
    draw_logo(f)
    f.add('display %d %d %d %d lcd #141410' % LCD)
    f.add('matrix 137 32')
    for (code, x, y, w, h), label in zip(annunciators, LCD_TEXT, strict=True):
        style = '24 bold' if code == 6 else '25'
        f.add(f'annunciator {code} {x} {y} {w} {h} {style} "{label}"')
    draw_keys(f, buttons)
    f.add('compact %d %d %d %d' % COMPACT)
    f.add('compact-hide chart')
    # Center the nameplate ink in the clipped left gray field (38, 260) to (686, 555).
    f.add('compact-move nameplate -930 308')
    f.add('compact-collapse x %d %d' % HINGE)
    (output / 'real28c-adaptive.face').write_text('\n'.join(f.lines) + '\n', encoding='utf-8')
    write_kml(src, output)


def write_kml(src, output):
    glob = re.search(r'^Global\n(.*?)^End', src, re.M | re.S)[1]
    glob = re.sub(r'^\s*Title[^\n]*\n', '', glob, flags=re.M)
    glob = glob.replace('Bitmap   "real28c-xl.png"', 'Face     "real28c-adaptive.face"')
    (output / 'real28c-adaptive-global.kmi').write_text(glob, encoding='cp1252')
    lcd = re.search(r'^Lcd\n(.*?)^End', src, re.M | re.S)[1]
    lcd = re.sub(r'^[ \t]*(Offset|Zoom)[^\n]*\n', '', lcd, flags=re.M)
    body = ['Lcd\n' + lcd + 'End\n']
    for code, block in read_blocks(src, 'Button'):
        commands = re.sub(r'^[ \t]*(Offset|Size|Down)[^\n]*\n', '', block, flags=re.M)
        body.append(f'Button {code:02d}\n{commands}End\n')
    body.append('Include "keyb28.kmi"\n')
    (output / 'real28c-adaptive-body.kmi').write_text('\n'.join(body), encoding='cp1252')
    for suffix, title, option in (('', 'Adaptive', ''), ('-compact', 'Adaptive (Compact)', '\tCompact\n')):
        (output / f'real28c-adaptive{suffix}.kml').write_text(
            f'Global\n\tTitle "Eric\'s Real HP-28C, {title}"\n'
            '\tInclude "real28c-adaptive-global.kmi"\n' + option +
            'End\n\nInclude "real28c-adaptive-body.kmi"\n', encoding='cp1252')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--text-only', type=Path, metavar='OUTPUT_DIRECTORY')
    parser.add_argument('reference', type=Path, nargs='?')
    parser.add_argument('nonpareil_tools', type=Path, nargs='?')
    parser.add_argument('emu71_comma_font', type=Path, nargs='?')
    args = parser.parse_args()
    sources = (args.reference, args.nonpareil_tools, args.emu71_comma_font)
    if args.text_only:
        if any(sources):
            parser.error('--text-only uses the checked-in assets and takes no external sources')
        write_adaptive(read_photo(HERE), HERE, args.text_only)
        return
    if not all(sources):
        parser.error('provide all three source paths or use --text-only OUTPUT_DIRECTORY')
    src = read_photo(args.reference)
    make_fonts(args.nonpareil_tools, args.emu71_comma_font, HERE, FONTS, font_characters())
    write_adaptive(src, HERE, HERE)
    import_photo(args.reference)


if __name__ == '__main__':
    main()
    layout.finish()
