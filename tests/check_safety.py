#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run a small generator on one disposable portrait."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
GENERATOR = """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import skin_layout

skin_layout.ROOT = Path.cwd()
layout = skin_layout.Layout('48')
stage = layout.stage()
face = Path(sys.argv[2])
copy = stage / 'real48gx-xxxl' / face.name
"""


class GeneratorTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.face = self.root / 'adaptive/48/48gx/real48gx-adaptive/real48gx-adaptive.face'
        self.face.parent.mkdir(parents=True)
        self.face.write_bytes(b'original' * 128)
        (self.root / 'photo/48').mkdir(parents=True)

    def run_generator(self, steps):
        return subprocess.run([sys.executable, '-B', '-c', GENERATOR + steps + '\nlayout.finish()',
                               TOOLS, self.face], cwd=self.root, env={**os.environ, 'TMPDIR': str(self.root)},
                              text=True, capture_output=True)

    def test_interrupted_generation(self):
        run = self.run_generator("copy.write_bytes(b'partial')\nraise OSError('generation stopped')")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('generation stopped', run.stderr)
        self.assertEqual(self.face.read_bytes(), b'original' * 128)

    def test_short_write(self):
        run = self.run_generator("""
import resource
copy.write_bytes(b'new' * 512)
resource.setrlimit(resource.RLIMIT_FSIZE, (256, 256))
""")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('File too large', run.stderr)
        self.assertEqual(self.face.read_bytes(), b'original' * 128)
        self.assertEqual(list(self.face.parent.iterdir()), [self.face])

    def test_explicit_failure(self):
        run = self.run_generator("copy.write_bytes(b'partial')\nraise SystemExit(2)")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(self.face.read_bytes(), b'original' * 128)

    def test_external_edit_to_input(self):
        run = self.run_generator("face.write_bytes(b'edited')")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.face.read_bytes(), b'edited')

    def test_external_edit_to_output(self):
        run = self.run_generator("""
copy.write_bytes(b'generated')
face.write_bytes(b'edited')
(stage / 'real48gx-xxxl/real48gx-adaptive-new.txt').write_bytes(b'new')
""")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(self.face.name, run.stderr)
        self.assertEqual(self.face.read_bytes(), b'edited')
        self.assertFalse(self.face.with_name('real48gx-adaptive-new.txt').exists())

    def test_deleted_output(self):
        run = self.run_generator("copy.write_bytes(b'generated')\nface.unlink()")
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(self.face.exists())

    def test_refresh(self):
        view = self.root / 'view'
        tool = [sys.executable, '-B', '-c', """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import skin_layout
skin_layout.ROOT = Path.cwd()
skin_layout.Layout('48').assemble(Path('view'))
""", TOOLS]

        def refresh():
            return subprocess.run(tool, cwd=self.root, capture_output=True, text=True)

        self.assertEqual(refresh().returncode, 0)
        directory = view / 'real48gx-xxxl'
        generated = directory / self.face.name
        self.face.write_bytes(b'revised')
        self.assertEqual(refresh().returncode, 0)
        self.assertEqual(generated.read_bytes(), b'revised')
        personal = directory / 'my.face'
        personal.write_bytes(b'personal')
        refresh()
        self.assertEqual(personal.read_bytes(), b'personal')
        personal.unlink()
        generated.write_bytes(b'edited')
        self.assertNotEqual(refresh().returncode, 0)
        self.assertEqual(generated.read_bytes(), b'edited')
        self.face.unlink()
        refresh()
        self.assertEqual(generated.read_bytes(), b'edited')


if __name__ == '__main__':
    unittest.main()
