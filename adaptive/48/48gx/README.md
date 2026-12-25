# Eric’s Real HP 48GX

Extract this folder beside Emu48Plus.exe. Supply your HP 48GX ROM as
`rom.48g` in the skin folder, beside the executable, or in your configured
ROM directory. In File › New, select **Eric's Real HP 48GX, Photo**,
**Eric's Real HP 48GX, Adaptive** or **Eric's Real HP 48GX, Adaptive (Compact)**.

Eric Rechlin’s Photo entry provides the GX geometry, keyboard mappings and
LCD palette. Both Adaptive layouts use the GX legends and a 131 × 64 LCD
with six annunciators. Click the LCD menu cells or the areas to their left
and right to activate the menu keys, PREV and NXT. Compact closes the gap
below the glass and crops the nameplate. A 1× zoom displays each LCD dot at
one client pixel.

The textured case uses Emu42’s New Style green and the keys use a dark
green-blue finish. The blue-grey faceplate carries the flat 42S/SX HP wordmark, graph badge and lavender and cyan shift
legends. The screen recess, key construction, five-pixel travel, December 2026
shift symbols, traced alpha, annunciators and TeX Gyre Heros fonts are
shared with the 48SX. The keyboard include and icon come from the Emu48
skin distribution. Font licenses accompany the skin.

## Regenerating the artwork

From the Emu48+ repository root, run

```sh
python3 adaptive/48/make_48sx.py --gx REALCALCS/48 build/skins/42 NONPAREIL/tools
```

`build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.
It needs the same nameplate outlines as the [48SX](../48sx/README.md), which are not included.
`python3 tests/check.py generators` checks that the script gives the committed files.

Use Pillow, NumPy, fontTools, potrace and the dependencies of Nonpareil’s
font tools. The generator separates the model and graph inks and positions the shift
legends from the GX photo. The SX photo and KML supply the shared key
printing and alphabet.
The three finished SX fonts in this checkout supply the type and annunciator
outlines. Shift words use the SX cap height and share one baseline per row.

RealCalcs source at d60c8ebc · Pioneer masters in `adaptive/42` · Nonpareil fonts at f0a931bd
