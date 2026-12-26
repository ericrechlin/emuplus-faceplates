# Photo faceplates for Emu28+, Emu42+, Emu48+ and Emu71+

The Photo faceplates are Eric Rechlin's photographs of the calculators, from the Real Calcs collection. They are based on HP publicity photos from the 1990s for
most models, and on HP press photos from HP's web site for later models.

HP, Hewlett-Packard and their logos are trademarks of HP Inc or Hewlett Packard Enterprise Company.

They are released on their own, apart from the emulators and with their own version (`photo/VERSION`).
[CHANGELOG.md](CHANGELOG.md) lists the changes.

## Installing

Take the one package for your emulator and extract it into the folder of the emulator:

| Emulator | Package |
|---|---|
| Emu28+ | `emu28plus-photo-skins-<version>.zip` |
| Emu42+ | `emu42plus-photo-skins-<version>.zip` |
| Emu48+ | `emu48plus-photo-skins-<version>.zip` |
| Emu71+ | `emu71plus-photo-skins-<version>.zip` |

Then choose a calculator in File > New. Add the ROM files of your calculators to the same folder; each KML script names the file it expects. (The Adaptive
package for Emu71+ includes the HP-71B ROM images.)

The Photo and Adaptive packages can be in the same folder. A newer package replaces an older one: extract it over
the old files.

## The source package

`emuplus-photo-skins-<version>-source.zip` has the Photo faceplates of all four emulators, with the tools and checks that
make and test them. The source package of the Adaptive faceplates unpacks into the same folder.

| Folder | Contents |
|---|---|
| `photo/<number>/` | the Photo faceplates of Emu28+, Emu42+, Emu48+ and Emu71+, by model |
| `shared/<number>/` | what the Adaptive and Photo faceplates both use: icons, keyboard maps, ROM patches, credits |
| `tools/` | `package.py` makes the packages; `skin_layout.py` says which files belong to a faceplate |
| `tests/` | the checks |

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

In the source ZIP, `photo/SOURCES.txt` lists the files used for repacking. Edits to those files are included.
Local files such as calculator saves are left out.

In an unpacked source package every file has the date of its own last change, and the packages are made with these dates.
Use a program that keeps them, such as `unzip`.

## Making a release

1. Raise `photo/VERSION` and write the changes since the last release into `photo/CHANGELOG.md`.
2. Commit, then run the checks above.
3. `python3 tools/package.py dist --style photo --previous DIR` (DIR: the packages of the last release).
4. Try each changed faceplate in its emulator: the display, the keys and Rotate Calculator.
5. Tag the commit `photo-<version>`. Programs that take the newest faceplates from this repository look for that tag.
6. Release the five ZIPs of `dist/photo-<version>/` with `SHA256SUMS`.

## License

See [LICENSES.md](LICENSES.md).
