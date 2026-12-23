#!/usr/bin/env python3
"""Draw real71b-adaptive.face: Eric Rechlin's "Real HP 71B" skin (realcalcs/71) as a vector face
for Emu71, from the bitmap real71b-xl.png.

    python3 adaptive/71/make_face.py /path/to/real71b-xl.png [/path/to/real71b-xl.kml]

writes real71b-adaptive.face and real71b-adaptive-full.face in 71b/real71b-adaptive.
Needs Python 3, NumPy, Pillow and fontTools.

What comes from where:

- The geometry is the KML's, transcribed below (SIZE, LCD, BUTTONS, ANNUNCIATORS): with the
  KML's path as the second argument the numbers are checked against it.
- The colours and the shading of the case are measured on the bitmap; where the bitmap shades
  something across, the face draws a gradient.
- Text uses TeX Gyre Heros and Eric Rechlin's keycap glyphs, subset and horizontally
  scaled by make_fonts.py. Position and height are fitted to each legend's bitmap ink.
- The HP mark and wordmark use the 1979 SVG. The asterisk uses a drawn six-spoke outline. The blue cursor symbols
  combine the arrow glyphs with the bitmap’s end bars.

The face uses the shared Saturn extensions to the Nonpareil format (FACE.md): matrix,
annunciators beside the display, numbered as the KML's Annunciator blocks are and with their
weight, when key, compact, and gradients across a shape.
"""
from contextlib import contextmanager
import os
import sys
from functools import lru_cache
from math import cos, radians, sin
from xml.etree import ElementTree

from fontTools.misc.transform import Identity
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

import numpy as np
from PIL import Image

import layout

HERE = str(layout.stage() / 'real71b-adaptive')
CAP = 0.729                                   # TeX Gyre Heros: its cap height, in em

# ---- the KML's geometry (real71b-xl.kml), in design pixels ----------------------------

W, H = 2391, 1219                             # Background: Offset 0 0, Size 2391 1219
LCD = (448, 205, 924, 72)                     # Lcd: Offset 448 205, Zoomxy 7 9: 132 x 8 dots
BUTTONS = {                                   # code: x, y, w, h; how much lower Down is
    401: (157, 1000, 101, 89, 5),
    101: (158, 524, 101, 85, 4), 102: (300, 524, 101, 85, 4), 103: (443, 524, 101, 85, 4),
    104: (586, 524, 101, 85, 4), 105: (728, 524, 101, 85, 4), 106: (870, 525, 101, 84, 4),
    107: (1012, 525, 101, 84, 4), 108: (1155, 525, 101, 84, 4), 109: (1297, 525, 101, 84, 4),
    110: (1441, 524, 101, 84, 4),
    111: (1586, 525, 128, 88, 4), 112: (1759, 524, 128, 88, 4), 113: (1933, 524, 128, 88, 4),
    114: (2107, 524, 128, 88, 4),
    201: (157, 684, 101, 85, 5), 202: (299, 684, 101, 85, 5), 203: (441, 684, 101, 85, 5),
    204: (586, 686, 101, 84, 5), 205: (728, 686, 101, 84, 5), 206: (870, 684, 101, 86, 5),
    207: (1012, 684, 101, 86, 5), 208: (1155, 684, 101, 86, 5), 209: (1297, 684, 101, 86, 5),
    210: (1441, 683, 101, 86, 5),
    211: (1583, 682, 131, 89, 5), 212: (1759, 682, 128, 89, 5), 213: (1934, 682, 128, 89, 5),
    214: (2107, 682, 128, 89, 5),
    301: (157, 842, 101, 85, 5), 302: (299, 842, 101, 85, 5), 303: (441, 842, 101, 85, 5),
    304: (586, 843, 101, 84, 5), 305: (728, 843, 101, 84, 5), 306: (870, 841, 101, 86, 5),
    307: (1012, 841, 101, 86, 5), 308: (1155, 841, 101, 86, 5), 309: (1297, 841, 101, 86, 5),
    310: (1441, 842, 101, 244, 5),
    311: (1584, 842, 130, 88, 5), 312: (1757, 842, 130, 88, 5), 313: (1934, 842, 128, 88, 5),
    314: (2109, 842, 128, 88, 5),
    402: (299, 1001, 101, 89, 4), 403: (441, 1001, 101, 88, 4), 404: (586, 1001, 101, 87, 5),
    405: (728, 1001, 101, 87, 5), 406: (870, 1000, 101, 88, 5), 407: (1012, 1000, 101, 88, 5),
    408: (1155, 1001, 101, 87, 5), 409: (1297, 1001, 101, 87, 5),
    411: (1586, 1001, 128, 88, 4), 412: (1759, 999, 128, 90, 4), 413: (1933, 1000, 128, 88, 4),
    414: (2109, 999, 128, 89, 5),
}
ANNUNCIATORS = {                              # Annunciator N: x, y, w, h, text
    4: (330, 192, 29, 22, '\ue10b'),           # the arrow glyphs are reshaped in make_fonts.py
    5: (330, 217, 43, 25, 'AC'),
    6: (338, 243, 82, 25, 'USER'),
    7: (352, 269, 64, 25, 'RAD'),
    11: (412, 190, 17, 25, 'f'),
    12: (392, 190, 17, 25, 'g'),
    13: (373, 217, 59, 25, 'BAT'),
    20: (1420, 185, 14, 22, '0'), 21: (1421, 207, 11, 22, '1'), 22: (1420, 229, 14, 22, '2'),
    23: (1420, 251, 14, 22, '3'), 24: (1420, 273, 14, 22, '4'),
    28: (1442, 187, 36, 25, '((\u2022))'),
    29: (1487, 190, 29, 22, '\ue108'),
    30: (1437, 214, 88, 25, 'PRGM'), 31: (1439, 241, 80, 25, 'SUSP'), 32: (1439, 267, 81, 25, 'CALC'),
}
ANNUNCIATOR_Y = {                             # LCD positions after spreading the stacks
    4: 178, 11: 168, 12: 168,                 # clear the taller AC BAT row
    5: 205, 13: 205, 7: 281,                 # AC BAT / USER / RAD: 38 px pitch
    20: 173, 21: 201, 23: 257, 24: 285,       # 0–4: 28 px pitch
    28: 173, 29: 178,                         # clear the taller PRGM row; align both arrows
    30: 202, 31: 240.5, 32: 279,             # PRGM / SUSP / CALC: 38.5 px pitch
}
COMPACT = (140, 128, 2110, 1005)
COMPACT_BAND = (361, 118)                     # the blank space and the jog above the keyboard
COMPACT_TOP_SHIFT = 15                       # reveal the top of both rounded frames
COMPACT_READER_SHIFT = -40                   # shorten the card reader by lifting its lower edge

# ---- the legends ------------------------------------------------------------------------

# Eric Rechlin's keycap symbols, as Nonpareil's faces write them (tools/keycap_glyphs.py)
SLASH, PLUS, MINUS = '\ue107', '\ue113', '\ue114'

# Primary legend, gold legend above the key, blue legend below the primary.
# The bitmap's 2 key has a straight double quote, mapped to ″ in make_fonts.py
# because a .face quoted string cannot contain a literal double quote.
KEY_LEGENDS = {
    101: ('Q', 'IF', ''), 102: ('W', 'THEN', ''), 103: ('E', 'ELSE', ''),
    104: ('R', 'FOR', ''), 105: ('T', 'TO', ''), 106: ('Y', 'NEXT', ''),
    107: ('U', 'DEF', ''), 108: ('I', 'KEY', ''), 109: ('O', 'ADD', ''),
    110: ('P', 'LR', ''), 111: ('7', 'PREDV', "'"), 112: ('8', 'MEAN', '{'),
    113: ('9', 'SDEV', '}'), 114: (SLASH, 'SQR', '^'),
    201: ('A', 'CALL', ''), 202: ('S', 'GOSUB', ''), 203: ('D', 'RETURN', ''),
    204: ('F', 'GOTO', ''), 205: ('G', 'INPUT', ''), 206: ('H', 'PRINT', ''),
    207: ('J', 'DISP', ''), 208: ('K', 'DIM', ''), 209: ('L', 'BEEP', ''),
    210: ('=', 'FACT', ';'), 211: ('4', 'SIN', '$'), 212: ('5', 'COS', '%'),
    213: ('6', 'TAN', '&'), 214: ('', 'EXP', ':'),
    301: ('Z', 'EDIT', ''), 302: ('X', 'CAT', ''), 303: ('C', 'NAME', ''),
    304: ('V', 'PURGE', ''), 305: ('B', 'FETCH', ''), 306: ('N', 'LIST', ''),
    307: ('M', 'DELETE', ''), 308: ('(', 'AUTO', '['), 309: (')', 'COPY', ']'),
    310: ('END', 'RES', 'CMDS'), 311: ('1', 'ASIN', '!'), 312: ('2', 'ACOS', '″'),
    313: ('3', 'ATAN', '#'), 314: (MINUS, 'LOG', '@'),
    401: ('ON', 'OFF', ''), 402: ('f', '', ''), 403: ('g', '', ''),
    404: ('RUN', 'SST', 'CTRL'), 405: ('\ue100', 'BACK', ''), 406: ('\ue101', '−CHAR', ''),
    407: ('SPC', 'I\u2009/\u2009R', 'ERRM'), 408: ('\ue122', 'LC', ''), 409: ('\ue123', '−LINE', ''),
    411: ('0', 'USER', '1 USER'), 412: ('.', 'VIEW', '<'), 413: (',', 'CALC', '>'),
    414: (PLUS, 'CONT', '?'),
}
CURSORS = {405: 'left', 406: 'right', 408: 'up', 409: 'down'}
FONT_FILES = {
    'regular': 'real71b-adaptive-heros-regular.ttf',
    'bold': 'real71b-adaptive-heros-bold.ttf',
    'medium': 'real71b-adaptive-heros-medium.ttf',
}
MEDIUM_LETTERS = '0123456789fg' + SLASH
ROW_TOPS = {1: 527, 2: 685, 3: 845, 4: 1003}
CAP_HEIGHT = 83
KEY_BORDER = 7


def lettering():
    """Text needed by both subset fonts, including the rasterizer's cap-height reference."""
    return set('H <>ATTNLINE') | {
        ch for legends in KEY_LEGENDS.values() for legend in legends for ch in legend
    } | {
        ch for *_, label in ANNUNCIATORS.values() for ch in label
    }


def check_kml(path):
    """The numbers above are the KML's."""
    import re
    text = open(path, encoding='cp1252').read()
    kind = None
    for raw in text.splitlines():
        line = raw.split('#')[0].strip()
        m = re.match(r'(Global|Background|Lcd|Annunciator|Button)\s*(\d*)$', line)
        if m:
            kind, num = m.group(1), m.group(2)
            rec = {}
            continue
        if not line or kind is None:
            continue
        if line == 'End':                       # the block is whole: its numbers are the ones above
            if kind == 'Background':
                assert rec['Offset'] == [0, 0] and rec['Size'] == [W, H], rec
            elif kind == 'Lcd':
                assert rec['Offset'] == list(LCD[:2]) and rec['Zoomxy'] == [LCD[2] // 132, LCD[3] // 8], rec
            elif kind == 'Annunciator' and int(num) in ANNUNCIATORS:
                x, y, w, h, _ = ANNUNCIATORS[int(num)]
                assert rec['Offset'] == [x, y] and rec['Size'] == [w, h], (num, rec)
            elif kind == 'Button':
                x, y, w, h, dy = BUTTONS[int(num)]
                assert rec['Offset'] == [x, y] and rec['Size'] == [w, h] and rec['Down'] == [x, y + dy], (num, rec)
            kind = None
            continue
        parts = line.split()
        if len(parts) > 1 and all(p.isdigit() for p in parts[1:]):
            rec[parts[0]] = [int(p) for p in parts[1:]]


def asterisk_outline():
    """Unit outline with six straight-ended spokes, one pair horizontal."""
    for angle in range(0, 360, 60):
        for delta, radius in ((-12, 1), (12, 1), (30, 0.30)):
            direction = radians(angle + delta)
            yield radius * cos(direction), radius * sin(direction)


# ---- the bitmap -------------------------------------------------------------------------

class Bitmap:
    def __init__(self, path):
        rgb = np.array(Image.open(path).convert('RGB')).astype(float)
        assert rgb.shape[:2] == (H + 25, W + 1), rgb.shape      # the face, and the strip below it
        self.rgb = rgb
        self.r, self.g, self.b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        self.lum = self.r * .299 + self.g * .587 + self.b * .114
        self.sat = rgb.max(axis=2) - rgb.min(axis=2)

    def mask(self, box, kind):
        """The ink of a kind in a box (x, y, w, h): where the pixel is more ink than ground."""
        x, y, w, h = box
        s = (slice(y, y + h), slice(x, x + w))
        lum = self.lum[s]
        if kind == 'white':
            return lum > 95
        if kind == 'shift':
            return lum < 55
        if kind == 'dark':                  # dark ink on a light key
            return lum < 100
        if kind == 'blue':
            return (self.b[s] - self.r[s] > 14) & (self.b[s] > 60)
        if kind == 'orange':
            return (self.r[s] - self.b[s] > 30) & (self.r[s] > 70) & (lum > 70)
        if kind == 'bright':                # light lettering on a dark ground: its core, not its halo
            return lum > 150
        raise KeyError(kind)

    def ink(self, box, kind):
        """The box of the ink of a kind in a box, or None."""
        ys, xs = np.nonzero(self.mask(box, kind))
        if not len(xs):
            return None
        return (box[0] + int(xs.min()), box[1] + int(ys.min()), int(xs.max() - xs.min()) + 1, int(ys.max() - ys.min()) + 1)

@lru_cache(maxsize=len(FONT_FILES))
def font(weight):
    from fontTools.ttLib import TTFont

    return TTFont(os.path.join(HERE, FONT_FILES[weight]))


@lru_cache(maxsize=None)
def metrics(text, weight):
    """Return advance and ink bounds in font units, using the rasterizer's metrics."""
    tt = font(weight)
    cmap, glyf, advances = tt.getBestCmap(), tt['glyf'], tt['hmtx'].metrics
    pen, bounds = 0, []
    for ch in text:
        name = cmap[ord(ch)]
        glyph = glyf[name]
        if glyph.numberOfContours:
            bounds.append((pen + advances[name][1], glyph.yMin,
                           pen + advances[name][1] + glyph.xMax - glyph.xMin, glyph.yMax))
        pen += advances[name][0]
    x0 = min(box[0] for box in bounds)
    y0 = min(box[1] for box in bounds)
    x1 = max(box[2] for box in bounds)
    y1 = max(box[3] for box in bounds)
    return pen, x0, y0, x1, y1, glyf[cmap[ord('H')]].yMax, tt['head'].unitsPerEm


# ---- the face file ----------------------------------------------------------------------

class Face:
    def __init__(self):
        self.lines = []
        self.items = 0

    @contextmanager
    def artwork(self, x, y, role='legend'):
        self.raw(f'# artwork {role}')
        self.raw(f'stretch-anchor {x:g} {y:g}')
        yield
        self.raw('stretch-anchor none')

    def raw(self, text):
        self.lines.append(text)

    def item(self, text):
        self.lines.append(text)
        self.items += 1

    def rect(self, x, y, w, h, paint, radius=0, when=None, anchor=None):
        s = 'rect %s %s %s %s' % (n(x), n(y), n(w), n(h))
        if radius:
            s += ' radius %g' % radius
        if anchor is not None:
            s += ' uniform %g %g' % anchor
        self.item((when + ' ' if when else '') + s + ' ' + paint)

    def letter(self, bmp, box, mask, colour, text, when=None, oy=0, weight='bold', center=None,
               center_y=None, yscale=1, extra_width=0, xscale=1):
        ink = bmp.ink(box, mask)
        if ink is None:
            raise ValueError(f'no {mask} ink for {text!r} in {box}')
        if center is not None:
            ink = (center - ink[2] / 2, *ink[1:])
        x, y, w, h = ink
        if center_y is not None:
            y = center_y - h / 2
        self.fit_text((x - extra_width / 2, y, w + extra_width, h), colour, text, when, oy, weight,
                      yscale=yscale, xscale=xscale)

    def fit_text(self, ink, colour, text, when=None, oy=0, weight='bold', anchor=None, yscale=1,
                 xscale=1):
        x, y, w, h = ink
        advance, x0, y0, x1, y1, cap, em = metrics(text, weight)
        # Fit first, then scale each dimension around the ink center.
        scale = min(h / (y1 - y0), (w + 1) / (x1 - x0)) * xscale
        yscale /= xscale
        x += w / 2 - scale * (x0 + x1 - advance) / 2
        y += h / 2 - scale * yscale * (cap - y0 - y1) / 2 + oy
        uniform = ' uniform %g %g' % anchor if anchor is not None else ''
        stretch = ' yscale %g' % yscale if yscale != 1 else ''
        style = ' ' + weight if weight != 'regular' else ''
        self.item((when + ' ' if when else '') + 'text %.2f %.2f %.2f %s center%s%s%s "%s"' %
                  (x, y, scale * em, colour, style, stretch, uniform, text))

    def path(self, loops, colour, when=None, dx=0, dy=0, anchor=None):
        """Filled paths, in design pixels of the bitmap."""
        self.path_commands(
            (('M' if k == 0 else 'L', ((x + dx, y + dy),))
             for loop in loops for k, (x, y) in enumerate(loop)),
            colour, when, anchor)

    def path_commands(self, commands, colour, when=None, anchor=None):
        line = (when + ' ' if when else '') + 'path ' + colour
        if anchor is not None:
            line += ' uniform %g %g' % anchor
        count = len(line.split())
        for op, points in commands:
            tokens = 1 + 2 * len(points)
            if count + tokens > 60:
                self.item(line)
                line, count = 'path+', 1
            line += ' ' + op + ''.join(' %.2f %.2f' % point for point in points)
            count += tokens
        self.item(line)


def n(v):
    return '%g' % v


def hx(rgb):
    """A colour measured on the bitmap, as the face writes it."""
    return '#%02x%02x%02x' % rgb


COLOURS = [                                   # (name, colour, what it is)
    ('clear', '#7f7f7f', 'the transparent colour of the KML: outside the calculator'),
    ('rim_top', '#1b140f', 'the dark band along the left edge'),
    ('white', '#cdc8bc', 'the legends: white on a black key'), ('orange', '#ab6537', 'orange above it'),
    ('blue', '#66a4d6', 'blue on a dark key front'),
    # Median of the most blue-saturated ink cores on the 16 light keys.
    ('wide_blue', '#3666ad', 'blue on a light key front'),
    ('wide_ink', '#2a2520', 'dark on a light key'),
    ('cap', '#191616', 'a dark key: the top is light enough to show the shaded edge'),
    ('cap_hi', '#373132', 'its lit top edge'), ('cap_right', '#2d2728', 'its lit right edge'),
    ('cap_side', '#070606', 'its shaded left edge'), ('cap_front', '#2d2525', 'its front'),
    ('wide_hi', '#d3cec2', 'a light key: its lit top edge'), ('wide', '#bcb7ab', 'its top'),
    ('wide_front', '#a29d92', 'its front'), ('wide_side', '#8c897e', 'the shade along its left edge'),
    ('well', '#141110', 'the hole it sits in'),
    ('okey', '#d99948', 'the f key'), ('oink', '#211205', 'the ink on it'),
    ('bkey', '#619bc5', 'the g key'), ('bink', '#071825', 'the ink on it'),
    ('plate_text', '#f0eadf', 'the lettering of the nameplate'),
]


GRAIN = ' texture grain 22 6 5917 adaptive'
BRUSHED = ' texture brushed 0 6 1 4202 phase item'


def draw_reader_layer(f, x, y, w, h, paint, radius):
    # The caps keep their corners as the straight sides overlap in Compact.
    seam = 308
    bottom = y + h
    f.raw('compact-group nameplate')
    f.rect(x, y, w, 2 * radius, paint, radius)
    f.rect(x, y + radius, w, seam - y - radius, paint)
    f.raw('compact-group reader-foot')
    f.rect(x, seam, w, bottom - radius - seam, paint)
    f.rect(x, bottom - 2 * radius, w, 2 * radius, paint, radius)


def face_header(f, width, height):
    f.raw('face 1')
    f.raw('size %d %d' % (width, height))
    f.raw('aspect free')
    for weight, name in FONT_FILES.items():
        f.raw(f'font {weight} "{name}"')
    f.raw('')
    f.raw('# The inks of the legends and the materials of the keys, measured on the bitmap')
    last = None
    for name, colour, what in COLOURS:
        if what and what != last:
            f.raw('# ' + what)
            last = what
        f.raw('color %s %s' % (name, colour))


def draw_glass(f, x, y):
    # Rounded recessed frame, with the glass and its dark top set inside.
    f.rect(x, y, 1353, 233, 'fill #b5a48d' + BRUSHED, 14)
    f.rect(x + 5, y + 2, 1344, 227, 'gradient #c5ae92 #d7c3a6 horizontal' + BRUSHED, 13)
    f.rect(x + 58, y + 22, 1238, 194, 'gradient #60605b #8b8a80 horizontal', 13)
    f.rect(x + 58, y + 22, 1238, 29, 'gradient #0b0908 #0b090800 vertical', 13)


def draw_case(f, compact_layout):
    """The calculator without its keys, from what the bitmap measures along and across each
    part: the bands along its edges, the display section with the window and the nameplate,
    the groove and the keyboard field. Top to bottom, each drawn over the last."""
    f.raw("# Eric Rechlin's \"Real HP 71B\" (realcalcs/71) as a vector face. Generated by")
    f.raw('# make_face.py from real71b-xl.png; the comments say what each part is.')
    face_header(f, W, H)

    f.raw('')
    f.raw('# The body, and the bands along its left and right edges')
    f.raw('background clear')
    f.rect(0, 0, W, H, 'fill rim_top' + GRAIN, 15)
    # left: a lit edge, the dark band, lighter towards the bottom; a groove; a grey rim
    f.rect(0, 0, 5, 620, 'gradient #1a140e #332d26 vertical' + GRAIN)
    f.rect(0, 620, 5, H - 620, 'gradient #332d26 #6c6968 vertical' + GRAIN)
    f.rect(5, 0, 49, 550, 'gradient #1b140f #20191a vertical' + GRAIN)
    f.rect(5, 550, 49, H - 550, 'gradient #20191a #332f2d vertical' + GRAIN)
    f.rect(54, 0, 26, H, 'gradient #160f0a #080402 horizontal' + GRAIN)
    f.rect(80, 0, 10, H, 'gradient #080402 #16100c horizontal' + GRAIN)
    f.rect(54, 250, 36, H - 250, 'gradient #00000000 #ffffff28 vertical' + GRAIN)
    f.rect(90, 0, 6, H, 'fill #251e19' + GRAIN)
    f.rect(96, 0, 12, H, 'fill #3e3a37' + GRAIN)
    # the lit line at the face's left edge: beside the display, the groove, the keyboard
    f.rect(108, 0, 6, 300, 'gradient #6e655a #554e46 vertical' + GRAIN)
    f.rect(108, 300, 6, 149, 'gradient #3c342c #2a231f vertical' + GRAIN)
    # right: a brown strip, a dark groove, the grey band, the lit edge
    f.rect(2274, 0, 6, 447, 'fill #eee1d0' + BRUSHED)
    f.rect(2280, 0, 6, 447, 'fill #967f70' + BRUSHED)
    f.rect(2286, 0, 6, 447, 'fill #1e1811' + GRAIN)
    f.rect(2292, 0, 6, 447, 'fill #383634' + GRAIN)
    f.rect(2296, 0, 8, 447, 'fill #424043' + GRAIN)
    f.rect(2296, 447, 8, 772, 'fill #3c3b3b' + GRAIN)
    f.rect(2304, 0, 8, H, 'fill #474545' + GRAIN)
    f.rect(2312, 0, 64, H, 'fill #484648' + GRAIN)
    f.rect(2314, 232, 48, 165, 'fill #1b1713' + GRAIN)
    f.rect(2376, 0, 8, 130, 'gradient #6a676b #4f4d4f vertical' + GRAIN)
    f.rect(2376, 130, 8, H - 130, 'gradient #494849 #525252 vertical' + GRAIN)
    f.rect(2384, 0, 7, 190, 'gradient #858586 #5f5d60 vertical' + GRAIN)
    f.rect(2384, 190, 7, 554, 'gradient #5f5d60 #4f4d4e vertical' + GRAIN)
    f.rect(2384, 744, 7, H - 744, 'gradient #4f4d4e #555757 vertical' + GRAIN)
    f.rect(2281, 447, 5, 772, 'fill #251e1b' + GRAIN)
    f.rect(2286, 447, 6, 772, 'fill #090503' + GRAIN)
    f.rect(2292, 447, 4, 772, 'fill #0d0b06' + GRAIN)

    f.raw('')
    f.raw('# The champagne surround and the glass inside its window')
    ring = 'gradient #c5ae92 #d7c3a6 horizontal' + BRUSHED
    f.rect(113, 0, 2165, 48, ring)
    f.rect(113, 48, 2165, 399, 'fill #e5d5c2' + BRUSHED)
    f.raw('compact-group lcd')
    draw_glass(f, 244, 116)

    f.raw('')
    f.raw('# The rounded nameplate and the empty holder for the card reader')
    bezel = (1656, 116, 572, 282, 'fill #211d1b', 14)
    slot = (
        (1660, 238, 564, 156, 'fill #645950' + BRUSHED, 11),
        (1666, 244, 552, 144, 'fill #e5d5c2' + BRUSHED, 8),
    )
    if compact_layout:
        for layer in (bezel, *slot):
            draw_reader_layer(f, *layer)
    else:
        # At fractional scales the split edges each receive antialiasing,
        # exposing the background at their join. Use the original full layers.
        f.rect(*bezel)
    f.raw('compact-group nameplate')
    f.rect(1660, 120, 564, 114, 'fill #625a55', 11)
    f.rect(1665, 126, 554, 102, 'gradient #4c4949 #373334 vertical', 8)
    if not compact_layout:
        for layer in slot:
            f.rect(*layer)
    f.raw('compact-group separator')
    f.rect(113, 403, 20, 46, 'fill #3a3431')
    f.rect(113, 403, 1491, 46, 'fill #3a3431', 14)
    f.rect(113, 403, 1469, 14, 'gradient #26201d #423d3c horizontal')
    f.rect(113, 417, 1469, 5, 'gradient #00000000 #00000060 vertical')
    f.rect(113, 422, 1469, 8, 'fill #000000')
    f.rect(113, 430, 1469, 11, 'gradient #12100e #5a4f4a vertical')

    f.raw('')
    f.raw('compact-group none')
    f.raw('# The keyboard field, lighter to the right, and the lit line at its right')
    f.rect(126, 449, 1374, 685, 'gradient #322d2c #3d3a3b horizontal')
    f.rect(1500, 449, 630, 685, 'gradient #3d3a3b #48474a horizontal')
    f.rect(2130, 449, 134, 685, 'gradient #48474a #504e4f horizontal')
    f.rect(2256, 447, 4, 687, 'fill #504e50')
    f.rect(2260, 447, 5, 687, 'fill #6a6c6e')
    f.rect(2277, 447, 4, 687, 'fill #4a4646')

    f.raw('compact-group separator')
    # over them, under the nameplate: the light field goes down to a grey line, a dark band
    # and a lit line, which hide the top of the lit line at the right
    # The champagne field drawn above continues behind the lower lip.
    f.rect(1590, 442, 688, 6, 'gradient #3c3736 #747470 horizontal')
    f.rect(1576, 422, 17, 49, 'gradient #080706 #120e0c horizontal', 6)
    f.rect(1583, 448, 695, 27, 'gradient #302e2d #0a0908 vertical')
    f.rect(1580, 470, 698, 8, 'gradient #302b29 #514c4c vertical')
    f.raw('')
    f.raw('# One continuous silver band with square corners.')
    f.path([[(115, 443), (1568, 443), (1568, 480), (2275, 480),
             (2275, 1146), (115, 1146)],
            [(124, 451), (124, 1137), (2266, 1137), (2266, 488),
             (1560, 488), (1560, 451)]], '#e9e1db')
    f.raw('')
    f.raw('compact-group none')
    f.raw('# The bottom edge: a dark line, a band, a lighter strip')
    f.rect(107, 1146, 2171, 1, 'fill #80797a' + GRAIN)
    f.rect(107, 1147, 2171, 4, 'fill #443e3e' + GRAIN)
    f.rect(107, 1151, 2171, 4, 'gradient #12100e #1e1a18 horizontal' + GRAIN)
    f.rect(90, 1154, 1210, 51, 'gradient #3e3c3a #3b3937 horizontal' + GRAIN)
    f.rect(1300, 1154, 1076, 51, 'gradient #3b3937 #1f1e1b horizontal' + GRAIN)
    # The side rails meet the bottom band on mitred joins.
    f.path([[(6, 1205), (90, 1186), (90, 1205)]], '#3e3c3a' + GRAIN)
    def right_join(x):
        return 1187 + 18 * (x - 2296) / (2376 - 2296)
    for x, end, colour in ((2296, 2304, '#3c3b3b'), (2304, 2312, '#474545'),
                           (2312, 2376, '#484648')):
        f.path([[(x, 1154), (end, 1154), (end, right_join(end)), (x, right_join(x))]], colour + GRAIN)
    f.rect(0, 1205, 1500, 10, 'gradient #6a6866 #4f4e4d horizontal' + GRAIN)
    f.rect(1500, 1205, 891, 10, 'gradient #4f4e4d #6e6c6e horizontal' + GRAIN)
    f.rect(0, 1205, W, 7, 'gradient #00000030 #00000000 vertical' + GRAIN)
    f.rect(0, 1215, W, 4, 'fill #2e2a26' + GRAIN)


def draw_corners(f, width, height, r):
    """Outside the rounded case: the transparent colour of the KML. Compact crops
    inside the case, past the corners, so its window is square."""
    f.raw('')
    f.raw('# Outside the rounded body: the transparent colour again')
    c = r * (1 - 0.5522)                         # cubic control, from the edge
    for name, x, y, sx, sy in (('top-left', 0, 0, 1, 1), ('top-right', width, 0, -1, 1),
                               ('bottom-left', 0, height, 1, -1), ('bottom-right', width, height, -1, -1)):
        f.raw('compact-group %s-corner' % name)
        f.raw('path clear M %g %g C %g %g %g %g %g %g L %g %g' % (
            x + sx * r, y, x + sx * c, y, x, y + sy * c, x, y + sy * r, x, y))
    f.raw('compact-group none')


def draw_display(f, dx=0, dy=0):
    f.raw('')
    f.raw('# The display: 132 x 8 dots in the glass, as the Lcd block of the KML has them')
    f.raw('compact-group lcd')
    f.raw('display %d %d %d %d #9c9b8f #0a0a0a' % (LCD[0] + dx, LCD[1] + dy, *LCD[2:]))
    f.raw('matrix 132 8')


def draw_annunciators(f, dx=0, dy=0):
    f.raw('')
    f.raw('# The annunciators, as the Annunciator blocks of the KML: from 1. They are LCD')
    f.raw('# segments, drawn in the bold weight')
    for number, (x, y, w, h, text) in sorted(ANNUNCIATORS.items()):
        size = 20 / CAP
        if number == 28:
            # Fit the five-character symbol into its 36 px KML sprite.
            _, x0, _, x1, _, _, em = metrics(text, 'bold')
            size = min(size, w * em / (x1 - x0))
        # AC and BAT share a row. Open a gap between their outlines about
        # the row's existing center so the two segments read separately.
        x += {5: -2, 13: 2}.get(number, 0)
        stretch = '' if number in (4, 28, 29) else ' yscale 1.2'
        f.raw('annunciator %d %d %g %d %d %.1f bold%s "%s"'
              % (number, x + dx, ANNUNCIATOR_Y.get(number, y) + dy, w, h, size, stretch, text))


def bitmap_cap(code):
    """The bitmap-relative boxes used to find the original legend ink."""
    x, y, w, h, dy = BUTTONS[code]
    if code in (402, 403):
        # Match the letter keys in the columns directly above f and g.
        w, h, dy = BUTTONS[code - 100][2:]
    if w > 110:
        return (x + 3, y + 3, w - 5, h - 6, 8, 'wide', dy)
    if code == 310:
        return (x - 4, y - 3, w + 3, h + 6, 6, 'tall', dy)
    return (x - 7, y - 3, w + 10, h + 5, 8, 'black', dy)


def front_height(kind):
    return 35 if kind == 'wide' else 32


def draw_keys(f, bmp):
    f.raw('')
    f.raw('compact-group none')
    f.raw('# The keys. A key is its Button block of the KML; its cover is what a press repaints.')
    f.raw('# The artwork of a key is drawn twice by "when key": as the key rests, and as it')
    f.raw('# lies pressed. Travel moves the pressed artwork up by the KML travel distance.')
    for code in sorted(BUTTONS):
        x, y, w, h, _ = BUTTONS[code]
        cx, _, cw, _, r, kind, dy = bitmap_cap(code)
        cy = ROW_TOPS[code // 100]
        ch = CAP_HEIGHT
        if kind == 'tall':
            ch += ROW_TOPS[4] - cy
        # the cover holds every item of both states: the format counts a text as an em around
        # its anchor, and the legends of a key are the largest
        top, bottom = 30, 24
        bx0, by0 = min(x, cx) - 14, min(y, cy - dy) - top
        bx1, by1 = max(x + w, cx + cw) + 14, cy + ch + bottom
        hit = (x, y, w, h)
        if kind != 'wide':
            # Inset both edges equally to keep the center on the same pixel grid.
            inset = round(cw * 0.05)
            cx += inset
            cw -= 2 * inset
            hit = (cx, cy, cw, ch)
        f.raw('')
        primary, gold, blue = KEY_LEGENDS[code]
        name = primary or '*'
        if code in CURSORS:
            name = CURSORS[code] + ' cursor'
        elif code == 310:
            name = 'END LINE'
        f.raw(f'# key {code}: {name}' + (f', {gold} above it' if gold else ''))
        f.item('key %d %d %d %d %d cover %d %d %d %d travel %d' %
               (code, *hit, bx0, by0, bx1 - bx0, by1 - by0, -dy))

        # what stays while the key moves: the hole the key sits in
        border = KEY_BORDER
        f.rect(cx - border, cy - border, cw + 2 * border, ch + 2 * border,
               'fill well', r + border)

        for state in (0, 1):
            when = 'when key %d %d' % (code, state)
            draw_key_cap(f, code, kind, cx, cy, cw, ch, r, when)
            draw_key_legends(f, bmp, code, kind, cy, ch, primary, blue, when)

        if gold:
            f.letter(bmp, (x - 12, y - 42, w + 24, 34), 'orange', 'orange', gold,
                     weight='regular', center=cx + cw / 2, extra_width=12 if code == 407 else 0)

    x, _, w, *_ = bitmap_cap(401)
    f.letter(bmp, (155, 1101, 100, 32), 'white', 'white', 'ATTN', weight='regular', center=x + w / 2 + 2)   # ON moved left; ATTN did not


def draw_key_cap(f, code, kind, x, y, w, h, r, when):
    if kind == 'wide':
        top, hi, left, right, front = 'wide', 'wide_hi', 'wide_side', '#c9c2b5', 'wide_front'
    elif code == 402:
        top, hi, left, right, front = 'okey', '#efb461', '#9a5d28', '#e5a655', '#c68038'
    elif code == 403:
        top, hi, left, right, front = 'bkey', '#86b7db', '#325d80', '#73aacf', '#4d83ac'
    else:
        top, hi, left, right, front = 'cap', 'cap_hi', 'cap_side', 'cap_right', 'cap_front'
    f.rect(x, y, w, h, 'fill ' + top, r, when)
    f.rect(x + 1, y + 2, w - 2, 6, 'fill ' + hi, r - 2, when)
    f.rect(x + 1, y + 2, 3, h - 4, 'fill ' + left, 2, when)
    f.rect(x + w - 4, y + 2, 3, h - 4, 'fill ' + right, 2, when)
    if code != 401:
        bevel = front_height(kind)
        f.rect(x + 1, y + h - bevel, w - 2, bevel, 'fill ' + front, r - 2, when)


def draw_key_legends(f, bmp, code, kind, top, height, primary, blue, when, center=None, horizontal_end=False):
    """Put the primary and blue legends on the cap, so they follow it on press."""
    cx, cy, cw, ch = bitmap_cap(code)[:4]
    if center is None:
        center = cx + cw / 2
    bevel = front_height(kind)
    front_center = top + height - bevel / 2
    face_shift = (top + (height - bevel) / 2) - (cy + (ch - 35) / 2)
    main = (cx + 17, cy + 17, cw - 34, 39)
    lower = (cx + 9, cy + ch - 35, cw - 18, 32)
    if kind == 'wide':
        main = (cx + 12, cy + 8, cw - 24, 44)
        with f.artwork(center, front_center, 'front'):
            if code in (111, 312):
                draw_quotes(f, bmp, lower, center, front_center, 1 if code == 111 else 2, when)
            else:
                f.letter(bmp, lower, 'blue', 'wide_blue', blue, when, center=center, center_y=front_center,
                         yscale=1.10 if code == 411 else 1)
        with f.artwork(center, top + height / 2, 'primary'):
            if primary:
                weight = 'medium' if primary in MEDIUM_LETTERS else 'regular'
                f.letter(bmp, main, 'dark', 'wide_ink', primary, when, face_shift,
                         weight=weight, center=center)
            else:  # The multiplication key.
                cy = top + (height - bevel) / 2 + 4
                points = [(center + 16.4 * x, cy + 16.4 * y) for x, y in asterisk_outline()]
                f.path([points], 'wide_ink', when, anchor=(center, cy))
        return
    if code in (402, 403):
        cap_center = top + (8 + height - bevel) / 2
        # These two legends follow each axis of the cap. Use the original
        # Heros outlines as paths so the ordinary .face path transform applies.
        _, _, w, h = bmp.ink(main, 'shift')
        _, x0, y0, x1, y1, _, _ = metrics(primary, 'medium')
        scale = min(h / (y1 - y0), (w + 1) / (x1 - x0))
        transform = Identity.translate(center, cap_center).scale(scale, -scale).translate(
            -(x0 + x1) / 2, -(y0 + y1) / 2)
        tt = font('medium')
        pen = RecordingPen()
        tt.getGlyphSet()[tt.getBestCmap()[ord(primary)]].draw(TransformPen(pen, transform))
        commands = []
        for op, points in pen.value:
            if op == 'qCurveTo':
                commands.extend(('Q', segment) for segment in decomposeQuadraticSegment(points))
            elif op in ('moveTo', 'lineTo'):
                commands.append(('M' if op == 'moveTo' else 'L', points))
        f.path_commands(commands, 'oink' if code == 402 else 'bink', when)
        return
    if code == 401:
        main = (cx + 14, cy + 29, cw - 28, 40)
        face_shift = (top + height / 2) - (cy + ch / 2)
    if code in CURSORS:
        main = (cx + 25, cy + 16, cw - 50, 40)
        with f.artwork(center, front_center, 'front'):
            cursor_with_bar(f, bmp, lower, CURSORS[code], primary, when, center, front_center)
    with f.artwork(center, top + height / 2, 'primary'):
        if code == 310 and horizontal_end:
            f.fit_text((center - 100, top + 11, 200, 30), 'white', 'END LINE', when, yscale=1.15)
        elif code == 310:
            main = (cx + 12, cy + 10, cw - 24, 35)
            # Open the gaps between the stacked letters to fit the taller ink.
            for letter, letter_top, oy in zip('LINE', (900, 931, 961, 992), (-8, -5, -1, 2)):
                f.letter(bmp, (cx + 33, letter_top, cw - 66, 29), 'white', 'white', letter, when, oy,
                         center=center, yscale=1.15)
        if not horizontal_end:
            f.letter(bmp, main, 'bright', 'white', primary, when, face_shift - 3,
                     center=center, yscale=1.15)
    if blue:
        # Use a typical 26-pixel Heros em, as on the numpad.
        _, x0, y0, x1, y1, _, em = metrics(blue, 'bold')
        w, h = (x1 - x0) * 26 / em, (y1 - y0) * 26 / em
        with f.artwork(center, front_center, 'front'):
            f.fit_text((center - w / 2, front_center - h / 2, w, h), 'blue', blue, when, xscale=.9)


def draw_quotes(f, bmp, box, center, center_y, count, when):
    _, _, width, h = bmp.ink(box, 'blue')
    y = center_y - h / 2
    w = width if count == 1 else width * 0.38
    loops = []
    for i in range(count):
        x = center - width / 2 + i * (width - w)
        loops.append([(x, y), (x + w, y),
                      (x + w, y + 0.47 * h), (x + 0.77 * w, y + h),
                      (x + 0.23 * w, y + h), (x, y + 0.47 * h)])
    f.path(loops, 'wide_blue', when, anchor=(center, y + h / 2))


def cursor_with_bar(f, bmp, box, direction, glyph, when, center, center_y):
    _, _, w, h = bmp.ink(box, 'blue')
    scale = (26 * CAP) / h
    if direction in ('up', 'down'):
        scale *= 1.10
    w, h, bar = w * scale, h * scale, 3.5 * scale
    x, y = center - w / 2, center_y - h / 2
    anchor = (center, center_y)
    if direction in ('left', 'right'):
        bx = x if direction == 'left' else x + w - bar
        f.rect(bx, y, bar, h, 'fill blue', when=when, anchor=anchor)
        f.fit_text((x + (bar if direction == 'left' else 0), y, w - bar, h),
                   'blue', glyph, when, anchor=anchor)
    else:
        by = y if direction == 'up' else y + h - bar
        f.rect(x, by, w, bar, 'fill blue', when=when, anchor=anchor)
        f.fit_text((x, y + (bar if direction == 'up' else 0), w, h - bar),
                   'blue', glyph, when, anchor=anchor)


def svg_paths(element, transform):
    """Read the nested translate/matrix transforms in the 1979 SVG."""
    attr = element.get('transform')
    if attr:
        operation, args = attr.rstrip(')').split('(')
        values = tuple(map(float, args.split()))
        if operation == 'translate':
            transform = transform.translate(*values)
        elif operation == 'matrix':
            transform = transform.transform(values)
        else:
            raise ValueError(f'unsupported logo transform {attr!r}')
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


def draw_nameplate(f, bmp, offset_x=0, offset_y=0):
    f.raw('')
    f.raw('compact-group nameplate')
    f.raw("# HP mark and wordmark from the 1979 SVG, and the model designation.")
    svg = ElementTree.parse(os.path.join(HERE, 'hp-logo-1979-wordmark.svg')).getroot()
    x, y, w, h = map(float, svg.attrib['viewBox'].split())
    scale = min(340 / w, 68 / h)
    transform = Identity.translate(1681 + offset_x, 177 + offset_y - h * scale / 2).scale(scale).translate(-x, -y)
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    paths = list(svg_paths(svg, transform))
    anchor = (1851 + offset_x, 177 + offset_y)
    model = bmp.ink((2070, 145, 135, 65), 'bright')
    mx, my, mw, mh = model
    mx += offset_x
    my += offset_y
    model_anchor = (mx + mw / 2, my + mh / 2)
    for dx, dy, colour in ((1.4, -1.4, '#ffffff46'), (-3.2, 3.2, '#080504'),
                           (0, 0, 'plate_text')):
        with f.artwork(1665 + offset_x, anchor[1], 'emblem'):
            for path in paths:
                f.path_commands(((operations[op], tuple((px + dx, py + dy) for px, py in pts))
                                 for op, pts in path if op != 'closePath'), colour, anchor=anchor)
        with f.artwork(2219 + offset_x, model_anchor[1], 'model'):
            f.fit_text((mx + dx, my + dy, mw, mh), colour, '71B', anchor=model_anchor)


def generate_face(bmp, filename, compact_layout):
    f = Face()
    draw_case(f, compact_layout)
    draw_display(f)
    draw_annunciators(f)
    draw_nameplate(f, bmp)
    draw_keys(f, bmp)
    if not compact_layout:                      # Compact crops inside the case: square corners
        draw_corners(f, W, H, 54)
    if compact_layout:
        f.raw('')
        f.raw('# Compact removes the separator and joins the display panel to the keyboard.')
        f.raw('compact %d %d %d %d' % COMPACT)
        f.raw('compact-hide separator')
        f.raw(f'compact-move lcd 0 {COMPACT_TOP_SHIFT}')
        f.raw(f'compact-move nameplate 0 {COMPACT_TOP_SHIFT}')
        f.raw(f'compact-move reader-foot 0 {COMPACT_READER_SHIFT}')
        f.raw('compact-collapse y %d %d' % COMPACT_BAND)
    else:
        f.lines = [line for line in f.lines if not line.startswith('compact-group ')]
    out = os.path.join(HERE, filename)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(f.lines) + '\n')
    print('%s: %d items, %d lines' % (out, f.items, len(f.lines)))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if len(sys.argv) > 2:
        check_kml(sys.argv[2])
    if BUTTONS.keys() != KEY_LEGENDS.keys():
        raise ValueError('each key must have a legend entry')
    bmp = Bitmap(sys.argv[1])
    generate_face(bmp, 'real71b-adaptive.face', compact_layout=True)
    generate_face(bmp, 'real71b-adaptive-full.face', compact_layout=False)


if __name__ == '__main__':
    main()
