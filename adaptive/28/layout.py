# SPDX-License-Identifier: GPL-2.0-or-later
"""The folders of the Emu28+ faceplates, for the generators here (tools/skin_layout.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from skin_layout import Layout, main

_layout = Layout('28')
SKINS, view, stage = _layout.SKINS, _layout.view, _layout.stage
finish = _layout.finish

if __name__ == '__main__':
    main('28')
