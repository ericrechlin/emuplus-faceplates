"""Photo-specific printing on the flat HP 48GX faceplate."""

from itertools import groupby
from xml.etree import ElementTree

import numpy as np
from PIL import Image

from fontTools.misc.transform import Transform
from make_42s import fit_glyph
from make_face import svg_paths
from make_fonts import outline
from make_pioneer_dual_shift import draw_path

from graph_48g import ANCHOR, INKS, STRETCH, graph_art, map_coords

# The white nameplate printing is moulded ink, not flat paint.
SHEEN = ' texture sheen 2 1 4805 signed 64 light-grid 2 3 848482827b7b'


def sheen_path(face, commands, paint, anchor):
    """face.path() with the sheen. The outline is wrapped as a plain one, then the long
    paint gets a line of its own."""
    start = len(face.lines)
    face.path(commands, paint, anchor)
    header = f'path {paint} uniform {anchor[0]} {anchor[1]} '
    first = face.lines[start]
    face.lines[start:start+1] = [header.replace(paint, paint + SHEEN, 1).rstrip(),
                                 'path+ ' + first[len(header):]]


def nameplate(face, image, trace, pioneer):
    # This is the same 1979 artwork embossed on the SX.
    # The GX has a single pass of flat ink. Fit the complete mark as a unit.
    svg = ElementTree.parse(pioneer / 'hp-logo-1979-wordmark.svg').getroot()
    transform = Transform().translate(112, 68).scale(.354)
    operations = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C'}
    with face.artwork(53, 93, 'emblem'):
        for path in svg_paths(svg, transform):
            sheen_path(face, ((operations[op], points) for op, points in path if op != 'closePath'),
                       '#faf8f5', (240, 93))

    # Separate the model and memory inks from the XXXL photo.
    def print_mask(box, paint, select):
        x, y, width, height = box
        # Interpolate the photographic edge before separating inks. This
        # preserves the edges of the model and memory markings at larger zooms.
        patch = Image.fromarray(image[y:y+height, x:x+width].astype('uint8'))
        rgb = np.asarray(patch.resize((width*4, height*4), Image.Resampling.BICUBIC), dtype=int)
        drawing = trace(select(*rgb.transpose(2, 0, 1)), corner=.58, tolerance=.16)
        draw_path(face, drawing, Transform().translate(x, y).scale(.25), paint,
                  (x+width/2, y+height/2))

    for box, color, threshold, edge, role in [
        ((382, 74, 120, 49), '#e4e5e7', 151, 53, 'model'),  # 48GX
        ((824, 151, 122, 33), '#e0dbd9', 141, 992, 'description'), # 128K RAM
    ]:
        with face.artwork(edge, box[1] + box[3]/2, role):
            print_mask(box, color, lambda r, g, b: r > threshold)
    with face.artwork(*STRETCH, 'graph'):
        for color, commands in graph_art(INKS["gx"]):
            face.path(((op, tuple(zip(xy[::2], xy[1::2]))) for op, xy in map_coords(commands, 0)),
                      color + SHEEN if color == INKS['gx'][2] else color,     # sheened like the logo
                      ANCHOR)


PANEL_KEYS = {62, 63, 64, 72, 73, 74, 81, 82, 83, 84}


def numeric_panels(face):
    # The ten lighter fields follow the GX print. Right shift shares the
    # bottom numeric row's background, while alpha and left shift do not.
    for y, h, start in [(1608, 146, 1), (1760, 146, 1), (1912, 146, 0)]:
        for x, w in [(68, 164), (238, 180), (424, 181), (611, 180)][start:]:
            face.rect(x, y, w, h, 'fill #3b4750', 3)


# For each physical row, isolate neighboring inks with vertical cuts through
# the photo's blank spaces. Only the horizontal centre is used.
# Each tuple gives the legend, its ink and its horizontal search interval.
L, R = 'lavender', 'cyan'
SHIFTS = {
    21: [('RAD', L, 62, 126), ('POLAR', R, 128, 223)],
    22: [('CHARS', R, 245, 346)], 23: [('MODES', R, 397, 499)],
    24: [('MEMORY', R, 537, 660)], 25: [('STACK', R, 704, 798)],
    26: [('PREV', L, 819, 897), ('MENU', R, 900, 982)],
    31: [('UP', L, 74, 121), ('HOME', R, 124, 209)],
    32: [('DEF', L, 228, 289), ('RCL', R, 293, 352)],
    33: [('short-arrow', L, 356, 384), ('NUM', L, 384, 447), ('UNDO', R, 451, 531)],
    34: [('PICTURE', L, 537, 657)], 35: [('VIEW', L, 713, 786)],
    36: [('SWAP', L, 859, 944)],
    41: [('ASIN', L, 91, 161), ('∂', R, 171, 198)],
    42: [('ACOS', L, 237, 319), ('∫', R, 323, 354)],
    43: [('ATAN', L, 393, 469), ('Σ', R, 470, 503)],
    44: [('\ue118', L, 539, 571), ('2', L, 571, 588),
         ('root-x', R, 602, 624), ('root-y', R, 615, 656)],
    45: [('10', L, 685, 719), ('\ue118', L, 719, 744), ('LOG', R, 746, 809)],
    46: [('\ue132', L, 856, 885), ('\ue118', L, 885, 908), ('LN', R, 908, 948)],
    51: [('EQUATION', L, 90, 228), ('MATRIX', R, 240, 344)],
    52: [('EDIT', L, 378, 444), ('CMD', R, 448, 515)],
    53: [('PURG', L, 528, 610), ('ARG', R, 612, 678)],
    54: [('CLEAR', L, 701, 798)], 55: [('DROP', L, 859, 943)],
    61: [('USER', L, 58, 136), ('ENTRY', R, 146, 237)],
    62: [('SOLVE', R, 285, 379)], 63: [('PLOT', R, 478, 558)],
    64: [('SYMBOLIC', R, 631, 771)],
    65: [('(', L, 828, 853), (')', L, 875, 901), ('#', R, 906, 943)],
    72: [('TIME', R, 295, 368)], 73: [('STAT', R, 480, 552)],
    74: [('UNITS', R, 660, 745)],
    75: [('[', L, 824, 851), (']', L, 853, 880), ('_', R, 895, 943)],
    82: [('I/O', R, 305, 359)], 83: [('LIBRARY', R, 457, 578)],
    84: [('EQ LIB', R, 651, 753)],
    85: [('≪', L, 806, 851), ('≫', L, 851, 898),
         ('″', R, 906, 931), ('″', R, 933, 958)],
    91: [('CONT', L, 69, 151), ('OFF', R, 158, 218)],
    92: [('=', L, 282, 318), ('arrow', R, 325, 397)],
    93: [('\ue119', L, 464, 485), ('return', R, 503, 576)],
    94: [('π', L, 649, 691), ('∠', R, 702, 753)],
    95: [('{', L, 820, 850), ('}', L, 859, 889),
         (':', R, 897, 919), (':', R, 926, 947)],
}

# Filled GX arrowheads and the hooked return have distinct silhouettes.
ARROWS = {
    'short-arrow': 'M 0 .35 H .35 V 0 L 1 .5 L .35 1 V .65 H 0 Z',
    'arrow': 'M 0 .38 H .55 V 0 L 1 .5 L .55 1 V .62 H 0 Z',
    'return': 'M 0 .6 L .45 .17 V .48 H .90 V 0 H 1 V .74 H .45 V 1 Z',
}


# Dimensions are in SX design pixels, relative to the row baseline. These
# signs have optical extents of their own (raised powers, the hanging comma,
# the low underscore). Their photo ink boxes only select horizontal centres.
SYMBOLS = {
    'short-arrow': (19, 13, -4), 'arrow': (57, 19, -1), 'return': (55, 20, -1),
    '∂': (17, 23, 0), 'Σ': (23, 23, 0),
    'root-x': (19, 16, -22), 'root-y': (39, 25, 0),
    '(': (10, 24, 2), ')': (10, 24, 2), '#': (19, 20, 0),
    '[': (10, 23, 2), ']': (10, 23, 2), '_': (36, 4, 1),
    '≪': (26, 18, -1), '≫': (26, 18, -1), '″': (12, 14, -7),
    '=': (24, 11, -4), '\ue119': (9, 13, 3), 'π': (26, 20, 0),
    '∠': (35, 26, 0), '{': (12, 24, 2), '}': (12, 24, 2), ':': (6, 19, 0),
}


def draw_integral(face, font, cx, baseline, color):
    """The same 20 × 25 outline on both 48s, descending one pixel."""
    fit_glyph(face, font, '∫', cx, baseline+1-25/2, 20, 25, color)


def angle(face, font, cx, baseline, width, height, color):
    # The SX master has two contours, the rays and their angle mark. On
    # the GX print the mark spans more of the opening and meets the foot
    # near its end. Register those same two outlines separately.
    glyph, _ = outline(font, '∠')
    coords, ends, _ = glyph.getCoordinates(font['glyf'])
    x0, x1, y0, y1 = glyph.xMin, glyph.xMax, glyph.yMin, glyph.yMax
    start = 0
    for i, end in enumerate(ends):
        contour = []
        for x, y in coords[start:end+1]:
            u, v = (x-x0)/(x1-x0), (y-y0)/(y1-y0)
            if i == 0:
                u -= .14*v
            else:
                u = .80 + (u-.66)*.83
                v = .09 + (v-.09)*1.65
            contour.append((cx+width*(u-.5), baseline-height*v))
        face.path([('M', [contour[0]]), *(('L', [p]) for p in contour[1:])],
                  color, (cx, baseline))
        start = end + 1


def shift_legends(face, code, key_y, ink_bounds, font, root_y):
    baseline = key_y - 14
    # Same cap height and width scale as the SX shifted capitals. Text Y is
    # the centre of H, independent of descenders, overshoots and word width.
    em = 20 * .88 * font['head'].unitsPerEm / outline(font, 'H')[0].yMax
    for color, labels in groupby(SHIFTS.get(code, ()), key=lambda entry: entry[1]):
        parts = list(labels)
        center = (parts[0][2] + parts[-1][3]) / 2
        with face.artwork(center, baseline - 10):
            for label, _, left, right in parts:
                top = 1309 if label == 'root-y' else key_y-57
                bottom = 1313 if label == 'root-x' else key_y-4
                x, _, w, _ = ink_bounds((left, top, right-left, bottom-top), color)
                cx = x+w/2
                draw_shift_part(face, code, label, color, cx, baseline, em, font, root_y)


def draw_shift_part(face, code, label, color, cx, baseline, em, font, root_y):
    if label == '∫':
        draw_integral(face, font, cx, baseline, color)
        return
    metrics = SYMBOLS.get(label)
    if label == '\ue118':
        metrics = (22, 19, 0) if code == 44 else (18, 15, -20)
    elif label == '2':
        metrics = (11, 16, -19)
    elif label == '\ue132':
        metrics = (19, 19, 0)
    if metrics is None:
        face.add(f'text {cx:g} {baseline-10:g} {em:.3f} {color} center medium '
                 f'yscale {1/.88:.5f} "{label}"')
        return
    width, height, offset = metrics
    bottom = baseline + offset
    center = (cx, bottom-height/2)
    if label == 'root-y' or label in ARROWS:
        master = root_y if label == 'root-y' else ARROWS[label]
        transform = Transform().translate(cx-width/2, bottom-height).scale(width, height)
        draw_path(face, master, transform, color, center)
    elif label == '∠':
        angle(face, font, cx, bottom, width, height, color)
    elif label == ':':
        for y in (bottom-height, bottom-width):
            face.rect(cx-width/2, y, width, width, 'fill '+color, width/2)
    else:
        fit_glyph(face, font, '\ue103' if label == 'root-x' else label,
                  *center, width, height, color)
