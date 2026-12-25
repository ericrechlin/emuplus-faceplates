# Eric's Real HP-71B, drawn from a `.face` file

Eric Rechlin's "Real HP 71B" skin (`71` in the Real Calcs
collection) for Emu71+, redrawn as a vector face. Emu71+ rasterizes the face
for the current window size, keeping the artwork sharp at every zoom. `FACE.md` in the Emu71+ source package says what a
face is and how Emu71+ shows one.

## Files

| File | What it is |
|---|---|
| `real71b-adaptive.kml`, `real71b-adaptive-4x5.kml`, `real71b-adaptive-1x1.kml` | full calculator with 7:9, 4:5 or square LCD pixels |
| `real71b-adaptive-compact*.kml` | the same LCD choices with the separator removed and the card reader shortened |
| `real71b-adaptive-global.kmi`, `real71b-adaptive-body.kmi` | shared Global settings, LCD colors and the 55 `Button` blocks |
| `real71b-adaptive.face` | artwork and geometry for all three Compact views |
| `real71b-adaptive-full.face` | artwork and geometry for all three Full views, with continuous card-reader layers |
| `real71b-adaptive-portrait*.kml`, `real71b-adaptive-portrait.face` | Portrait and Portrait compact, both with 4:5 LCD pixels |
| `real71b-terminal.kml`, `real71b-terminal.face` | the Adaptive skin with an 80 x 25 screen where the LCD is, for the HP-IL video device inside Emu71+ |
| `make_portrait.py` | generates the portrait artwork from the same bitmap, fonts and SVG |
| `make_terminal.py` | generates the terminal face from `real71b-adaptive-full.face` |
| `71b.ico` | calculator icon |
| `Keyb71b.kmi`, `kbd-*.kmi` | keyboard mappings for German, UK English, French and the US default |
| `hp-logo-1979-wordmark.svg` | the HP mark and wordmark for the nameplate |
| `make_face.py` | generates both face files from `real71b-xl.png` |
| `make_fonts.py` | builds the font subsets from the generator's lettering inventory |
| `real71b-adaptive-heros-*.ttf` | Regular, Bold and Medium subsets of TeX Gyre Heros with the RealCalcs keycap glyphs ([`FONTS.md`](FONTS.md)) |

Extract `emu71plus-adaptive-skins-<version>.zip` into a folder beside `Emu71Plus.exe`. The pack
includes `HP71B.ROM`. In **File → New**, choose an Adaptive
skin. Each entry lists its LCD pixel ratio. The three compact entries include
“compact” after the screen ratio. The chooser searches the configured Emu71+
directory and its immediate subfolders. At 1x the 4:5 full view has a
1367 × 697 client area. The 1:1 versions use square pixels.

In **File → New**, choose **Eric's Real HP-71B, Adaptive (Portrait)** for
the staggered QWERTY rows and five-column keypad. The third letter row ends with M,
`(` and `)`. The single-width SPC and `=` keys sit beside each other on the
next row. Portrait compact crops the case rails and removes the nameplate
and card reader, bringing the keyboard directly beneath the display.

On Windows, **View → Rotate Calculator** switches an Adaptive skin between landscape and portrait. With **Allow Scaling** enabled, dragging the window more than 10% taller than wide selects portrait, and dragging it more than 10% wider than tall selects landscape. The open calculator keeps its input, LCD pixel ratio and Full or Compact layout. Reopening the same skin restores its last orientation.

Extract `emu71plus-photo-skins-<version>.zip` into the same folder to add the Photo entry. It includes `real71b-xl.png`, the Photo KML, icon and keyboard mappings.

If loading stalls, set `EMU71_KML_TRACE=1` before starting Emu71+. It appends
the startup and skin-loading stages to `Emu71-kml.log` beside the executable.

## The terminal

In **File → New**, choose **Eric's Real HP-71B, Large Screen**. A new
calculator starts with an HP-IL interface and the bundled HP-IL ROM in
Port 1. Run `DISPLAY IS DISPLAY` to select the built-in display and
`WIDTH` to set the line width. The Large Screen guide (`LARGE-SCREEN.md` beside `Emu71Plus.exe`)
covers screen sizes, keyboard layouts, and the clickable function-key hints.

## What is original and what is drawn

- The geometry is that of Eric Rechlin's `real71b-xl.kml`: the size, the display (132 x 8 dots,
  7 x 9 pixels each), the rectangles and travel distances of the 55 keys,
  and the rectangles of the 17 annunciators. `make_face.py`
  has the numbers and, given that script as its second argument, checks them
  against it.
- The `Button` blocks are those of the script without their rectangles: a key lies where the
  face puts it. The `Lcd` colors are the same: the ink of the dots and of the
  annunciators by contrast.
- The annunciators are numbered as the `Annunciator` blocks of the script are, from 1 to 32,
  and drawn in the bold weight: they are segments of the LCD.
- The case follows the geometry of the bitmap. The display surround is
  flat with a short highlight along the top edge. The keyboard has a
  continuous silver band and the recesses have slightly rounded corners.
- The icon and keyboard maps
  are included byte for byte from the Real Calcs assets.


## Lettering

- TeX Gyre Heros Regular, Bold and Medium draw the primary, gold and blue legends,
  the model designation on the nameplate and the LCD annunciators. The subsets widen Heros
  horizontally. The generator centers the key legends horizontally and
  centers the blue legends on the beveled fronts. White keycap legends are
  stretched vertically by 15%.
- Eric Rechlin's keycap glyphs supply the cursor shapes, the slash, plus and
  minus and the LCD arrows. The blue cursor legends add bars to the same
  cursor glyphs. The tall key carries `END`, stacked `LINE` and `CMDS` on
  both artwork states.
- The embossed HP mark and wordmark use the paths and polygons from the
  SVG. The 71B designation shares their highlight and shadow. The blue
  quotes are tapered wedges. The six-spoke asterisk uses a single symmetric vector outline.

With **Lock Proportions** unchecked, both views fill the client area.
The f and g legends stretch with their caps. The remaining legends and the nameplate retain their proportions. **Allow Screen Pixel Stretching** controls whether the LCD dots can change aspect ratio.

## A key pressed

Every key is drawn twice, by `when key CODE 0 ...` as it rests and by
`when key CODE 1 ...` as it lies pressed. Each key's `travel` value moves
the pressed artwork up by the distance measured from its bitmap script.
The `cover` of a key is what Emu71+ repaints while it is pressed.

## Making the face again

    python3 make_fonts.py /path/to/nonpareil/tools
    python3 make_face.py /path/to/real71b-xl.png /path/to/real71b-xl.kml
    python3 make_portrait.py /path/to/real71b-xl.png

The generators need Python 3, NumPy, Pillow and fontTools. Font generation uses
freetype-py and Nonpareil's subsetter and font sources. The face generator reads the bitmap
and the generated fonts. All three commands write beside the scripts.

## Annunciators

All 17 named annunciators, including CALC in KML slot 32, are drawn when lit.

The Large Screen skin uses a wide or tall faceplate with a separate annunciator
strip. See the Large Screen guide (`LARGE-SCREEN.md` beside `Emu71Plus.exe`) for setup and controls.
