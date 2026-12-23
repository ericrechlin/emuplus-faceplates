"""Key artwork shared by the 37-key Pioneer face generators."""

from make_face import Face


def side_label_left(x, width):
    # The outer well extends seven design units beyond the key on each side.
    return x + width + 7


class PioneerFace(Face):
    def model_number(self):
        return self.artwork(self.panel_left, 350, 'model')

    def description(self):
        return self.artwork(self.panel_right, 350, 'description')

    def key_states(self, code, x, y, w, h, *, shift_ink=None):
        """Draw the well and both caps, yielding the condition and center for the legend."""
        self.rect(x - 7, y - 5, w + 14, h + 13, 'gradient #242424 #585858', 17)
        self.rect(x - 5, y - 4, w + 10, h + 9, 'fill #0b0b0b', 16)
        y += 2
        for pressed in (0, 1):
            when = f'when key {code} {pressed} '
            # The renderer translates all pressed artwork up five design pixels.
            # The cap paints match the 48SX palette.
            self.rect(x + 1, y, w - 2, h - 3, 'gradient #434343 #111111', 14, when)
            cy = y + h / 2 - 3
            self.rect(x + 4, y + 4, w - 8, h - 12, 'gradient #272727 #191919', 11, when)
            self.rect(x + 5, y + 4, w - 10, 8, 'gradient #5e5e5ea0 #5e5e5e00', 4, when)
            self.rect(x + 4, y + 8, 13, h - 21,
                      'gradient #02020270 #02020200 horizontal', 6, when)
            self.rect(x + w - 17, y + 8, 11, h - 22,
                      'gradient #99999900 #99999942 horizontal', 5, when)
            with self.artwork(x + w / 2, cy):
                if shift_ink:
                    # Solid Pioneer legends measure about 100 x 71 in the scans.
                    self.rect(x + w / 2 - 50, cy - 35.5, 100, 71, 'fill ' + shift_ink, 10, when)
                yield when, cy
