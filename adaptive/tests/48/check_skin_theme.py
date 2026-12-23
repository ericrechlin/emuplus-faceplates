"""Check that the 50g Blue skins are the 50g Adaptive skins in another color scheme.

python3 adaptive/tests/48/check_skin_theme.py

Against the view real50g-xxxl, real50gblue-xxxl must have:
- both faces with the same lines and, line by line, the same tokens, except
  where a color replaces a color;
- the four KMLs and both global includes differing only in the file prefix and
  the calculator's name in the chooser titles;
- the same button body, fonts, icon, keyboard include and ROM patches;
- in every color theme of adaptive/48/make_50g.py, each legend ink at 3:1 (WCAG
  contrast ratio) or better against the paint of the key or panel it sits on.
"""
import ast
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('48')

SKINS = layout.view()
REGULAR, BLUE = SKINS / 'real50g-xxxl', SKINS / 'real50gblue-xxxl'
TOKEN = re.compile(r'"[^"]*"|\S+')
COLOR = re.compile(r'#[0-9a-fA-F]{6,8}$')
TITLES = ["Eric's Real HP 50g Blue, Adaptive", "Eric's Real HP 50g Blue, Adaptive (Compact)",
          "Eric's Real HP 50g Blue, Adaptive Landscape", "Eric's Real HP 50g Blue, Adaptive Landscape (Compact)"]
SHARED = ('50g.ico', 'keyb4950.kmi', 'hp49-1196.gpatch', 'hp49-210.gpatch', 'hp49-215.gpatch',
          'BezelSans-Regular.ttf', 'BezelSans-Medium.ttf', 'BezelSans-Bold.ttf', 'OFL-Jost.txt')
# (ink, paint, what is printed). A panel names its color; a key names a
# (surface, rim, shine) triple, and an ink is a color or a palette name.
LEGENDS = [('white', 'plate', 'left-shifted functions'), ('shifted', 'plate', 'right-shifted functions'),
           ('nameplate', 'bezel', 'nameplate'), ('marker', 'bezel', 'alignment marker'),
           ('cancel', 'plate', 'CANCEL below ON'),
           ('dark', 'menu', 'F1 to F6'), ('primary', 'function', 'key labels'),
           ('primary', 'numeric', 'key labels'), ('alpha', 'menu', 'alpha letters'),
           ('alpha', 'function', 'alpha letters'), ('alpha_primary', 'alpha_key', 'ALPHA'),
           ('dark', 'left_shift', 'shift arrow'), ('dark', 'right_shift', 'shift arrow')]


def declared_names(face):
    return {line.split()[1] for line in face.splitlines() if line.startswith('color ')}


def paint(token, names):
    return bool(COLOR.match(token)) or token in names


def check_face(suffix):
    """Return {50g color: {50g Blue color: occurrences}}; fail on any other difference."""
    regular = (REGULAR / f'real50g-adaptive{suffix}.face').read_text(encoding='utf-8')
    blue = (BLUE / f'real50gblue-adaptive{suffix}.face').read_text(encoding='utf-8')
    names = declared_names(regular)
    assert declared_names(blue) == names, 'palette names'
    substitution = defaultdict(Counter)
    for number, (line, other) in enumerate(zip(regular.splitlines(), blue.splitlines(), strict=True), 1):
        tokens, replaced = TOKEN.findall(line), TOKEN.findall(other)
        assert len(tokens) == len(replaced), (suffix, number, 'token count')
        for token, new in zip(tokens, replaced, strict=True):
            if token != new:
                assert paint(token, names) and paint(new, names), (suffix, number, token, new)
                substitution[token][new] += 1
    return substitution


def check_script(name, rename):
    """The Blue script is the 50g script with its file prefix, and in the KMLs
    the calculator's name, replaced."""
    regular = (REGULAR / f'real50g-adaptive{name}').read_text(encoding='cp1252')
    expected = regular.replace('real50g-adaptive', 'real50gblue-adaptive')
    if rename:
        expected = expected.replace("Eric's Real HP 50g,", "Eric's Real HP 50g Blue,")
    blue = (BLUE / f'real50gblue-adaptive{name}').read_text(encoding='cp1252')
    assert blue == expected, f'real50gblue-adaptive{name}'
    return blue


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))


def contrast(first, second):
    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + .05) / (darker + .05)


def themes():
    tree = ast.parse((SKINS / 'make_50g.py').read_text(encoding='utf-8'))
    return next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(getattr(target, 'id', None) == 'THEMES' for target in node.targets))


def main():
    substitution = defaultdict(Counter)
    for suffix in ('', '-landscape'):
        for color, replacement in check_face(suffix).items():
            substitution[color].update(replacement)

    titles = []
    for name, rename in [('.kml', True), ('-compact.kml', True), ('-landscape.kml', True),
                         ('-landscape-compact.kml', True), ('-global.kmi', False), ('-landscape-global.kmi', False)]:
        titles += re.findall(r'^\tTitle "(.*)"$', check_script(name, rename), re.M)
    assert titles == TITLES, titles

    assert (BLUE / 'real50gblue-adaptive-body.kmi').read_bytes() == \
        (REGULAR / 'real50g-adaptive-body.kmi').read_bytes(), 'button body'
    for name in SHARED:
        assert (BLUE / name).read_bytes() == (REGULAR / name).read_bytes(), name

    print('50g color -> 50g Blue color (occurrences in both faces)')
    for color, replacement in sorted(substitution.items()):
        print(f'  {color} -> ' + ', '.join(f'{new} ({count})' for new, count in replacement.most_common()))

    for model, theme in themes().items():
        print(f'{model}: legend contrast')
        legends = [(theme[ink] if COLOR.match(theme[ink]) else theme[theme[ink]],
                    theme[surface] if isinstance(theme[surface], str) else theme[surface][0], label)
                   for ink, surface, label in LEGENDS]
        # The emblem's ink is the last of its six colors, its plate the first of the third.
        ink = theme['emblem'][5]
        legends.append((ink if COLOR.match(ink) else theme[ink], theme['emblem'][2].split()[0], 'emblem letters'))
        for color, background, label in legends:
            ratio = contrast(color, background)
            assert ratio >= 3, (model, label, color, background, ratio)
            print(f'  {label:26s} {color} on {background}  {ratio:.1f}:1')
    print('PASS color-only faces, matching scripts, exact titles, shared files and legend contrast')


if __name__ == '__main__':
    main()
