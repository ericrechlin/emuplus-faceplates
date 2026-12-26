"""Build the bundled terminal fonts from the upstream regular TTF files."""
import argparse
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

import layout


# Printable Latin sent to the HP-IL display, plus HP-71 mu, sigma and
# the insert cursor. The display renders individual cells without shaping.
CHARACTERS = {*range(0x20, 0x7F), 0x03BC, 0x03A3, 0x2190}
FONTS = (
    ('JetBrainsMono-Regular.ttf', 'JetBrainsMono-Terminal.ttf', 'JetBrains Mono Terminal'),
    ('CascadiaCode-Regular.ttf', 'Emu71TerminalCode-Regular.ttf', 'Emu71 Terminal Code'),
)


def build(source, output, family):
    with TTFont(source, recalcTimestamp=False) as font:
        missing = CHARACTERS - font.getBestCmap().keys()
        if missing:
            raise ValueError(f'{source.name} lacks {sorted(missing)}')

        options = subset.Options()
        options.drop_tables += ['GDEF', 'GPOS', 'GSUB']
        options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 8, 9, 11, 12, 13, 14]
        options.name_legacy = True
        options.name_languages = ['*']
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=CHARACTERS)
        subsetter.subset(font)

        # In particular, the Microsoft license reserves "Cascadia Code".
        # Give the modified fonts distinct family and PostScript names.
        postscript = family.replace(' ', '') + '-Regular'
        names = font['name']
        values = {
            1: family,
            3: f'{postscript}; {font["head"].fontRevision:.3f}',
            4: f'{family} Regular',
            6: postscript,
            13: 'This Font Software is licensed under the SIL Open Font License, Version 1.1.',
            14: 'https://openfontlicense.org/',
        }
        for record in names.names:
            if record.nameID in values:
                record.string = values[record.nameID]
        font.save(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('upstream_fonts', type=Path, help='directory containing the two regular TTFs')
    args = parser.parse_args()
    for source, output, family in FONTS:
        build(args.upstream_fonts / source, layout.stage() / 'real71b-adaptive' / output, family)
    layout.finish()
