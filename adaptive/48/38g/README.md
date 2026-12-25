# Eric’s Real HP 38G

Extract either skin archive beside Emu48Plus.exe and supply your HP 38G ROM as
`rom.38g`. File › New offers **Eric's Real HP 38G, Photo**, **Adaptive** and
**Adaptive (Compact)** when both archives are installed.

Eric Rechlin’s KML selects model 6 with 64 KB of RAM. All three layouts use
its keyboard mapping and six LCD menu targets. The adaptive layouts have the
48GX dimensions, cap profile, five-pixel key travel and six LCD annunciators.
The 38G has 47 physical keys. Compact crops the nameplate and closes the gap
between the glass and the keyboard.

## Regenerating the artwork

From the Emu48+ source root, run the following command with Python 3, Pillow,
NumPy, fontTools, freetype-py and potrace installed.

```sh
python3 adaptive/48/make_38g.py REALCALCS/48 build/skins/42 EMU_WEB/web/calculators/emu48 [/private/path/AscenderUniW01-Regular.ttf]
```

The Ascender font is optional. Without it, every print that uses it is kept as
it is in the face already, and everything else is generated. `build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.
`python3 tests/check.py generators` checks that the script gives the committed files.

Use the RealCalcs photograph and corrected KML at
`d63a8258d006f9d593ec3a871003cf90eed9d3c4`, the Emu42+ faceplates in
`adaptive/42` and the Emu Web 0.21
`38g.ico` and `keyb38.kmi` support files. The six-arm multiplication mark has straight sides. The HP wordmark uses
the master from the 48GX face. The shared 48GX TeX Gyre Heros
font supplies the LCD annunciators. Its license accompanies the skin.
The generator samples the face colours and places the printed outlines
against the photograph. A plain emulator build uses the committed face.

### Fonts never shipped

Eurostile Extended and Ascender Uni W01 Regular are commercial artwork
inputs. Keep the original files and all font subsets outside the repository
and distribution archives. Commit the positioned vector paths inside the face.
The Ascender source used has SHA-256
`f9d856926342eb8ea4b85bee48f62439c7d1d5a327755ac654fb070bf9c530ce`.

RealCalcs photograph and KML · Emu42 drawing tools and 28S master in `adaptive/42`

All word keys share a 24-design-pixel capital height except ENTER
at 38 pixels, DEL at 28 and ON fitted to its photographed 70 × 35 ink box. MATH and HOME keep the same height with 88% of the usual width.
The ten number keys share a 38-pixel ink height and the photographed ink widths.
The 2 and 3 use curves fitted to the short terminals on the photographed keys.
The remaining digits use Jost from the 50g Bezel Sans Bold subset. Its curved
and diagonal forms use a 30-font-unit expansion to match the printed weight.
The 1 keeps only the vertical stem. ENTER supplies
the Ascender horizontal correction of 153/139. Shift words use a common 19-pixel capital height. Symbols
are fitted to their photographed ink bounds.
