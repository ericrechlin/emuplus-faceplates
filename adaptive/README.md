# Adaptive faceplates for Emu28+, Emu42+, Emu48+ and Emu71+

The Adaptive faceplates are vector drawings (`.face` files): sharp at any size, in portrait and landscape, and
Compact (larger keys, without the case).

They are released on their own, apart from the emulators and with their own version (`adaptive/VERSION`).
[CHANGELOG.md](CHANGELOG.md) lists the changes.

## Installing

Take the one package for your emulator and extract it into the folder of the emulator:

| Emulator | Package |
|---|---|
| Emu28+ | `emu28plus-adaptive-skins-<version>.zip` |
| Emu42+ | `emu42plus-adaptive-skins-<version>.zip` |
| Emu48+ | `emu48plus-adaptive-skins-<version>.zip` |
| Emu71+ | `emu71plus-adaptive-skins-<version>.zip` |

Then choose a calculator in File > New. The Emu71+ package includes the HP-71B ROM images. For the other emulators, add your own ROM files to the same folder;
each KML script names the file it expects.

The Adaptive and Photo packages can be in the same folder. A newer package replaces an older one: extract it over
the old files.

## The source package

`emuplus-adaptive-skins-<version>-source.zip` has the Adaptive faceplates of all four emulators, with the tools and checks that
make and test them. The source package of the Photo faceplates unpacks into the same folder.

| Folder | Contents |
|---|---|
| `adaptive/<number>/` | the Adaptive faceplates of Emu28+, Emu42+, Emu48+ and Emu71+, by model |
| `shared/<number>/` | what the Adaptive and Photo faceplates both use: icons, keyboard maps, ROM patches, credits |
| `tools/` | `package.py` makes the packages; `skin_layout.py` says which files belong to a faceplate |
| `adaptive/tests/`, `tests/` | the checks |

Make the packages (Python 3.11 or later, nothing else needed):

```sh
python3 tools/package.py dist
```

Run the checks. The faces are painted with the emulators' own code, so give the unpacked source packages of the
emulators; a C compiler and make build the painter. `--released` compares with released packages:

```sh
python3 tests/check.py --source 28=DIR --source 42=DIR --source 48=DIR --source 71=DIR --released DIR
```

A check that misses something it needs says NOT COMPLETE and names it. It does not count as passed.

The check of the 48 generators needs more than the other checks:

- potrace 1.16 on `PATH`;
- `GEN_PYTHON`, a Python of its own with `numpy==2.3.5`, `pillow==12.1.1`, `fonttools==4.46.0`,
  `skia-pathops==0.9.2` and `freetype-py==2.5.1`:

  ```sh
  python3 -m venv /tmp/gen
  /tmp/gen/bin/pip install numpy==2.3.5 pillow==12.1.1 fonttools==4.46.0 skia-pathops==0.9.2 freetype-py==2.5.1
  export GEN_PYTHON=/tmp/gen/bin/python
  ```

- the inputs from outside that `adaptive/tests/48/check_generators.py` lists.

In the source ZIP, `adaptive/SOURCES.txt` lists the files used for repacking. Edits to those files are included.
Local files such as calculator saves are left out.

In an unpacked source package every file has the date of its own last change, and the packages are made with these dates.
Use a program that keeps them, such as `unzip`.

## The generators

`adaptive/<number>/` holds the programs that draw the faces, and the model folders say how each face was made. They
read and write both kinds of faceplates, so unpack both source packages over each other first. What a generator
changes goes back to its place under `adaptive/`, `photo/` or `shared/`. For example, after a change to a portrait face of Emu48+:

```sh
python3 adaptive/48/make_landscape.py
```

The model folders name the inputs from outside: the Real Calcs photographs and scripts, Nonpareil's font tools, and Jost.
The files in this table are not included. Without them the generator cannot run. Then the finished faceplate in this
package is the source, and a change is made in its `.face` file:

| Missing | Needed by | Finished faceplates that are the source |
|---|---|---|
| `adaptive/42/nameplate-outlines.json`: letters of the nameplates, outlined from the commercial font Eurostile Extended Regular | all `make_*.py` in `adaptive/42/` except `make_fonts.py` and `make_pioneer_landscape.py` | all of Emu42+ |
| that file and `adaptive/48/48sx-nameplate-outlines.json`, from the same font | `adaptive/48/make_48sx.py` | HP 48SX, 48GX |
| `real39g-l.png` and `real39g-l.kml` as they were before the transparent color changed | `adaptive/48/make_39g.py` for the 39G | HP 39G |

With the font, `adaptive/42/nameplate.py` writes the first file. Neither the font nor outlines of it may be put into this
repository. Two more commercial fonts, Ascender Uni W01 and Bookman Old Style, are optional: without them the generators for
the 38G, 39G, 40G and 49G keep the lettering that the faces have.

These generators run but do not give the released files exactly:
`adaptive/28/28c/make_face.py`, `adaptive/42/make_pioneer_landscape.py`, and `make_face.py`, `make_fonts.py`, `make_portrait.py`
and `make_terminal.py` in `adaptive/71/`. The released files are the ones that count. Compare before you keep their result.

## Making a release

1. Raise `adaptive/VERSION` and write the changes since the last release into `adaptive/CHANGELOG.md`.
2. Commit, then run the checks above.
3. `python3 tools/package.py dist --style adaptive --previous DIR` (DIR: the packages of the last release).
4. Try each changed faceplate in its emulator: the display, the keys and Rotate Calculator.
5. Tag the commit `adaptive-<version>`. Programs that take the newest faceplates from this repository look for that tag.
6. Release the five ZIPs of `dist/adaptive-<version>/` with `SHA256SUMS`.

## License

See [LICENSES.md](LICENSES.md).
