"""Straight-edged program delimiters and arrows on the 49-series keyboards."""

# Each contour is implicitly closed by the face renderer. Coordinates are
# fractions of the printed mark's ink box, with y increasing downwards.
CHEVRON = ((0,.50), (.93,0), (1,.20), (.43,.50), (1,.80), (.93,1))


def draw(face, symbol, bounds, ink, *, model_x=False):
    x, y, right, bottom = bounds
    width, height = right-x, bottom-y

    def polygon(points):
        face.polygon(ink, *((x+px*width, y+py*height) for px, py in points))

    if symbol == '≪≫':
        # Four six-sided chevrons. Mirror the right pair and leave a
        # slightly larger word space between opening and closing quotes.
        for offset, direction in ((0,1), (.22,1), (.78,-1), (1,-1)):
            polygon([(offset + direction*.22*px, py) for px, py in CHEVRON])
    elif symbol == '↵':
        # The 49G prints a much taller arrowhead beside the upright.
        cy, head, tail = (.56, .30, .92) if model_x else (.70, .30, .89)
        polygon(((0,cy), (head,2*cy-1), (head,cy-.09), (tail,cy-.09),
                 (tail,0), (1,0), (1,cy+.09), (head,cy+.09), (head,1)))
    elif symbol == '→':
        half = .12 if model_x else .17
        polygon(((0,.5-half), (.67,.5-half), (.67,0), (1,.5), (.67,1),
                 (.67,.5+half), (0,.5+half)))
    else:
        raise ValueError(symbol)
