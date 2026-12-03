"""Key-face outlines for the static Jost 3.710 subsets used on the HP 50g."""
from fontTools.pens.ttGlyphPen import TTGlyphPen


# Font units on the 650 instance's 700-unit cap height. The photographed
# diagonal strokes end in flats about as wide as a stem. Preserve the
# sidebearings and the ink width of each Jost capital.
BOLD_CAPITALS = {
    'N': [[(565, 700), (565, 250), (217, 700), (75, 700), (75, 0),
           (225, 0), (225, 450), (574, 0), (716, 0), (716, 700)]],
    'A': [[(180, 146), (548, 146), (507, 270), (217, 270)],
          [(361, 508), (539, 0), (723, 0), (723, 34), (451, 700),
           (271, 700), (0, 34), (0, 0), (184, 0)]],
    'V': [[(362, 180), (182, 700), (0, 700), (0, 665), (273, 0),
           (451, 0), (723, 665), (723, 700), (541, 700)]],
    'M': [[(225, 477), (382, 0), (496, 0), (653, 477), (686, 0),
           (844, 0), (785, 700), (580, 700), (439, 245), (298, 700),
           (93, 700), (35, 0), (193, 0)]],
    'W': [[(738, 195), (609, 700), (444, 700), (315, 195), (184, 700),
           (5, 700), (5, 662), (221, 0), (396, 0), (527, 474),
           (657, 0), (832, 0), (1048, 662), (1048, 700), (869, 700)]],
    # Keep the crossing diagonals. Blunt the four terminals and the
    # notches where the diagonals meet, visible on NXT and the lone X.
    'X': [[(451, 700), (342, 500), (317, 500), (205, 700), (12, 700),
           (12, 645), (199, 381), (199, 340), (5, 54), (5, 0),
           (202, 0), (317, 201), (342, 201), (455, 0), (661, 0),
           (661, 54), (461, 340), (461, 381), (647, 645), (647, 700)]],
    'K': [[(75, 700), (75, 0), (236, 0), (236, 700)],
          [(479, 700), (190, 367), (489, 0), (679, 0), (679, 39),
           (376, 372), (664, 660), (664, 700)]],
    'Z': [[(53, 560), (343, 560), (10, 44), (10, 0), (560, 0),
           (560, 135), (257, 135), (593, 656), (593, 700), (53, 700)]],
    'Y': [[(466, 700), (322, 427), (179, 700), (0, 700), (0, 660),
           (243, 286), (243, 0), (402, 0), (402, 288), (645, 660), (645, 700)]],
}


def revise_outlines(font, weight):
    cmap, glyf = font.getBestCmap(), font['glyf']
    cap = glyf[cmap[ord('H')]].yMax
    points, _, _ = glyf[cmap[ord('1')]].getCoordinates(glyf)
    left, right = sorted(x for x, y in points if y == 0)
    stem = right - left
    shoulder = cap - stem
    glyphs = {'1': [[(left - round(.82 * stem), shoulder), (left, shoulder),
                     (left, 0), (right, 0), (right, cap),
                     (left - round(.52 * stem), cap)]]}
    if weight == 'bold':
        glyphs.update(BOLD_CAPITALS)
    for char, contours in glyphs.items():
        pen = TTGlyphPen(None)
        for contour in contours:
            pen.moveTo(contour[0])
            for point in contour[1:]:
                pen.lineTo(point)
            pen.closePath()
        name = cmap[ord(char)]
        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        glyf[name] = glyph
        advance, _ = font['hmtx'][name]
        font['hmtx'][name] = advance, glyph.xMin
