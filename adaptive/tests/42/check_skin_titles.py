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
            # Reconstruct only the source title, preserving the rest of the KML.
            original = f'"Eric\'s Real HP {model}"'.encode('cp1252')
            actual = photo_kml_bytes(expected.replace(title, original), model)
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
