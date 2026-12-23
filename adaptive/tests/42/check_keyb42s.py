"""The HP-42S PC key map types letters through the ALPHA menus, as the 17BII map does.

A letter presses its group's menu key (F1 to F6, the top row) and then its own place in the group, with or
without Shift. Every calculator key that has a PC key of its own besides a letter stays reachable, and the
E key (EEX) has the backquote.
"""
from pathlib import Path
import re
import sys

KMI = Path(__file__).resolve().parents[3] / 'shared/42/42s/keyb42s.kmi'
GROUPS = ['ABCDE', 'FGHI', 'JKLM', 'NOPQ', 'RSTUV', 'WXYZ']
SHIFT = 16


def parse():
    tokens = []
    for raw in KMI.read_text(encoding='utf-8').splitlines():
        words = raw.split('#')[0].split()
        if words:
            tokens.append(words)
    blocks, at = {}, 0

    def tree():
        nonlocal at
        nodes = []
        while at < len(tokens):
            words = tokens[at]
            at += 1
            if words[0] == 'End':
                return nodes
            if words[0] == 'Else':
                nodes.append(('Else',))
            elif words[0] in ('IfPressed', 'IfFlag'):
                nodes.append((words[0], int(words[1]), tree()))
            else:
                nodes.append((words[0],) + tuple(int(w) for w in words[1:] if re.fullmatch(r'-?\d+', w)))
        return nodes

    while at < len(tokens):
        words = tokens[at]
        at += 1
        if words[0] == 'Scancode':
            blocks[int(words[1])] = tree()
    return blocks


def run(nodes, down, flags, pressed):
    for node in nodes:
        kind = node[0]
        if kind == 'Map' and down.get(node[1]):
            pressed.append(node[2])
        elif kind == 'Press':
            pressed.append(node[1])
        elif kind == 'SetFlag':
            flags.add(node[1])
        elif kind == 'ResetFlag':
            flags.discard(node[1])
        elif kind in ('IfPressed', 'IfFlag'):
            body = node[2]
            split = [i for i, n in enumerate(body) if n[0] == 'Else']
            then, other = (body[:split[0]], body[split[0] + 1:]) if split else (body, [])
            held = bool(down.get(node[1])) if kind == 'IfPressed' else node[1] in flags
            run(then if held else other, down, flags, pressed)


def presses(blocks, code, shifted=False):
    """The calculator keys pressed by a PC key going down and up, as the page runs its block."""
    down, flags, pressed = {}, set(), []
    if shifted:
        down[SHIFT] = 1
        run(blocks[SHIFT], down, flags, [])
    for state in (1, 0):
        down[code] = state
        run(blocks[code], down, flags, pressed)
    return pressed


def main():
    blocks = parse()
    problems = []
    for shifted in (False, True):
        for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            group = next(i for i, g in enumerate(GROUPS) if letter in g)
            want = [11 + group, 11 + GROUPS[group].index(letter)]
            got = presses(blocks, ord(letter), shifted)
            if got != want:
                problems.append(f"{'Shift+' if shifted else ''}{letter}: pressed {got}, wanted {want}")
    # Every calculator key without a letter in its name is on a PC key that is not a letter.
    reach = {}
    for code in blocks:
        if 65 <= code <= 90 or code == SHIFT:
            continue
        for key in presses(blocks, code) + presses(blocks, code, True):
            reach.setdefault(key, set()).add(code)
    keys = [11, 12, 13, 14, 15, 16, 21, 22, 23, 24, 25, 26, 31, 32, 33, 34, 35, 41, 42, 43, 44, 45,
            51, 52, 53, 54, 55, 61, 62, 63, 64, 65, 71, 72, 73, 74, 75]
    for key in keys:
        if key not in reach:
            problems.append(f"calculator key {key} has no PC key besides a letter")
    if reach.get(34, set()) != {192, 232}:
        problems.append(f"the E key should be on the backquote, not {sorted(reach.get(34, []))}")
    for problem in problems:
        print('FAIL', problem)
    if problems:
        return 1
    print('PASS keyb42s.kmi: letters through the ALPHA menus, every calculator key on a PC key besides a letter')
    return 0


sys.exit(main())
