"""Check the skin generators against the shipped KML without the artwork sources."""
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import ROOT, Layout

if not (ROOT / 'photo' / '42').is_dir():
    print('NOT COMPLETE: this check also needs the Photo faceplates (the source package for photo)')
    raise SystemExit(77)

layout = Layout('42')
sys.modules['layout'] = layout          # the generators import theirs

skins = layout.view()
sys.path.insert(0, str(skins))
from make_face import photo_kml_bytes, skin_title


def source_sprites(script, model):
    """The minus, the arrows and the six chevrons as they were before photo_kml_bytes gave them a row above."""
    if model.split()[0] not in {'14B', '22S', '32S', '32SII'}:
        return script
    script, count = re.subn(
        rb'(Size (?:40|36|38) )(13|41|70)(\r?\n\tOffset \d+ )(\d+)(\r?\n\tDown (?:736|8|1105) )(2569|2511)\b',
        lambda m: b'%s%d%s%d%s%d' % (m[1], int(m[2]) - 1, m[3], int(m[4]) + 1, m[5], int(m[6]) + 1), script)
    assert count == 8, model
    return script


def check_titles():
    mismatches = []
    titles = set()
    for path in sorted(skins.glob('real*/*.kml')):
        expected = path.read_bytes()
        title, model, style = re.search(
            rb"""Title\s+("Eric's Real HP[ -]([^,]+), ([^"]+)")""", expected).groups()
        # The Windows chooser compares titles without regard to case.
        assert title.lower() not in titles, (path, 'duplicate chooser entry', title)
        titles.add(title.lower())
        model = model.decode('cp1252')
        if style == b'Photo':
            # Reconstruct the source title and sprites, preserving the rest of the KML.
            original = f'"Eric\'s Real HP {model}"'.encode('cp1252')
            actual = photo_kml_bytes(source_sprites(expected, model).replace(title, original), model)
        else:
            generated = skin_title(model, style.decode('cp1252'))
            actual = expected.replace(title, f'"{generated}"'.encode('cp1252'))
        if actual != expected:
            mismatches.append(path.name)
    assert not mismatches, mismatches
    assert len(titles) == 97, len(titles)
    print(f'{len(titles)} unique skin titles verified')


if __name__ == '__main__':
    check_titles()
