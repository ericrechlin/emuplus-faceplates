#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the 10B and 20S scripts without redrawing the artwork."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'adaptive/42'), str(ROOT / 'tests')]
from check_bindings import stroke


def main():
    if not (ROOT / 'photo/42').is_dir():
        print('NOT COMPLETE: the Photo scripts are needed')
        return 77
    import make_pioneer_bert as bert
    from skin_layout import Layout

    with TemporaryDirectory() as tmp:
        reference, destination = Path(tmp) / 'input', Path(tmp) / 'output'
        reference.mkdir()
        Layout('42').assemble(destination)
        (reference / 'keyb10b.kmi').write_text('# Original keyboard shared by both models\n')
        for model in ('10b', '20s'):
            name = f'real{model}-xxxl'
            script = (destination / name / f'{name}.kml').read_bytes()
            (reference / f'{name}.kml').write_bytes(script.replace(b'Offset 119 114', b'Offset 119 111'))
            for file in (f'{model}.ico', f'{name}.png'):
                (reference / file).touch()
        drawing = ('source standard_shift_font voyager_segments draw_case draw_nameplate '
                   'bert_annunciators draw_keys add_compact_layout copy_pioneer_fonts photo_kml_bytes')
        with patch.multiple(bert, **{name: Mock(return_value=b'') for name in drawing.split()}):
            bert.generate(reference, None, destination)
        for model, keyboard, expected in [('10b', 'keyb10b-single-shift.kmi', [61, 41]),
                                          ('10b-new', 'keyb10b-single-shift.kmi', [61, 41]),
                                          ('20s', 'keyb10b.kmi', [51, 32])]:
            folder = destination / f'real{model}-xxxl'
            assert f'Include "{keyboard}"' in (folder / f'real{model}-adaptive-body.kmi').read_text()
            assert (folder / keyboard).read_bytes() == (ROOT / 'shared/42/common' / keyboard).read_bytes(), model
            assert stroke((folder / keyboard).read_text('latin1'), 69) == expected
    print('10B, 10B New Style and 20S keep their own keyboards and E keys')
    return 0


if __name__ == '__main__':
    sys.exit(main())
