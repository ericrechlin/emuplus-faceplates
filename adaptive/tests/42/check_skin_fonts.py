"""Check the font assets and references of every packaged Emu42 face."""
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('42')


def check_fonts(skins):
    seen = set()
    for directory in sorted(skins.glob('real*')):
        name = directory.name.rsplit('-', 1)[0] + '-adaptive'
        files = {path.name for path in directory.glob('*.ttf')}
        assert files, directory
        for filename in files:
            assert re.fullmatch(re.escape(name) + r'-[a-z0-9-]+-(regular|medium|bold)\.ttf',
                                filename), filename
            assert filename.casefold() not in seen, filename
            seen.add(filename.casefold())
        for face in directory.glob('*.face'):
            references = set(re.findall(r'^font \w+ "([^"]+)"$', face.read_text(encoding='utf-8'), re.M))
            assert references == files, (face, references ^ files)
    return len(seen)


if __name__ == '__main__':
    print(f'{check_fonts(layout.view())} face-scoped fonts verified')
