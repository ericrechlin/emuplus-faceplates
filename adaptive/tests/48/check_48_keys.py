"""The HP 48S, 48SX, 48G, 48G+ and 48GX have the same keys in the same places.

Compares the Adaptive faces, upright and turned: each key's position, size and
touch area, and where each part of the key's picture lies, at rest and
pressed. Colors and lettering differ between the models.

    python3 adaptive/tests/48/check_48_keys.py
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
from skin_layout import Layout

layout = Layout('48')

SKINS = layout.view()
# model -> the skin folder that holds its faces
MODELS = {"48s": "real48sx-xxxl", "48sx": "real48sx-xxxl", "48g": "real48gx-xxxl",
          "48gp": "real48gx-xxxl", "48gx": "real48gx-xxxl"}


def keys(path):
    """The key lines and the geometry of the key pictures of one face."""
    table, art = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        words = line.split()
        if line.startswith("key "):
            table[words[1]] = line
        elif line.startswith("when key ") and words[4] == "rect":
            art.setdefault((words[2], words[3]), []).append(tuple(words[5:9]))
    return table, art


def main():
    def face(model, orientation):
        return SKINS / MODELS[model] / f"real{model}-{orientation}.face"

    models = list(MODELS)
    failures = []
    for orientation in ("adaptive", "adaptive-landscape"):
        first = face(models[0], orientation).name
        table, art = keys(face(models[0], orientation))
        assert table and art, f"{first}: no keys"
        for model in models[1:]:
            name = face(model, orientation).name
            other_table, other_art = keys(face(model, orientation))
            for what, ours, theirs in (("position", table, other_table),
                                       ("picture", art, other_art)):
                differ = [key for key in sorted(ours.keys() | theirs.keys())
                          if ours.get(key) != theirs.get(key)]
                if differ:
                    failures.append(f"{name}: {len(differ)} keys differ from {first} in {what}, "
                                    f"the first {differ[0]}")
    print("\n".join(failures) or "The five HP 48 faces have the same keys.")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
