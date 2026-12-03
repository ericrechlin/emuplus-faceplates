"""Eric Rechlin's shiftkey-legend.png.

Coordinates follow the supplied 729 × 502 drawing. The top and bottom
terminals are tangent to the two 45-degree sides of the point.
"""
from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

# From the open tail, around the point, back to the open tail.
ARROW = ('M 498 463 L 498 329 C 498 308 481 292 461 292 L 250.5 292 '
         'L 314.5 356 C 348 390 299 435 267 403 L 119 256.5 L 267.5 108 '
         'C 300 75.5 348 123 315 156 L 251 220 L 512 220 '
         'C 544 220 570 246 570 278 L 570 463')
FIELD = ('L 597 463 C 643 463 681 425 681 379 L 681 130 '
         'C 681 84 644 46 597 46 L 145 46 C 99 46 61 84 61 130 '
         'L 61 379 C 61 425 99 463 145 463 Z')


def outline(right=False):
    pen = RecordingPen()
    mirror = Transform(-1, 0, 0, 1, 742, 0) if right else Transform()
    parse_path(ARROW + ' ' + FIELD, TransformPen(pen, mirror))
    return pen


def draw_key(face, draw_path, x, y, width, height, right, ink, cap, when):
    # The field stays inset from the bevel. The arrow is registered at
    # the open lower edge and scales isotropically about that edge on resize.
    face.rect(x, y, width, height, 'fill ' + ink, height * 84 / 417, when)
    scale = min(width / 620, height / 417)
    anchor = (x + width / 2, y + height)
    transform = (Transform().translate(*anchor).scale(-scale if right else scale, scale)
                 .translate(-371, -463))
    draw_path(face, ARROW + ' Z', transform, cap, anchor, when)
