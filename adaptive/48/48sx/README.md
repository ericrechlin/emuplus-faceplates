# Eric’s Real HP 48SX

Extract the skin folder beside Emu48Plus.exe. Supply your own SX ROM as
`rom.48s` in the skin folder, beside the executable, or in your configured
ROM directory. Select **Eric's Real HP 48SX, Photo**, **Adaptive** or
**Adaptive (Compact)** in File › New.

The Photo artwork and KML are Eric Rechlin’s. Only its chooser title is
edited. Both vector layouts share the Photo keyboard mappings, six LCD menu
targets and hidden PREV and NXT areas. The six annunciators follow the
emulator’s display state. With Allow Scaling enabled, 1x displays one
client pixel per LCD dot. Compact crops the nameplate and closes the gap
under the screen.

The Adaptive skin embosses the Pioneer HP artwork on a smooth badge set into
a recessed well. It uses outlined nameplates and modified TeX Gyre Heros
fonts. The two shift keys use mirrored arrow cutouts. Each physical cap
and its legend rise five design pixels when pressed. The keyboard include
and icon come from the Emu48 skin distribution. The accompanying files
contain the Heros font licenses.

The 48SX Adaptive finish uses textured plastic on the case and metallic sheen
on the upper faceplate through the first row of keys. The lower keyboard
field is flat. The 48GX finish calls for textured case plastic and a flat
faceplate throughout. On both, every key cap, the white menu keys included,
has a plain finish. The faceplate printing is imprecise, so a legend on, above
or below a key that sits within 5 units of the center of its key, or of the
keys it spans, is centered on it. Legends further off keep their
photographed position.

## Regenerating the artwork

From the Emu48+ repository root, run the generator with three source directories.

```sh
python3 adaptive/48/make_48sx.py REALCALCS/48 build/skins/42 NONPAREIL/tools
```

`build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.
`python3 tests/check.py generators` checks that the script gives the committed files.

Use RealCalcs `d60c8ebc`, the Emu42+ faceplates in `adaptive/42` and Nonpareil Native
`f0a931bd`, with Pillow, NumPy, fontTools, the Nonpareil font tools’
dependencies and potrace. The photograph supplies ink bounds for placement,
the locations of the six LCD symbols, the SX hourglass and I/O masks, and
the reference for the hand-drawn SX alpha key. The two LCD shifts share the
December 2026 key masters. The LCD alpha follows the lit 48SX photo sprite, and the
alarm uses the shared 28S/42S outline. The screen recess follows the 20S
single-slope bezel with curved upper and lower walls.
The Pioneer sources supply the HP logo and mathematical forms.

The nameplate uses the 42S model and caption styles. The generator reads
five additional letter outlines from `48sx-nameplate-outlines.json`.
This file and `nameplate-outlines.json` of the Emu42+ generators come from a
commercial font and are not included. Without them the generator stops, and the
finished 48SX and 48GX faces here are the source.
The outlines were exported with `adaptive/42/nameplate.py` from Eurostile
Extended Regular, adding 8 and X to its Pioneer model alphabet and D, P and
X to its Pioneer caption alphabet. The model uses the donor’s 11° fitted
slant and the caption uses its lighter italic treatment.

RealCalcs photo and geometry · Pioneer generators in `adaptive/42` · Nonpareil Heros glyphs (revision `f0a931bd`)
