# Eric’s Real HP-28S and 19BII skins

Extract `emu42plus-adaptive-skins-<version>.zip`, `emu42plus-photo-skins-<version>.zip` or both alongside
`Emu42Plus.exe`. Supply your own calculator ROMs in the same folder. **File › New**
opens Adaptive by default. Adaptive (Compact) uses the same materials.
Enable **Allow Scaling** to
use **View › Zoom**. An Adaptive zoom of 1x draws one client pixel per LCD
dot.

The Adaptive drawings use Eric Rechlin’s original Photo skins for the
keyboard positions, labels, palettes and KML key mappings. The charts and
curves are drawn from those references. The case construction, LCD artwork,
Compact layout, and shared glyphs follow the HP 28C face in
`adaptive/28/28c`.

The 19BII International package adds Adaptive and Compact entries with the six-language
chart and black function keys. It uses the standard 19BII Photo entry and HP19BII.ROM.

Regenerate the clamshell faces and their fonts and KMLs with

```sh
python3 adaptive/42/make_face.py /path/to/realcalcs/42 /path/to/nonpareil/tools /path/to/NonpareilHeros-71b.ttf
```

Use RealCalcs commit `38c34162e17f67f5b99132cfdc3ee57474c61e55`, Nonpareil
commit `dea36d4072086134b99555621b419b981e149c99`, and the regular 71B
font, `adaptive/71/71b/real71b-adaptive/real71b-adaptive-heros-regular.ttf`.
The generator requires FontTools and the dependencies of Nonpareil’s
`face_fonts.py`. Photo source: Real Calcs by Eric Rechlin.

The nameplate outlines, `nameplate-outlines.json`, come from a commercial font
and are not included. Without them the generators for the portrait faces stop,
and the finished faces here are the source. `nameplate.py` writes the file for
someone who has the font. `FACE.md` in the Emu42+ source package gives the nameplate geometry.

The font files use the same TeX Gyre Heros outlines and shared LCD glyphs as
the HP 28C subset. Each model folder includes the original license and
font documentation. That `FACE.md` also describes the face format.

## Eric’s Real HP-42S

The 42S package is in `real42s-xxxl`. Regenerate its face, KMLs and font assets
after regenerating the clamshell fonts:

```sh
python3 adaptive/42/make_42s.py /path/to/realcalcs/42 /path/to/nonpareil/tools
```
For this command, use Nonpareil commit `a667390b9eda3798650dddf34362c94f80ccb273`.
Its HP 15C Bold font supplies the y, e, and slanted slash glyphs. The skin
also uses the checked-in Heros clamshell fonts and the embossed treatment
from the HP 71B face in `adaptive/71/71b`. [Installation and layout](42s/README.md)

The HP 14B, 17B and 17BII Pioneer faces use the same artwork conventions:

```sh
python3 adaptive/42/make_business_pioneer.py /path/to/realcalcs/42 /path/to/nonpareil/tools
```

The generator also uses Pillow to measure the 14B's annunciator sprites.
The 14B Adaptive skin describes its 60 physical dot columns with
`matrix 60 7` and keeps a KML `Digit` block for the pitch between cells.
The 17B and 17BII keep their six LCD touch targets and a 131 × 16 matrix.


## Eric’s Real HP-10B and 20S

The `real10b-xxxl` and `real20s-xxxl` packages use `HP10B.ROM` and
`HP20S.ROM` respectively. The `real10b-new-xxxl` package adds the New Style
Adaptive and Adaptive (Compact) entries. They use `HP10B.ROM` and share the
standard 10B Photo entry. Both models use the Bert seven-segment display.

Regenerate the packages with

```sh
python3 adaptive/42/make_pioneer_bert.py /path/to/realcalcs/42 /path/to/nonpareil/tools
```

Use Nonpareil commit `dea36d4072086134b99555621b419b981e149c99` for the
Voyager outlines. The nameplate generator needs the Eurostile outlines of
`nameplate-outlines.json`, which is not in the repository (see [the Adaptive
faceplates](../README.md)).

## Opening documents that name a RealCalcs skin

A document saved by Christoph's Emu42 with Eric Rechlin's RealCalcs skin
`real14b50th-xxxl.kml` or `real32siinew-xxxl.kml` opens with the renamed
`real14b-50th-xxxl` or `real32sii-new-xxxl` script when the RealCalcs file
itself is not installed: flat beside Emu42Plus.exe or in the package folder of
that name. File › Save records the resolved path.

## Staging open test

After assembling the staging directory, run the real File → New chooser
against its executable and all staged skin ZIPs. Supply a directory of local ROMs
named as the KMLs expect. The test extracts each ZIP beside the executable and
checks the initial Adaptive selection and opens every shipped Adaptive,
Adaptive (Compact) and Photo entry from the combined installation.

All 20 Pioneer packages use the 48SX key style in their Adaptive layouts. The
neutral keycaps rise five design pixels when pressed. The portrait Compact layouts share a crop height of 2012 design pixels.
Build all packages with `python3 tools/package.py dist`. Shared keyboard maps and icons have identical contents in both archives.

```sh
tests/42/run_published_skin_open.sh /path/to/staged/assets /path/to/roms /path/to/emu42plus-source
```

The check uses MinGW, Wine and Xvfb. It can also use a Wine launcher specified
with `PUBLISHED_SKIN_WINE` and a scratch directory visible to that launcher
specified with `PUBLISHED_SKIN_TMPDIR`.

`python3 tests/check.py clamshell` checks the hinge, chart, nameplate, glass and both
keyboard halves on the 19BII and 28S. It compares Full and Compact renders
with and without grain, first idle and then with a key and annunciator active.
It requires Pillow.

## Landscape Pioneers

All 20 Pioneer variants have portrait and landscape Full entries in **File › New**.
The 18 standard variants also have paired Compact entries. The anniversary
editions show their medallion and inscription on the Full face in either orientation.
The landscape keyboard shares the portrait mappings, fonts and ROM.

**View › Rotate Calculator** switches the running face. Resizing past a 10%
aspect-ratio margin selects the appropriate orientation. **View › Lock Orientation**
keeps the current orientation during resizing. Both commands appear on paired faces.

After regenerating portrait artwork, run `python3 adaptive/42/make_pioneer_landscape.py`
to update the landscape faces and the two-way AlternateFace declarations. Compact
uses a cropped bezel backing and hides the Full trim. Both 32SII variants use a
wider crop for their two-color legends.

## Stretch regression test

The generator gives every primitive of a printed component the same
`stretch-anchor AX AY` for non-uniform scaling. At the natural aspect
ratio each primitive keeps its original transform and rounding. A key legend follows the key center. A nameplate
line follows its left or right edge. The clamshell uses the edges of its
nameplate insert at full size and its left chart panel in Compact. The `# artwork`
comments identify component boundaries for the test.

The release check resolves each shipped Adaptive and Compact layout at
its natural aspect ratio, half, twice and four times that ratio. It paints
the double-width frame with the annunciators lit. To run this check alone,
use the host painter.

```sh
make -C /path/to/emu42plus-source facepaint
python3 adaptive/tests/42/check_skin_stretch.py /path/to/emu42plus-source/build/i686-w64-mingw32/face_paint
```

Add `--reference /path/to/previous-release/skins --sheets /path/to/output` to compare
the natural-size pixels in both key states and save paired stretch renders.
Pass `--reference-painter /path/to/previous-release/face_paint` to render the reference
with its own engine.


After regenerating the Adaptive artwork, run the shared keypad and legend
tools. The first applies the Pioneer grid to portrait and landscape faces,
including their Compact derivatives. The second sets every word on a cap at one
size on every Pioneer and places the letters beside the keys against the key
wells; `python3 tests/check.py` fails if a face differs.

```sh
python3 adaptive/42/pioneer_layout.py adaptive/42
python3 adaptive/42/pioneer_legends.py adaptive/42
python3 adaptive/42/pioneer_layout.py adaptive/42 --check
```
