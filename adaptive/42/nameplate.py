"""Emit reusable nameplate artwork in the face path format.

To refresh the outlines from the design source (requires freetype-py):
    python3 adaptive/42/nameplate.py "/local/path/Eurostile Extended Regular.ttf"
"""
import json
import os
from functools import lru_cache
from math import radians, tan
from pathlib import Path

from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen

# NAMEPLATE_OUTLINES may point at a copy kept outside the repository.
OUTLINES = Path(os.environ.get('NAMEPLATE_OUTLINES')
                or Path(__file__).with_name('nameplate-outlines.json'))
SUBTITLE = ('ADVANCED SCIENTIFIC CALCULATOR BUSINESS CONSULTANT RPN '
            '50th Anniversary Limited Edition12389')
PIONEER_CAPTIONS = 'BUSINESS SCIENTIFIC 50th Anniversary Limited Edition'
MODELS = '28S19B4RPN'
# FreeType outline expansion in source units (667-unit original cap height).
MODEL_WEIGHT = (140, 90)
PIONEER_WEIGHT = (180, 132)
PIONEER_RPN_WEIGHT = (196, 144)
PIONEER_SUBTITLE_BOOST = (20, 16)
PIONEER_SLANT = tan(radians(11))
SHEAR = {'subtitle': .28, 'pioneer-caption': .28, 'model': .34, 'business': .34}


# The 32S's squared 3 has open left terminals on both bowls and a short waist.
PIONEER_THREE = [
    ('M', [(85, 570)]),
    ('C', [(86, 755), (202, 805), (437, 805)]),
    ('L', [(637, 805)]),
    ('C', [(872, 805), (968, 734), (968, 570)]),
    ('C', [(968, 479), (931, 435), (858, 410)]),
    ('C', [(936, 391), (975, 342), (975, 246)]),
    ('C', [(975, 51), (877, -7), (619, -7)]),
    ('L', [(364, -7)]),
    ('C', [(139, -7), (48, 62), (48, 260)]),
    ('L', [(284, 260)]),
    ('C', [(284, 198), (316, 185), (390, 185)]),
    ('L', [(607, 185)]),
    ('C', [(690, 185), (719, 203), (719, 264)]),
    ('C', [(719, 322), (691, 336), (613, 336)]),
    ('L', [(370, 336)]),
    ('L', [(370, 483)]),
    ('L', [(615, 483)]),
    ('C', [(693, 483), (716, 497), (716, 555)]),
    ('C', [(716, 604), (682, 614), (602, 614)]),
    ('L', [(428, 614)]),
    ('C', [(368, 614), (329, 606), (324, 570)]),
    ('L', [(85, 570)]),
]


def business_nine(commands):
    # Shorten the upward curl of the bottom stroke to open the aperture.
    replacements = {(63, 281): (67, 209), (284, 281): (284, 209),
                    (63, 142): (67, 131), (284, 178): (284, 175)}
    return [(op, [replacements.get(tuple(p), p) for p in points]) for op, points in commands]


@lru_cache
def outlines():
    if not OUTLINES.is_file():
        raise SystemExit(f'{OUTLINES.name} is missing: outlines of a commercial font, not included (adaptive/README.md)')
    return json.loads(OUTLINES.read_text(encoding='utf-8'))


def draw_nameplate_text(face, message, x, y, width, height, ink, *, style='subtitle',
                        spacing=(), angle=0, fitted_slant=False):
    """Place outlined lettering in an ink rectangle at the given top left."""
    glyphs = outlines()['model' if style == 'business' else style]
    advance = 0
    lettering = []
    for index, char in enumerate(message):
        step, commands = glyphs[char]
        offset = advance
        if style == 'business' and char == '9':
            offset -= 65
            commands = business_nine(commands)
        lettering.append((offset, commands))
        advance += step
        if index < len(spacing):
            advance += spacing[index]

    def slant(shear):
        paths = []
        bounds = BoundsPen(None)
        for offset, commands in lettering:
            transform = Identity.translate(offset, 0).transform((1, 0, shear, 1, 0, 0))
            path = [(op, tuple(transform.transformPoint(p) for p in points))
                    for op, points in commands]
            for op, points in path:
                {'M': bounds.moveTo, 'L': bounds.lineTo,
                 'Q': bounds.qCurveTo, 'C': bounds.curveTo}[op](*points)
            bounds.endPath()
            paths.append(path)
        return paths, bounds.bounds

    paths, (x0, y0, x1, y1) = slant(SHEAR.get(style, 0))
    if fitted_slant or style in ('pioneer', 'pioneer-rpn', 'pioneer-subtitle'):
        # Account for the different horizontal and vertical scales of
        # the fitted ink rectangle when applying the design-space angle.
        for _ in range(3):
            shear = PIONEER_SLANT * (height / (y1 - y0)) / (width / (x1 - x0))
            paths, (x0, y0, x1, y1) = slant(shear)
    fit = Identity.translate(x, y + height).scale(width / (x1 - x0), -height / (y1 - y0))
    fit = fit.translate(-x0, -y0)
    if angle:
        cx, cy = x + width / 2, y + height / 2
        fit = Identity.translate(cx, cy).rotate(radians(angle)).translate(-cx, -cy).transform(fit)
    for path in paths:
        if path:
            face.path(((op, tuple(fit.transformPoint(p) for p in points)) for op, points in path),
                      ink, (x, y))


def export_outlines(source):
    """Keep just the nameplate paths and their advances, with no font tables."""
    from ctypes import byref

    import freetype

    face = freetype.Face(str(source))
    styles = {}
    for style, letters, weight in (('subtitle', SUBTITLE, None), ('model', MODELS, MODEL_WEIGHT),
                                   ('pioneer', '012347BS', PIONEER_WEIGHT),
                                   ('pioneer-rpn', 'RPN', PIONEER_RPN_WEIGHT),
                                   ('pioneer-caption', PIONEER_CAPTIONS, PIONEER_SUBTITLE_BOOST),
                                   ('pioneer-subtitle', 'SCIENTIFIC STAT/MATH',
                                    (33 + PIONEER_SUBTITLE_BOOST[0],
                                     25 + PIONEER_SUBTITLE_BOOST[1]))):
        styles[style] = glyphs = {}
        for char in sorted(set(letters)):
            face.load_char(char, freetype.FT_LOAD_NO_SCALE)
            slot = face.glyph
            outline = slot.outline
            advance = slot.advance.x
            if weight:
                error = freetype.FT_Outline_EmboldenXY(byref(outline._FT_Outline), *weight)
                if error:
                    raise freetype.FT_Exception(error)
                advance += weight[0]
            commands = []

            def add(op):
                def capture(*args):
                    commands.append((op, [(p.x, p.y) for p in args[:-1]]))
                    return 0
                return capture

            outline.decompose(None, add('M'), add('L'), add('Q'), add('C'))
            if style == 'pioneer' and char == '3':
                commands = PIONEER_THREE
            if style == 'pioneer' and char == '4':
                # Retain the counter's size when fitting the heavier outline.
                original = styles['model'][char][1]
                start = next(i for i, (op, _) in enumerate(commands[1:], 1) if op == 'M')
                original_start = next(i for i, (op, _) in enumerate(original[1:], 1) if op == 'M')
                commands[start:] = [
                    (op, [(round(520 + (px - 520) * 1.07), round(385 + (py - 385) * 1.07))
                          for px, py in points])
                    for op, points in original[original_start:]
                ]
            if style == 'pioneer' and char in '2S':
                # Move the terminals away from the returning stroke.
                terminals = {
                    '2': {(321, 420): (321, 477), (66, 420): (66, 477)},
                    'S': {(82, 340): (82, 245), (343, 340): (343, 245),
                          (343, 260): (343, 239), (1003, 482): (1003, 558),
                          (742, 482): (742, 558)},
                }[char]
                commands = [(op, [terminals.get(p, p) for p in points]) for op, points in commands]
            glyphs[char] = [advance, commands]
    # One record per glyph keeps the generated outlines readable in diffs.
    records = []
    for style, glyphs in styles.items():
        entries = ',\n'.join(f'    {json.dumps(char)}: {json.dumps(glyph)}'
                             for char, glyph in glyphs.items())
        records.append(f'  "{style}": {{\n{entries}\n  }}')
    OUTLINES.write_text('{\n' + ',\n'.join(records) + '\n}\n', encoding='utf-8')


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    export_outlines(parser.parse_args().source)
