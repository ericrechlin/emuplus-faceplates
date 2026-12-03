"""Reuse finished 49g+ legend groups, including their original font outlines."""
import re
import shlex

import pathops
from fontTools.misc.transform import Identity
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont


# Registration points of the named legend groups in real49gp-adaptive.face.
SHIFT = {
    'e^x': (136.5,1421.5), 'x^2': (309.5,1418), 'x√y': (411.5,1415.5),
    '∑': (597,1418.5), '10^x': (143.5,1541.5), '≠': (307,1541),
    '=': (419,1541), '<': (600,1541), '>': (775,1540),
    '[]': (838.5,1663.5), 'quotes': (946.5,1665.5),
    '()': (837.5,1798), '_': (948,1806.5), '#': (662.5,1939.5),
    '{}': (839,1937), '∞': (315.5,2077.5), '::': (483,2078),
    'π': (661,2076), ',': (779,2077)
}
PRIMARY = {'’':43, 'Y^X':51, '√X':52, '+/−':62, '1/X':64, '÷':65,
           '×':75, '−':85, '+':95, '•':103}


def read_masters(directory):
    fonts = {w: TTFont(directory / f'BezelSans-{w.title()}.ttf')
             for w in ('regular','medium','bold')}
    face = (directory / 'real49gp-adaptive.face').read_text()
    groups = re.findall(r'# artwork (legend|primary)\nstretch-anchor (\S+) (\S+)\n'
                        r'(.*?)\nstretch-anchor none', face, re.S)
    by_anchor = {(float(x),float(y)): group for role,x,y,group in groups if role == 'legend'}
    by_key = {int(group.split()[2]):group for role,_,_,group in groups
              if role == 'primary' and group.startswith('when key ') and group.split()[3] == '0'}
    masters = {}
    selected = {word: by_anchor[point] for word,point in SHIFT.items()}
    selected.update({word: by_key[code] for word,code in PRIMARY.items()})
    for word, group in selected.items():
        pen = RecordingPen()
        for line in group.replace('\npath+ ', ' ').splitlines():
            if word in PRIMARY:
                line = line.removeprefix(f'when key {PRIMARY[word]} 0 ')
            fields = shlex.split(line)
            if word in PRIMARY and 'white' not in fields:
                continue  # alphabet patch in the same primary group
            kind = fields[0]
            if kind == 'text':
                x,y,size = map(float,fields[1:4])
                weight = next((w for w in ('bold','medium') if w in fields), 'regular')
                font = fonts[weight]
                sx = size/font['head'].unitsPerEm
                sy = sx * float(fields[fields.index('yscale')+1])
                transform = Identity.translate(x,y+font['glyf']['H'].yMax*sy/2).scale(sx,-sy)
                for char in fields[-1]:
                    name = font.getBestCmap()[ord(char)]
                    target = TransformPen(pen,transform)
                    if char == '1':
                        # Keep the shaft of the donor 1 and omit its shoulder.
                        glyph = font['glyf'][name]
                        r = glyph.xMax
                        stroke = round((glyph.yMax-glyph.yMin)*.145)
                        parse_path(f'M {r} {glyph.yMin} V {glyph.yMax} h {-stroke} V {glyph.yMin} Z',target)
                    else:
                        font.getGlyphSet()[name].draw(target)
                    transform = transform.translate(font['hmtx'][name][0],0)
            elif kind == 'path':
                commands = ' '.join(fields[fields.index('M'):])
                parse_path(commands.replace(' M ', ' Z M ')+' Z', pen)
            elif kind in ('rect','ellipse'):
                # The 49g+ divide sign is a pill and two discs.
                x,y,w,h = map(float,fields[1:5])
                r = float(fields[fields.index('radius')+1]) if kind == 'rect' else w/2
                parse_path(f'M {x+r} {y} h {w-2*r} a {r} {r} 0 0 1 0 {h} '
                           f'h {2*r-w} a {r} {r} 0 0 1 0 {-h} Z', pen)
            else:
                raise ValueError(f'Unsupported 49g+ artwork for {word}: {line}')
        if not pen.value:
            raise ValueError(f'Empty 49g+ master: {word}')
        masters[word] = pen

    # Retain the Bezel Sans lower bowl and counter. Turn the open upper
    # terminal of the partial back down toward the bowl on the Model X.
    pen = RecordingPen()
    font = fonts['medium']
    font.getGlyphSet()[font.getBestCmap()[ord('∂')]].draw(pen)
    pen.value[2:5] = [
        ('qCurveTo', ((540,503),(492,760),(325,772),(235,670))),
        ('lineTo', ((270,605),)),
        ('qCurveTo', ((336,683),(415,668),(440,526),(424,367))),
    ]
    masters['∂'] = flipped(pen)

    # Bend the two straight sides of the 49g+ integral's stem into an S,
    # retaining its original terminals.
    pen = RecordingPen()
    font.getGlyphSet()[font.getBestCmap()[ord('∫')]].draw(pen)
    pen.value[5] = ('qCurveTo', ((554,637),(528,745)))
    pen.value[11] = ('qCurveTo', ((63,-45),(91,-153)))
    # Preserve the tangents where the stem meets the terminal quadratics.
    # The paired flanks follow the same lateral displacement up the stem.
    pen.value[8:9] = [
        ('curveTo', ((269,575),(202,520),(202,466))),
        ('curveTo', ((202,361),(279,251),(279,146))),
        ('curveTo', ((279,93),(239,40),(236,-15))),
    ]
    pen.value[2:3] = [
        ('curveTo', ((349,15),(390,72),(390,125))),
        ('curveTo', ((390,230),(313,340),(313,445))),
        ('curveTo', ((313,499),(379,553),(383,606))),
    ]
    masters['∫'] = flipped(pen)
    return masters


# Stroke reductions in fractions of the short side of the fitted ink box.
# Use a vector offset on the finished outline, preserving the curved counters.
LIGHTER = {'e^x':.018, '10^x':.015, 'x^2':.015, 'x√y':.01, '≠':.04,
           '<':.045, '>':.045, 'quotes':.045, '∞':.09, '#':.025, 'π':.025,
           'Y^X':.02, '√X':.02, '÷':.035,
           '×':.085, '+':.09}


def lighten(curve, transform, amount):
    path = pathops.Path()
    curve.replay(TransformPen(path.getPen(),transform))
    path.simplify()
    border = pathops.Path(path)
    border.stroke(amount, pathops.LineCap.BUTT_CAP, pathops.LineJoin.MITER_JOIN, 4)
    result = RecordingPen()
    pathops.op(path,border,pathops.PathOp.DIFFERENCE).draw(result)
    return result


def flipped(pen):
    result = RecordingPen()
    pen.replay(TransformPen(result, Identity.scale(1,-1)))
    return result
