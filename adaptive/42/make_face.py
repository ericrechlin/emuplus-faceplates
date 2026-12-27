#!/usr/bin/env python3
"""Generate the Emu42 clamshell skins from Eric Rechlin's realcalcs/42 directory.

python3 adaptive/42/make_face.py REALCALCS/42 NONPAREIL/tools EMU71_COMMA_FONT

Needs fontTools and the dependencies of Nonpareil's face_fonts.py.
"""
from contextlib import contextmanager
import argparse
import re
from functools import lru_cache
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree

from fontTools.misc.transform import Identity
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from make_fonts import (BUSINESS_RECIPROCAL, EXCHANGE, MIRRORED_BACKSPACE,
                        PRIMARY_ALPHA, SHIFT_EM, make_fonts)
import layout
from nameplate import draw_nameplate_text

HERE = layout.stage()
FULL = (1552, 1288)
COMPACT = (38, 260, 1480, 992)
HINGE = (690, 174)
NAMEPLATE = (897, 42, 606, 187)
CHART_PANEL = (36, 34, 650, 521)


def clamshell_fonts(directory):
    name = directory.name.removesuffix('-xl')
    return {weight: f'{name}-adaptive-heros-{weight}.ttf' for weight in ('regular', 'bold', 'medium')}


FONTS = clamshell_fonts(HERE / 'real28s-xl')

# One row per physical row. The first six LCD targets have invisible hit areas.
RIGHT_28S = (
    (11, ['', '', '', '', '', ''], ['INS', 'DEL', '▲', '▼', '◀', '▶']),
    (21, ['', 'four-way', 'TRIG', 'SOLV', 'USER', 'NEXT'], ['', 'MODE', 'LOGS', 'PLOT', 'CUSTOM', 'PREV']),
    (31, ['ENTER', 'CHS', 'EEX', 'DROP', '←'], ['EDIT', 'VIEW ↑', 'VIEW ↓', 'ROLL', 'SWAP']),
    (41, ["'", '7', '8', '9', '÷'], ['VISIT', 'COMMAND', 'UNDO', 'LAST', '\ue117']),
    (51, ['STO', '4', '5', '6', '×'], ['RCL', 'PURGE', '∫', 'd/d\ue118', '^']),
    (61, ['EVAL', '1', '2', '3', '−'], ['→NUM', 'CONT', '%', '%CH', '\ue11b']),
    (71, ['ON', '0', '•', '\ue119', '+'], ['OFF', 'CLEAR', 'π', 'CONVERT', '\ue103²']),
)
LEFT_28S = (
    (111, list('ABCDEF'), ['ARRAY', 'BINARY', 'COMPLX', 'STRING', 'LIST', 'REAL']),
    (121, list('GHIJKL'), ['STACK', 'STORE', 'MEMORY', 'ALGBRA', 'STAT', 'PRINT']),
    (131, list('MNOPQR'), ['CONTRL', 'BRANCH', 'TEST', '', 'CATALOG', 'UNITS']),
    (141, list('STUVWX'), ['≤', '≥', '→', 'Σ', '°', 'μ']),
    (151, list('YZ#{[('), ['<', '>', '″', '}', ']', ')']),
    (161, ['SPACE', '≪', '=', 'LC', PRIMARY_ALPHA], ['NEWLINE', '≫', '≠', '?', 'MENUS']),
)
RIGHT_19BII = (
    (11, ['', '', '', '', '', ''], ['', '', '', '', '', '']),
    (21, ['', 'STO', 'RCL', 'DISP', 'PRNT', 'EXIT'], ['', '', '', 'MODES', 'PRINTER', 'MAIN']),
    (31, ['INPUT', '+/−', '(', ')', '←'], ['CLEAR DATA', 'E', 'R↓', EXCHANGE, 'CLEAR']),
    (41, ['↑', '7', '8', '9', '÷'], ['', '', '', '', BUSINESS_RECIPROCAL]),
    (51, ['↓', '4', '5', '6', '×'], ['', '', '', '', '^']),
    (61, ['%', '1', '2', '3', '−'], ['MATH', '', '', '', '\ue11b']),
    (71, ['ON', '0', '•', '=', '+'], ['', 'MEM', 'SHOW', 'LAST', '\ue103²']),
)
LEFT_19BII = (
    (111, list('ABCDEF'), list('ÄÃÇØÆÅ')),
    (121, list('GHIJKL'), list(';°{}[]')),
    (131, list('MNOPQR'), ['∠', 'Ñ', 'Ö', '~', "'", '″']),
    (141, list('STUVWX'), list('@&Ü!/*')),
    (151, list('YZ?$#:'), list('<>¿£,.')),
    (161, ['SPACE', 'INS', 'DEL', '←', '→'], ['Σ', '', '', '⇤', '⇥']),
)
WHITE_SHIFTS = {22, 23, 24, 25, *range(111, 117), *range(121, 127), 131, 132, 133}
BURGUNDY_EXCEPTIONS = WHITE_SHIFTS | {11, 12, 45, 55, 65, 73, 75}
LARGER_BUSINESS_SHIFTS = {
    111: 1.24, 112: 1.24, 113: 1.30, 116: 1.35,
    121: 1.24, 122: 1.45, 123: 1.24, 124: 1.24, 125: 1.24, 126: 1.24,
    132: 1.24, 133: 1.28, 134: 1.24, 135: 1.24,
    141: 1.22, 143: 1.28, 144: 1.24, 145: 1.24,
    153: 1.24, 155: 1.45, 156: 2.10, 161: 1.24,
}
CATALOG_EM = 17.277
BUSINESS_KEY_EM = 16.993  # LAST and CLEAR
MODELS = {
    '28s': (RIGHT_28S + LEFT_28S, 'keyb28.kmi'),
    '19bii': (RIGHT_19BII + LEFT_19BII, 'keyb19.kmi'),
}
LCD_LEGENDS = ('\ue110', '\ue111', '\ue112', '\ue113', '\ue114', '(2π)', '\ue116')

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
            re.findall(rf'^{kind}\s+(\d+)[^\n]*\n(.*?)^End[ \t]*(?:#[^\n]*)?$', script, re.M | re.S)]


def coords(block, name):
    match = re.search(rf'^\s*{name}[ \t]+(\d+)[ \t]+(\d+)', block, re.M)
    return tuple(map(int, match.groups()))


@lru_cache
def font(weight, directory=HERE / 'real28s-xl'):
    return TTFont(directory / clamshell_fonts(directory)[weight])


class Face:
    def __init__(self, fonts=HERE / 'real28s-xl'):
        self.fonts = fonts
        self.lines = []
        self.anchor = None

    @contextmanager
    def artwork(self, x, y, role='legend', *, compact_x=None):
        """Scale every primitive of this printed component about one design point."""
        if self.anchor is not None:
            # A composed label owns its sub-glyphs, including tracked chart text.
            yield
            return
        self.anchor = (x, y)
        self.add(f'# artwork {role}')
        compact = '' if compact_x is None else f' compact-x {compact_x}'
        self.add(f'stretch-anchor {x} {y}{compact}')
        try:
            yield
        finally:
            self.add('stretch-anchor none')
            self.anchor = None

    def add(self, line):
        self.lines.append(line)

    def rect(self, x, y, w, h, paint, radius=0, when=''):
        rounding = f' radius {radius:g}' if radius else ''
        self.add(f'{when}rect {x:g} {y:g} {w:g} {h:g}{rounding} {paint}')

    def text(self, message, cx, cy, w, h, color, weight='bold', when='', shrink=1, em=None, yscale=1, *, fit_height=False, left_edge=False):
        if not message:
            return
        tt = font(weight, self.fonts)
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
        if fit_height:
            yscale = max(yscale, h * (x1 - x0) / (w * (y1 - y0)))
        scale = min(h / ((y1 - y0) * yscale), w / (x1 - x0), 1.12 * h / (cap * yscale))
        scale = em / tt["head"].unitsPerEm if em is not None else scale * shrink
        x = cx - scale * (x0 + x1 - pen) / 2
        if left_edge:
            x = cx - scale * (x0 - pen / 2)
        y = cy - scale * yscale * (cap - y0 - y1) / 2
        style = '' if weight == 'regular' else ' ' + weight
        if yscale != 1:
            style += f' yscale {yscale:g}'
        self.add(f'{when}text {x:.3f} {y:.3f} {scale * tt["head"].unitsPerEm:.3f} '
                 f'{color} center{style} "{message}"')

    def chart_text(self, message, x, y, weight='bold', align='left', tracking=CHART_TRACKING, size=CHART_EM, color='chart'):
        """A common em and baseline, with tracking measured in design pixels."""
        if not message:
            return
        tt = font(weight, self.fonts)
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
        with self.artwork(round(x, 3), y):
            for char in message:
                if char != ' ':
                    self.add(f'text {x:.3f} {y:g} {size:g} {color} left{style}{anchor} "{char}"')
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
SHEEN = ' texture sheen 9 2 4201'


def draw_case(f, model, directory, international):
    def neutral(match):
        # Preserve the moulded shading around RGB 36 and retain any alpha suffix.
        rgb = bytes.fromhex(match[1])
        level = round((.299 * rgb[0] + .587 * rgb[1] + .114 * rgb[2]) * .5)
        return '#' + f'{level:02x}' * 3

    def case_paint(paint):
        return re.sub(r'#([0-9a-f]{6})', neutral, paint) if international else paint

    def case_rect(x, y, w, h, paint, radius):
        f.rect(x, y, w, h, case_paint(paint) + GRAIN, radius)

    def flat_rect(x, y, w, h, paint, radius):
        f.rect(x, y, w, h, case_paint(paint), radius)

    f.add('''face 1
size 1552 1288
stretch-rounding exact
aspect free
color dark #100e0c
color white #edece1
color red #793f4b
color chart #acafa5
color lcd #a8c0b0
background #7f7f7f''')
    for weight, filename in clamshell_fonts(directory).items():
        f.add(f'font {weight} "{filename}"')
    # Keep the moulded shading on the smooth rails and hinge ends. Add grain
    # inside the exposed hinge and insert boundaries in full-face coordinates.
    flat_rect(7, 0, 766, 1288, 'gradient #514c48 #322d29', 27)
    flat_rect(0, 9, 772, 1275, 'gradient #67635f #0b0908 horizontal', 24)
    flat_rect(778, 0, 774, 1288, 'gradient #36332e #514c48 horizontal', 24)
    flat_rect(784, 7, 762, 1275, 'gradient #0d0a08 #514b47 horizontal', 20)
    flat_rect(802, 12, 60, 1261, 'gradient #2b2524 #4b4646 horizontal', 9)
    flat_rect(695, 8, 69, 1265, 'gradient #524a48 #292521 horizontal', 9)
    flat_rect(702, 151, 160, 974, 'fill #1a1714', 7)
    case_rect(702, 152, 156, 970, 'fill #1a1714', 7)
    for x, width, shade in (
        (709, 30, 'gradient #110e0d #383434 horizontal'),
        (738, 26, 'gradient #514b47 #100d0b horizontal'),
        (764, 20, 'gradient #3f3a38 #494543 horizontal'),
        (784, 25, 'gradient #160f0e #0b0808 horizontal'),
        (808, 22, 'gradient #514b46 #251e1b horizontal'),
        (830, 24, 'gradient #12100e #27221d horizontal'),
    ):
        case_rect(x, 157, width, 961, shade, 5)
    # The chart insert and the nameplate retain their International palette.
    flat_rect(21, 11, 678, 551, 'fill #171511', 15)
    case_rect(39, 38, 638, 524, 'fill #171511', 0)
    flat_rect(*CHART_PANEL, 'gradient #302e2b #4a4748', 3)
    flat_rect(39, 39, 644, 66, 'gradient #13120f #3c3a3900', 3)
    flat_rect(15, 555, 675, 724, 'gradient #211b19 #080705', 16)
    case_rect(39, 555, 638, 16, 'gradient #211b19 #201b19', 0)
    flat_rect(24, 565, 659, 702, 'gradient #615952 #2b231c', 12)
    case_rect(39, 565, 638, 6, 'gradient #615952 #615952', 0)
    flat_rect(30, 574, 648, 684, 'fill #6a6760', 6)
    flat_rect(38, 1254, 635, 5, 'gradient #656059 #2d2822', 2)
    left = 'gradient #969792 #a6a7a0' if model == '28s' else 'gradient #48464a #4b494c'
    f.rect(37, 570, 638, 683, left, 3)
    flat_rect(862, 9, 678, 563, 'gradient #514c4d #100e09', 12)
    # The screen panel and the band above the keys retain the grain.
    # Its narrow outside rim and the keyboard surround are smooth.
    case_rect(881, 16, 651, 545, 'gradient #504b4c #110f0a', 0)
    flat_rect(872, 16, 656, 524, 'gradient #494649 #504b4b', 10)
    case_rect(881, 16, 647, 524, 'gradient #494649 #504b4b', 10)
    flat_rect(878, 17, 642, 3, 'fill #675f5b', 1)
    case_rect(881, 17, 639, 3, 'fill #675f5b', 1)
    flat_rect(872, 507, 656, 32, 'gradient #524c4d00 #201c14', 5)
    flat_rect(*NAMEPLATE, 'fill #272520', 11)
    flat_rect(900, 45, 600, 181, 'gradient #4f4b4f #494649', 9)
    case_rect(894, 275, 612, 230, 'fill #302c20', 9)
    f.polygon(case_paint('#1c1a10') + GRAIN, (897, 278), (1502, 278), (1484, 307), (913, 307))
    f.polygon(case_paint('#575253') + GRAIN, (897, 503), (1501, 503), (1483, 484), (916, 484))
    f.rect(913, 298, 572, 192, 'fill lcd', 12)
    flat_rect(861, 551, 676, 720, 'gradient #0c0a07 #494442', 11)
    case_rect(881, 551, 638, 21, 'gradient #0c0a07 #0e0c09', 0)
    flat_rect(877, 568, 644, 687, 'fill #524e47', 3)
    case_rect(881, 568, 638, 4, 'fill #524e47', 0)
    right = 'gradient #90918b #9b9c96' if model == '28s' else 'gradient #4b494d #4d4b4e'
    edge = 'gradient #74746c #92938e' if model == '28s' else 'gradient #373639 #4b494d'
    f.rect(881, 572, 637, 680, right, 2)
    f.rect(882, 573, 634, 25, edge, 1)


def draw_chart(f):
    f.add('compact-group chart')
    for x, y, w, h, tab in ((73, 133, 580, 212, 84),
                             (73, 389, 580, 35, 118),
                             (73, 468, 580, 59, 152)):
        f.rect(x, y, w, h, 'fill #626164', 11)
        f.rect(x, y - 28, tab, 48, 'fill #626164', 11)
        for rule in (298, 417):
            f.rect(rule, y, 9, h, 'fill #434142')
    example_font = font('medium')
    space = example_font.getBestCmap()[ord(' ')]
    advance = example_font['hmtx'].metrics[space][0]
    example_indent = CHART_EM * advance / example_font['head'].unitsPerEm + CHART_TRACKING
    for text, x in (('Object Type', 178), ('Symbol', 356), ('Example', 537 + example_indent)):
        f.chart_text(text, x, 74, align='center', size=27)
    for y, kind, symbol, example in CHART:
        f.chart_text(kind, 86, y, tracking=0.9 if kind == 'Binary Integer' else CHART_TRACKING)
        if len(symbol) == 2:
            left, right = symbol
            with f.artwork(355, y):
                f.chart_text(left, 329, y, align='center')
                f.chart_text(right, 383, y, align='center')
        else:
            f.chart_text(symbol, 355, y, align='center')
        tracking = {'Complex Number': 2.35, 'Program': 1}.get(kind, CHART_TRACKING)
        f.chart_text(example, 429 + example_indent, y, 'medium', tracking=tracking)
    f.add('compact-group none')



def draw_business_chart(f):
    f.add('compact-group chart')
    for x, y, w, h, tab, title in (
        (62, 81, 595, 113, 161, 'MAIN MENU'),
        (62, 222, 595, 94, 200, 'CLEAR'),
        (62, 348, 595, 64, 243, 'DISPLAY CONTRAST'),
        (62, 443, 595, 94, 286, 'OTHER'),
    ):
        f.rect(x, y, w, h, 'fill #656367', 9)
        f.rect(x, y - 23, tab, 43, 'fill #656367', 9)
        f.chart_text(title, 76, y - 4)
    for x, label, first, second in (
        (117, 'FIN', 'Finance', ''), (216, 'BUS', 'Business', ''),
        (313, 'SUM', 'Statistics', ''), (411, 'TIME', 'Clock &', 'Appts'),
        (508, 'SOLVE', 'Custom', 'Menus'), (605, 'TEXT', 'Text', 'Lists'),
    ):
        business_chip(f, x, 102, label, 'screen')
        caption_x = {'Business': x - 2, 'Statistics': x + 2}.get(first, x)
        f.chart_text(first, caption_x, 131, align='center', tracking=0)
        f.chart_text(second, x, 152, align='center', tracking=0)
    for y, caption, label in (
        (176, 'Return to Main Menu', 'MAIN'),
        (243, 'Display & Data', 'CLEAR DATA'),
        (271, 'Calculator Line', 'CLEAR'),
        (462, 'Math Menu', 'MATH'),
        (519, 'Set Language to English', 'MODES'),
    ):
        f.chart_text(caption, 76, y + 1)
        f.rect(359, y - 10, 33, 20, 'fill #e4b889', 2)
        f.chart_text(label, 415, y + 1, color='#e4b889')
    f.chart_text('Individual Character', 76, 300)
    business_chip(f, 375, 299, '←')
    for y, caption, sign in ((367, 'Darker', '+'), (395, 'Lighter', '−')):
        f.chart_text(caption, 76, y + 1)
        f.chart_text('Hold Down', 226, y + 1)
        business_chip(f, 375, y, 'ON')
        f.chart_text('While Pressing', 415, y + 1, tracking=.05)
        business_chip(f, 604, y, sign)
    f.chart_text('Change # Decimal Places', 76, 492, tracking=.30)
    for x, label, style in ((375, 'DISP', 'key'), (449, 'FIX', 'screen'), (604, 'INPUT', 'key')):
        business_chip(f, x, 491, label, style)
    f.chart_text('#Digits', 494, 492)
    business_chip(f, 531, 519, 'INTL', 'screen')
    business_chip(f, 606, 519, 'ENG', 'screen')
    f.add('compact-group none')


LANGUAGE_CHART = (
    ('Set the Language', 'Return to Main Menu', 'ENG'),
    ('Wählen der Sprache', 'Rückkehr zum Hauptmenü', 'D'),
    ('Escoger el idioma', 'Regresar al menú principal', 'E'),
    ('Choisissez une langue', 'Revenez au menu principal', 'F'),
    ('Scelta della lingua', 'Ritorno al menu principale', 'I'),
    ('Selecionar o Idioma', 'Retornar ao Menu Principal', 'P'),
)


def draw_language_chart(f):
    f.add('compact-group chart')
    for row, (choose, back, language) in enumerate(LANGUAGE_CHART):
        y = 58 + row * 81
        f.rect(62, y, 595, 73, 'fill #656367', 9)
        for offset, caption, command in ((20, choose, 'MODES'), (51, back, 'MAIN')):
            cy = y + offset
            f.chart_text(caption, 74, cy + 1, tracking=.15, size=20)
            f.rect(363, cy - 10, 33, 20, 'fill #e4b889', 2)
            f.chart_text(command, 405, cy + 1, color='#e4b889')
        business_chip(f, 531, y + 20, 'INTL', 'screen')
        business_chip(f, 606, y + 20, language, 'screen')
    f.add('compact-group none')


def business_chip(f, x, y, label, style='key'):
    with f.artwork(x, y):
        if style == 'screen':
            half_width = 42 if label == 'SOLVE' else 35
            f.rect(x - half_width, y - 10, 2 * half_width, 20, 'fill #3e3d42', 1)
            f.text(label, x, y, 66, 13, 'chart', em=CHART_EM)
        else:
            half_width = 32 if label in ('DISP', 'INPUT') else 30
            f.rect(x - half_width, y - 10, 2 * half_width, 20, 'fill #a9aaa3', 1)
            f.rect(x - half_width + 2, y - 8, 2 * half_width - 4, 16, 'fill #656367')
            if label in ('ON', 'DISP', 'INPUT'):
                f.text(label, x, y, 55, 13, 'chart')
            else:
                f.text(label, x, y, 2 * half_width - 8, 13, 'chart', 'regular', em=CHART_EM)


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


def draw_logo(f, model):
    f.add('compact-group nameplate')
    svg = ElementTree.parse(HERE / 'hp-logo-1979-wordmark.svg').getroot()
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C', 'qCurveTo': 'Q'}
    ink = '#bebfb4'
    left, _, width, _ = NAMEPLATE
    compact_left, _, compact_width, _ = CHART_PANEL
    transform = Identity.translate(936, 79).scale(.300, .282)
    with f.artwork(left, 100, 'emblem', compact_x=compact_left):
        for path in svg_paths(svg, transform):
            f.path(((operations[op], points) for op, points in path if op != 'closePath'),
                   ink, (936, 79))

    if model == '28s':
        with f.artwork(left, 197, 'model', compact_x=compact_left):
            draw_nameplate_text(f, '28S', 937, 186, 82, 21, ink, style='model')
        with f.artwork(left + width, 197, 'description', compact_x=compact_left + compact_width):
            draw_nameplate_text(f, 'ADVANCED', 1300.5, 161, 157, 20, ink)
            draw_nameplate_text(f, 'SCIENTIFIC CALCULATOR', 1119.5, 187.5, 338, 21.5, ink)
    else:
        with f.artwork(left, 197, 'model', compact_x=compact_left):
            draw_nameplate_text(f, '19B', 941.5, 187.5, 77, 21, ink, style='business')
            nameplate_roman_two(f, 1023, 188, ink)
        with f.artwork(left + width, 197, 'description', compact_x=compact_left + compact_width):
            draw_nameplate_text(f, 'BUSINESS CONSULTANT', 1096.5, 188, 339, 21, ink)
            nameplate_roman_two(f, 1440, 188.5, ink)
    f.add('compact-group none')


def nameplate_roman_two(f, x, y, ink, scale=1):
    # Continuous top and bottom bars with two parallel slanted uprights.
    for points in (
        ((4, 0), (24, 0), (23.4, 1.9), (3.4, 1.9)),
        ((.6, 18.4), (20.6, 18.4), (20, 20.3), (0, 20.3)),
        ((8.2, 1.9), (10.6, 1.9), (6.2, 18.4), (3.8, 18.4)),
        ((17.8, 1.9), (20.2, 1.9), (15.8, 18.4), (13.4, 18.4)),
    ):
        f.path((('M' if i == 0 else 'L', ((x + scale * dx, y + scale * dy),))
                for i, (dx, dy) in enumerate(points)), ink, (x, y))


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


def draw_key_well(f, x, y, w, h, scale=1, radius=None, rim="gradient #77736b #46433e"):
    radius = 5 * scale if radius is None else radius
    f.rect(x - 3 * scale, y - 3 * scale, w + 6 * scale, h + 9 * scale,
           rim, radius)
    f.rect(x - scale, y - scale, w + 2 * scale, h + 5 * scale,
           'fill #100f0e', radius)


def draw_key_cap(f, x, y, w, h, palette, when, scale=1, radius=None):
    radius = 7 * scale if radius is None else radius
    top, glint, left, right, front = palette
    bevel = 18 * scale
    f.rect(x + 4 * scale, y + 5 * scale, w - 8 * scale, h - 6 * scale,
           'fill ' + top, radius, when)
    f.rect(x + 6 * scale, y + 6 * scale, w - 12 * scale, 4 * scale,
           f'gradient {glint} {top}', 2 * scale, when)
    f.rect(x + 5 * scale, y + 11 * scale, 3 * scale, h - 17 * scale,
           'fill ' + left, scale, when)
    f.rect(x + w - 8 * scale, y + 11 * scale, 3 * scale, h - 17 * scale,
           'fill ' + right, scale, when)
    f.rect(x + 6 * scale, y + h - bevel - 2 * scale, w - 12 * scale, bevel,
           'fill ' + front, 4 * scale, when)
    return x + w / 2, y + (h - bevel) / 2 + scale


def draw_keys(f, buttons, model, international=False):
    legends = {start + i: (cap, shifted) for start, caps, shifts in MODELS[model][0]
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
        draw_key_well(f, x, y, w, h)
        light = 11 <= code <= 16 or 42 <= code <= 75 and code % 10 > 1 or code == 26
        if light:
            top, glint, left, right, front, ink = ('#d2d1c8','#e6e5d8','#9d9a91','#b9b7ac','#9a978e','#252423')
        elif code == 21:
            top, glint, left, right, front, ink = (
                ('#78373a','#8e5050','#4d2322','#6f3833','#561c15','white') if model == '28s'
                else ('#f0bd88','#ffd9a8','#a66f4c','#dca375','#be875b','white'))
        elif international:
            top, glint, left, right, front, ink = ('#111111','#393939','#080808','#252525','#1c1c1c','white')
        else:
            top, glint, left, right, front, ink = ('#585350','#716b64','#35312d','#69645b','#403c34','white')
        for state in (0, 1):
            when = f'when key {code} {state} '
            cx, cy = draw_key_cap(f, x, y, w, h, (top, glint, left, right, front), when)
            with f.artwork(cx, cy):
                if cap == 'four-way':
                    for char, dx, dy in (('▲', 0, -5.75), ('▼', 0, 5.75), ('◀', -11.1, 0), ('▶', 11.1, 0)):
                        draw_triangle(f, char, cx + dx, cy + dy, 7.1, 8.8 if dy else 10.5, ink, when)
                else:
                    numpad = len(cap) == 1 and light
                    primary = MIRRORED_BACKSPACE if model == '19bii' and code == 165 else cap
                    f.text(primary, cx, cy, w - 14,
                           25 if numpad else 21 if code in (31, 71, 161) else 20,
                           ink, 'regular' if cap.isdecimal() else 'medium', when,
                           shrink=.9 * 1.2 if cap in ('÷', '×', '−', '+') else .9,
                           em=({'←': 24.691, MIRRORED_BACKSPACE: 24.691, '≪': 21.5,
                                '\ue119': 25.85, '=': 27.654 * 1.3, PRIMARY_ALPHA: 27.654}.get(primary)))
        with f.artwork(x + w / 2, y - 12):
            if shifted in TRIANGLES:
                draw_triangle(f, shifted, x + w / 2, y - 12, 12, 11, 'white')
            else:
                box = model == '28s' and code in WHITE_SHIFTS
                if box:
                    f.rect(x + w / 2 - 42, y - 22, 84, 19, 'fill #d1d0c4', 2)
                color = '#d6ae91' if model == '19bii' else 'white' if 11 <= code <= 16 else 'red'
                width, height = (74, 13) if box else (w + 14, 13 if model == '19bii' else 15)
                if shifted == '→':
                    height = 20
                if code in (11, 12):
                    height = 12
                em = {'VIEW ↑': SHIFT_EM, 'VIEW ↓': SHIFT_EM, '\ue117': SHIFT_EM, BUSINESS_RECIPROCAL: SHIFT_EM,
                      'd/d\ue118': 20.027, '\ue103²': 20.747,
                      '°': 23.045 * 1.4 if model == '28s' else 25, '″': CHART_EM}
                size = em.get(shifted)
                shrink = 1
                if model == '28s':
                    if code in (136, 161, 165):
                        size = CATALOG_EM
                    elif code == 162 or code < 100 and code not in BURGUNDY_EXCEPTIONS:
                        shrink = .88
                else:
                    shrink = LARGER_BUSINESS_SHIFTS.get(code, 1)
                    if shifted == EXCHANGE:
                        clear = font('medium')
                        cap_height = clear['glyf'][clear.getBestCmap()[ord('H')]].yMax
                        # The 12C's x is 577 units tall in its 1000-unit em.
                        size = BUSINESS_KEY_EM * cap_height / 577
                if size is not None:
                    size *= shrink
                f.text(shifted, x + w / 2, y - 12, width, height, color,
                       'medium', shrink=shrink, em=size)
    if model == '28s':
        f.text('PROGRAM', 212, 805, 65, 10, 'red')
        f.add('line 80 806 172 806 2 red')
        f.add('line 250 806 342 806 2 red')
        f.text('ATTN', 966, 1224, 61, 15, 'white')
    else:
        f.text('ENTER', 1308, 1230, 78, 15, 'white', em=BUSINESS_KEY_EM)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('nonpareil_tools', type=Path)
    parser.add_argument('emu71_comma_font', type=Path)
    args = parser.parse_args()

    used = {c for rows, _ in MODELS.values() for _, caps, shifts in rows
            for label in caps + shifts for c in label}
    for _, kind, symbol, example in CHART:
        used.update(kind + ''.join(symbol) + example)
    used.update('Object TypeSymbolExamplePROGRAMATTNH ' + ''.join(LCD_LEGENDS))
    used.update('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789&')
    used.update('!#%+−' + MIRRORED_BACKSPACE)
    first = HERE / 'real28s-xl'
    first.mkdir(exist_ok=True)
    make_fonts(args.nonpareil_tools, args.emu71_comma_font, first, FONTS, used - TRIANGLES.keys())

    for model, (_, keyboard) in MODELS.items():
        write_skin(args.reference, model, keyboard, first)


    directory = HERE / 'real19bii-international-xl'
    directory.mkdir(exist_ok=True)
    accents = {c for row in LANGUAGE_CHART for label in row for c in label}
    make_fonts(args.nonpareil_tools, args.emu71_comma_font, directory, clamshell_fonts(directory),
               (used | accents) - TRIANGLES.keys())
    write_skin(args.reference, '19bii', 'keyb19.kmi', directory, international=True)


def write_skin(reference, model, keyboard, fonts, *, international=False):
    edition = model + '-international' if international else model
    name = f'real{edition}-adaptive'
    photo = f'real{model}-xl'
    directory = HERE / f'real{edition}-xl'
    directory.mkdir(exist_ok=True)
    photo_kml = reference / f'{photo}.kml'
    src = photo_kml.read_text(encoding='cp1252')
    assert re.search(r'^\s*Zoom\s+4\s*$', src, re.M)
    buttons = {code: (*coords(block, 'Offset'), *coords(block, 'Size'))
               for code, block in read_blocks(src, 'Button')}
    annunciators = [(code, *coords(block, 'Offset'), *coords(block, 'Size'))
                    for code, block in read_blocks(src, 'Annunciator')]
    lcd = re.search(r'^Lcd\n(.*?)^End', src, re.M | re.S)[1]
    lx, ly = coords(lcd, 'Offset')

    f = Face(fonts)
    draw_case(f, model, directory, international)
    if model == '28s':
        draw_chart(f)
    elif international:
        draw_language_chart(f)
    else:
        draw_business_chart(f)
    draw_logo(f, model)
    f.add(f'display {lx} {ly} 548 128 lcd #141410')
    f.add('matrix 137 32')
    for (code, x, y, w, h), label in zip(annunciators, LCD_LEGENDS, strict=True):
        style = '24 bold' if code == 6 else '25'
        f.add(f'annunciator {code} {x} {y} {w} {h} {style} "{label}"')
    draw_keys(f, buttons, model, international)
    f.add('compact %d %d %d %d' % COMPACT)
    f.add('compact-hide chart')
    # Put the complete nameplate in the middle of the empty left panel.
    f.add('compact-move nameplate -835 304')
    f.add('compact-collapse x %d %d' % HINGE)
    (directory / f'{name}.face').write_text('\n'.join(f.lines) + '\n', encoding='utf-8')
    write_kml(src, directory, name, photo, model, keyboard, lcd,
              model_title='19BII International' if international else None)
    if international:
        for filename in (keyboard, '19bii.ico'):
            copyfile(reference / filename, directory / filename)
        for filename in ('GUST-FONT-LICENSE.txt', 'LPPL-1.3c.txt', 'README-TeX-Gyre-Heros.txt'):
            copyfile(HERE / photo / filename, directory / filename)
        return

    (directory / photo_kml.name).write_bytes(photo_kml_bytes(photo_kml.read_bytes(), model.upper()))
    dependencies = {f'{photo}.png', f'{model}.ico'}
    if model != '28s':  # Keep the maintained national keyboard scripts.
        dependencies.add(keyboard)
        dependencies.update(re.findall(r'^[ \t]*Include "([^"]+)"',
                                       (reference / keyboard).read_text(encoding='cp1252'), re.M))
    for filename in dependencies:
        copyfile(reference / filename, directory / filename)
    if directory != fonts:
        for weight, filename in clamshell_fonts(directory).items():
            copyfile(fonts / clamshell_fonts(fonts)[weight], directory / filename)


HYPHENATED_MODELS = {'10B', '14B', '17B', '20S', '21S', '22S', '27S', '28S', '32S', '42S'}


def skin_title(model_title, style):
    # Follow the emulator's model list, including editions like HP-14B 50th Anniversary.
    separator = '-' if model_title.split()[0] in HYPHENATED_MODELS else ' '
    return f"Eric's Real HP{separator}{model_title}, {style}"


def photo_kml_bytes(script, model_title):
    if model_title.split()[0] in {'14B', '22S', '32S', '32SII'}:
        # The resizable window uses the top left pixel as the transparent
        # color. Include the white row above the minus, down triangle and
        # six chevrons. Move both origins up so the ink stays in place.
        def pad(match):
            size, height, offset, y, down, row = match.groups()
            return b'%s%d%s%d%s%d' % (size, int(height) + 1, offset, int(y) - 1, down, int(row) - 1)

        sprites = (rb'(Size (?:40|36|38) )(12|40|69)(\r?\n\tOffset \d+ )(\d+)'
                   rb'(\r?\n\tDown (?:736|8|1105) )(2570|2512)\b')
        script, count = re.subn(sprites, pad, script)
        assert count == 8, model_title
    original = f'"Eric\'s Real HP {model_title}"'.encode('cp1252')
    assert script.count(original) == 1, model_title
    title = skin_title(model_title, 'Photo')
    return script.replace(original, f'"{title}"'.encode('cp1252'))


def write_kml(src, directory, name, photo, model, keyboard, lcd, *, compact=True,
              model_title=None):
    glob = re.search(r'^Global\n(.*?)^End', src, re.M | re.S)[1]
    glob = re.sub(r'^\s*Title[^\n]*\n', '', glob, flags=re.M)
    glob = glob.replace(f'Bitmap   "{photo}.png"', f'Face     "{name}.face"')
    (directory / f'{name}-global.kmi').write_text(glob, encoding='cp1252')
    lcd = re.sub(r'^[ \t]*(Offset|Zoom)[^\n]*\n', '', lcd, flags=re.M)
    body = ['Lcd\n' + lcd + 'End\n']
    for code, block in read_blocks(src, 'Button'):
        commands = re.sub(r'^[ \t]*(Offset|Size|Down)[^\n]*\n', '', block, flags=re.M)
        body.append(f'Button {code:02d}\n{commands}End\n')
    body.append(f'Include "{keyboard}"\n')
    (directory / f'{name}-body.kmi').write_text('\n'.join(body), encoding='cp1252')
    model_title = model_title or model.upper()
    variants = [('', 'Adaptive', '')]
    if compact:
        variants.append(('-compact', 'Adaptive (Compact)', '\tCompact\n'))
    for suffix, style, option in variants:
        title = skin_title(model_title, style)
        (directory / f'{name}{suffix}.kml').write_text(
            f"Global\n\tTitle \"{title}\"\n"
            f'\tInclude "{name}-global.kmi"\n' + option +
            f'End\n\nInclude "{name}-body.kmi"\n', encoding='cp1252')


if __name__ == '__main__':
    main()
    layout.finish()
