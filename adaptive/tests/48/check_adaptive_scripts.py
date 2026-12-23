"""Regenerate the 39G orientation pair from the checked-in portrait and Photo KML."""
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import ROOT, Layout

if not (ROOT / 'photo' / '48').is_dir():
    print('NOT COMPLETE: this check also needs the Photo faceplates (the source package for photo)')
    raise SystemExit(77)

layout = Layout('48')
sys.modules['layout'] = layout          # the generators import theirs

skins = layout.view()
sys.path.insert(0, str(skins))
# Only portrait generation needs the artwork tools. Keep the script
# writer and the landscape generator real and run with stock Python.
with patch.dict(sys.modules, {
    'make_face': SimpleNamespace(Face=object),
    'make_pioneer_dual_shift': SimpleNamespace(draw_path=None),
    'fontTools.misc.transform': SimpleNamespace(Transform=None),
    'fontTools.pens.recordingPen': SimpleNamespace(RecordingPen=None),
    'fontTools.pens.transformPen': SimpleNamespace(TransformPen=None),
    'fontTools.svgLib.path': SimpleNamespace(parse_path=None),
    'PIL': SimpleNamespace(Image=None),
}):
    from realcalcs import write_adaptive_scripts

source = skins / 'real39g-l'
prefix = 'real39g-adaptive'
with TemporaryDirectory() as tmp:
    out = Path(tmp) / source.name
    out.mkdir()
    copyfile(source / f'{prefix}.face', out / f'{prefix}.face')
    script = (source / 'real39g-l.kml').read_text(encoding='cp1252')
    write_adaptive_scripts(out, prefix, script, '39G')
    for suffix in ('-body.kmi', '-global.kmi', '.kml', '-compact.kml',
                   '-landscape-global.kmi', '-landscape.face',
                   '-landscape.kml', '-landscape-compact.kml'):
        name = prefix + suffix
        assert (out / name).read_bytes() == (source / name).read_bytes(), name
print('PASS 39G Adaptive button body, portrait and landscape scripts and landscape face')
