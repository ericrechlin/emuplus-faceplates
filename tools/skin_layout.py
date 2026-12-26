# SPDX-License-Identifier: GPL-2.0-or-later
"""Where the faceplate files are.

adaptive/<n>/, photo/<n>/ and shared/<n>/ hold the files of Emu<n>+ that only the Adaptive packages,
only the Photo packages, or both need. In each of them <model>/<faceplate>/ holds one faceplate,
<model>/ what the faceplates of a model share and common/ what several models share.

The packer, the tests and the generators work on a view: one flat folder per entry of VIEWS, with
everything those faceplates need. A view leaves out what is not there, so each source package works
by itself. A generator needs both.

    python3 tools/skin_layout.py 42 [DIR]      writes the view (default: build/skins/42)
"""
import atexit
import json
import shutil
import sys
import tempfile
from contextlib import ExitStack
from functools import cached_property
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLES = ('adaptive', 'photo')
PARTS = ('shared', *STYLES)

# view folder: (source folders, later ones win; names taken from common/)
VIEWS = {}
VIEWS['28'] = {
    'real28c-xl': (['28c', '28c/real28c-adaptive', '28c/real28c-xl'],
        []),
}
VIEWS['42'] = {
    'real10b-new-xxxl': (['10b-new/real10b-new-adaptive'],
        ['10b.ico', 'keyb10b-single-shift.kmi']),
    'real10b-xxxl': (['10b/real10b-adaptive', '10b/real10b-xxxl'],
        ['10b.ico', 'keyb10b-single-shift.kmi']),
    'real14b-50th-xxxl': (['14b-50th', '14b-50th/real14b-50th-adaptive', '14b-50th/real14b-50th-xxxl'],
        ['14b.ico', 'keyb14b.kmi']),
    'real14b-xxxl': (['14b', '14b/real14b-adaptive', '14b/real14b-xxxl'],
        ['14b.ico', 'keyb14b.kmi']),
    'real17b-xxxl': (['17b', '17b/real17b-adaptive', '17b/real17b-xxxl'],
        ['keyb17b.kmi']),
    'real17bii-new-xxxl': (['17bii-new/real17bii-new-adaptive'],
        ['17bii.ico', 'keyb17b.kmi', 'keyb17bii.kmi']),
    'real17bii-xxxl': (['17bii', '17bii/real17bii-adaptive', '17bii/real17bii-xxxl'],
        ['17bii.ico', 'keyb17b.kmi', 'keyb17bii.kmi']),
    'real19bii-international-xl': (['19bii', '19bii/real19bii-international-adaptive'],
        []),
    'real19bii-xl': (['19bii', '19bii/real19bii-adaptive', '19bii/real19bii-xl'],
        []),
    'real20s-xxxl': (['20s', '20s/real20s-adaptive', '20s/real20s-xxxl'],
        ['keyb10b.kmi']),
    'real21s-xxxl': (['21s', '21s/real21s-adaptive', '21s/real21s-xxxl'],
        ['keyb10b.kmi']),
    'real22s-recessed-xxxl': (['22s', '22s/real22s-recessed-adaptive'],
        []),
    'real22s-xxxl': (['22s', '22s/real22s-adaptive', '22s/real22s-xxxl'],
        []),
    'real27s-recessed-xxxl': (['27s', '27s/real27s-recessed-adaptive'],
        []),
    'real27s-xxxl': (['27s', '27s/real27s-adaptive', '27s/real27s-xxxl'],
        []),
    'real28s-xl': (['28s', '28s/real28s-adaptive', '28s/real28s-xl'],
        []),
    'real32s-50th-xxxl': (['32s-50th/real32s-50th-adaptive'],
        ['32s.ico', 'keyb32s.kmi']),
    'real32s-recessed-xxxl': (['32s/real32s-recessed-adaptive'],
        ['32s.ico', 'keyb32s.kmi']),
    'real32s-xxxl': (['32s', '32s/real32s-adaptive', '32s/real32s-xxxl'],
        ['32s.ico', 'keyb32s.kmi']),
    'real32sii-new-xxxl': (['32sii-new/real32sii-new-adaptive', '32sii-new/real32sii-new-xxxl'],
        ['32sii.ico', 'keyb32sii.kmi']),
    'real32sii-xxxl': (['32sii/real32sii-adaptive', '32sii/real32sii-xxxl'],
        ['32sii.ico', 'keyb32sii.kmi']),
    'real42s-recessed-xxxl': (['42s', '42s/real42s-recessed-adaptive'],
        []),
    'real42s-xxxl': (['42s', '42s/real42s-adaptive', '42s/real42s-xxxl'],
        []),
}
VIEWS['48'] = {
    'real38g-xxxl': (['38g', '38g/real38g-adaptive', '38g/real38g-xxxl'],
        []),
    'real39g-l': (['39g', '39g/real39g-adaptive', '39g/real39g-l'],
        ['39g.ico', 'keyb3940.kmi', 'patch.39g']),
    'real39gp-l': (['39gp', '39gp/real39gp-adaptive', '39gp/real39gp-l'],
        ['keyb3940.kmi', 'patch.39g']),
    'real39gs-l': (['39gs', '39gs/real39gs-adaptive', '39gs/real39gs-l'],
        ['keyb3940.kmi', 'patch.39g']),
    'real40g-l': (['40g', '40g/real40g-adaptive', '40g/real40g-l'],
        ['39g.ico', 'keyb3940.kmi', 'patch.39g']),
    'real40gs-l': (['40gs', '40gs/real40gs-adaptive', '40gs/real40gs-l'],
        ['keyb3940.kmi', 'patch.39g']),
    'real48gii-l': (['48gii', '48gii/real48gii-adaptive', '48gii/real48gii-l'],
        ['hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch', 'keyb4950.kmi']),
    'real48gx-xxxl': (['48gx', '48g/real48g-adaptive', '48gp/real48gp-adaptive', '48gx/real48gx-adaptive', '48gx/real48gx-xxxl'],
        ['keyb48.kmi']),
    'real48sx-xxxl': (['48sx', '48s/real48s-adaptive', '48sx/real48sx-adaptive', '48sx/real48sx-xxxl'],
        ['keyb48.kmi']),
    'real49g-xxxl': (['49g', '49g/real49g-adaptive', '49g/real49g-xxxl'],
        ['hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch']),
    'real49gp-xxxl': (['49gplus', '49gplus/real49gp-adaptive', '49gplus/real49gp-xxxl'],
        ['hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch', 'keyb4950.kmi']),
    'real50g-xxxl': (['50g', '50g/real50g-adaptive', '50g/real50g-xxxl'],
        ['hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch', 'keyb4950.kmi']),
    'real50gblue-xxxl': (['50g', '50g/real50gblue-adaptive'],
        ['hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch', 'keyb4950.kmi']),
}
VIEWS['71'] = {
    'real71b-adaptive': (['71b', '71b/real71b-adaptive'],
        []),
    'real71b-xl': (['71b', '71b/real71b-xl'],
        []),
}
EMULATORS = tuple(VIEWS)


def prepare(stack, target, data):
    """Close a complete sibling file before touching the destination."""
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        stack.callback(temporary.unlink, missing_ok=True)
        output.write(data)
    if target.is_file():
        shutil.copymode(target, temporary)
    return temporary


class Layout:
    def __init__(self, number):
        self.number = number
        self.views = VIEWS[number]
        self.SKINS = ROOT / 'adaptive' / number      # the generators are here
        self._stage = None

    def folders(self, name):
        found = [ROOT / part / self.number / name for part in PARTS]
        return [folder for folder in found if folder.is_dir()]

    def sources(self, view):
        """{file name: its path in the repository} of one view folder."""
        folders, common = self.views[view]
        found = {name: path.relative_to(ROOT) for folder in self.folders('common')
                 for name in common if (path := folder / name).is_file()}
        for name in folders:
            for folder in self.folders(name):
                found.update((path.name, path.relative_to(ROOT)) for path in sorted(folder.iterdir()) if path.is_file())
        return found

    def assemble(self, destination, *, private=False):
        """Write the view; returns {(view, name): its path in the repository}."""
        origins = {}
        record = destination / '.skin-layout.json'
        if record.is_symlink() or destination.is_symlink():
            raise SystemExit(f'Cannot refresh a linked view: {destination}')
        previous = {}
        if record.exists():
            saved = json.loads(record.read_text(encoding='utf-8'))
            if saved.get('emulator') != self.number or not isinstance(saved.get('files'), dict):
                raise SystemExit(f'Unrecognised view record: {record}')
            previous = saved['files']
        fingerprints = {}

        def update(target, real):
            data = real.read_bytes()
            name = target.relative_to(destination).as_posix()
            if private:     # a fresh temporary folder
                target.write_bytes(data)
                return
            fingerprints[name] = sha256(data).hexdigest()
            if target.is_symlink():
                raise SystemExit(f'Refusing to replace a link: {target}')
            if target.is_file():
                current = target.read_bytes()
                if current == data:
                    return
                if previous.get(name) != sha256(current).hexdigest():
                    raise SystemExit(f'File changed outside the generator: {target}. Use a new view folder.')
            with ExitStack() as stack:
                prepare(stack, target, data).replace(target)

        for view in self.views:
            if (destination / view).is_symlink():
                raise SystemExit(f'Refusing to refresh a linked folder: {destination / view}')
            (destination / view).mkdir(parents=True, exist_ok=True)
            files = self.sources(view)
            for stale in (destination / view).iterdir():
                if stale.is_file() and stale.name not in files:
                    key = stale.relative_to(destination).as_posix()
                    if stale.is_symlink() or previous.get(key) != sha256(stale.read_bytes()).hexdigest():
                        raise SystemExit(f'Unrecognised or edited file: {stale}. Use a new view folder.')
                    stale.unlink()
            for name, real in files.items():
                update(destination / view / name, ROOT / real)
                origins[view, name] = real
        if self.SKINS.is_dir():
            for path in self.SKINS.iterdir():    # the scripts beside the model folders
                if path.is_file() and path.name != 'layout.py':
                    update(destination / path.name, path)
        if not private and fingerprints != previous:
            with ExitStack() as stack:
                data = json.dumps({'emulator': self.number, 'files': fingerprints}, sort_keys=True)
                prepare(stack, record, data.encode()).replace(record)
        return origins

    @cached_property
    def origins(self):
        """Bring the view up to date and return what each of its files comes from."""
        return self.assemble(ROOT / 'build' / 'skins' / self.number)

    def view(self):
        """The view, up to date."""
        self.origins
        return ROOT / 'build' / 'skins' / self.number

    def origin(self, path):
        """The checked-in file behind a file of the view."""
        return ROOT / self.origins[path.parent.name, path.name]

    def stage(self):
        """Private working copy. Call finish() only after successful generation."""
        if self._stage is not None:
            return self._stage
        absent = [style for style in STYLES if not (ROOT / style / self.number).is_dir()]
        if absent:
            raise SystemExit('A generator needs both kinds of faceplates. Unpack the source package for '
                             f'{absent[0]} over this one.')
        directory = Path(tempfile.mkdtemp(prefix=f'skins-{self.number}-'))
        self._discard = atexit.register(lambda: shutil.rmtree(directory, ignore_errors=True))
        self._origins = self.assemble(directory, private=True)
        self._original = {path: sha256(path.read_bytes()).digest()
                          for path in directory.rglob('*') if path.is_file()}
        self._stage = directory
        return directory

    def finish(self):
        """Write back on the normal path, so a failure reaches the caller."""
        if self._stage is not None:
            atexit.unregister(self._discard)
            stage, self._stage = self._stage, None
            self._keep(stage, self._origins)

    def _keep(self, stage, origins):
        """Put what a generator wrote into the view back where it belongs.

        Several views can hold the same shared file. Only edits to the staged
        copies count. Refuse conflicts with another copy or an outside save.
        """
        written = {}        # path in the repository: (new contents, the copy they come from)
        clashes = []

        def keep(path, target):
            data = path.read_bytes()
            if self._original.get(path) == sha256(data).digest():
                return
            if written.setdefault(target, (data, path))[0] != data:
                clashes.append((target, written[target][1], path))

        unknown = [p.name for p in stage.iterdir() if p.is_dir() and p.name not in self.views]
        for path in stage.iterdir():
            if path.is_file():
                keep(path, self.SKINS / path.name)
        for view, (folders, _) in self.views.items():
            for path in sorted(p for p in (stage / view).iterdir() if p.is_file()):
                if (view, path.name) in origins:
                    keep(path, ROOT / origins[view, path.name])
                    continue
                # a new file: the faceplate its name starts with
                faces = [f for f in folders if '/' in f]
                name = ([f for f in faces if path.name.startswith(f.split('/')[-1])] or faces)[0]
                keep(path, ROOT / ('adaptive' if '-adaptive' in name else 'photo') / self.number / name / path.name)
        if clashes:
            for target, first, second in clashes:
                print(f'{target.relative_to(ROOT)}: changed differently in {first.parent.name} and '
                      f'{second.parent.name}', file=sys.stderr)
            raise SystemExit(f'Nothing was written back. The files are in {stage}')
        with ExitStack() as stack:
            ready = {target: prepare(stack, target, data) for target, (data, _) in written.items()}
            # Check all destinations after the slow writes, before replacing any.
            for target, (_, path) in written.items():
                current = sha256(target.read_bytes()).digest() if target.is_file() else None
                if target.is_symlink() or current != self._original.get(path):
                    raise SystemExit(f'{target}: changed during generation. Nothing was written back. '
                                     f'The generated files are in {stage}')
            for target, temporary in ready.items():
                temporary.replace(target)
                print('wrote', target.relative_to(ROOT))
        if unknown:
            print('NOT written back, add these to VIEWS in tools/skin_layout.py:', unknown, 'in', stage)
        else:
            shutil.rmtree(stage)


def main(number=None):
    arguments = sys.argv[1:] if number else sys.argv[2:]
    number = number or (sys.argv[1] if len(sys.argv) > 1 else '')
    if number not in VIEWS:
        raise SystemExit('usage: skin_layout.py ' + '|'.join(EMULATORS) + ' [DIR]')
    out = Path(arguments[0]) if arguments else ROOT / 'build' / 'skins' / number
    print(f'{len(Layout(number).assemble(out))} files in {out}')


if __name__ == '__main__':
    main()
