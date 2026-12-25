# Eric’s Real HP 50g

Extract either combined Emu48+ skin ZIP beside Emu48Plus.exe. Supply your own
50g ROM as `rom.49g` in the skin folder or configured ROM directory. File › New
offers **Eric's Real HP 50g, Photo**, **Adaptive**, **Adaptive (Compact)**, **Adaptive Landscape** and **Adaptive Landscape (Compact)**
when both archives are installed.

The same faceplate in the colors of the blue HP 50g is **Eric's Real HP 50g Blue, Adaptive**,
with the same Compact and Landscape layouts. See the [50g Blue README](real50gblue-adaptive/README.md).

Emu48+ recognizes the 49G 1.19-6 and the 2.10 and 2.15 ROM images by
SHA-256 over their unpacked nibbles. On a match, the skin disables automatic
idle power-off and sets the keyboard debounce delay to zero at
boot. Other images keep their firmware settings. To use the original
settings, remove the three `Patch` lines after `Rom` in the Photo KML or
the Adaptive layout’s global KMI and start a new calculator.

In landscape, the LCD, F1–F6 and direction pad sit to the left of the main
keyboard. Compact hides the nameplate and case border and brings the glass
closer to F1–F6. **View › Rotate Calculator** switches between the matching
portrait and landscape faces. **Lock Orientation** holds the current face
when resizing the window.

The Photo entry uses Eric Rechlin’s original photograph, sprite strip and KML
with its chooser title updated. All Adaptive layouts use the same Model Q
keyboard wiring, Class 50, contrast table, 131 × 80 LCD, six annunciators,
51 physical keys and eight touchscreen and edge targets.

The full portrait face follows the photographed 50g’s tapered case, bowed key fronts,
silver directional pad, two-color cap lettering and gold, white and orange
keys. Its grained outer shell surrounds a black faceplate with metallic sheen.
A matte insert extends from the nameplate to the lip below the glass. The HP
emblem uses the four logo contours from the Pioneer master, with a shallow well and
raised silver edges on the letters and disc. The photograph’s shallow
screen lip leaves more matte plastic visible than the deep 48-series recess.

On bowed keys, the well, rim and moving cap curve upward toward both
bottom corners while retaining their centre height. Pressing a silver direction key
moves its dish and arrow down five design pixels. The other caps and their
printing rise five design pixels. The letters on a key share a stretch
anchor. The model caption and emblem anchor to their respective panel edges.
Portrait Compact crops the nameplate and outer margins, takes 76 design pixels out of the unused band
below the glass, and moves the PREV and NXT edge targets inside the crop.
The curved shell, plate and bezel belong to a Full-only compact group.
Straight matte and keyboard surfaces fill the Compact edges.
Both layouts use the emulator’s shared Maximize, scaling and pixel-stretch
settings. The artwork uses six design pixels per natural LCD pixel.

Bezel Sans, derived from Jost, supplies the text and available math
characters. The `a` in “Graphing Calculator” uses the single-story alternate.
Primary text uses Bezel Sans Bold, including the X and Y in formulas. Lowercase shifted variables and the
serifed sigma use the 48SX master. Shifted words share a baseline per row,
with a 24-pixel cap height above F1–F6 and 21 pixels elsewhere. Yellow letters
use a common 24-pixel cap height and retain their natural widths. Arrows, punctuation and missing symbols
follow the original printed shapes. [Jost font source and license details](real50g-adaptive/README-Bezel-Sans.txt)

## Regenerating the artwork

From the repository root, run

```sh
python3 adaptive/48/make_50g.py REALCALCS/48 build/skins/42 JOST EMU48_CALCULATOR_ASSETS
```

`build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.

Append `--plain-jost` to regenerate the same layout with the upstream Jost outlines. Rerun the default command to restore Bezel Sans.
Append `--model '50g Blue'` to build the Blue variant into `real50gblue-xxxl` from the same inputs.

Use Python 3, NumPy, Pillow, fontTools and potrace. The JOST directory holds
the pinned variable font saved as `Jost.ttf` and its original `OFL.txt`.
The calculator assets directory supplies the standard `50g.ico` and
`keyb4950.kmi`. The generator reads the finished 48SX medium font from this
checkout. The icon and keyboard include used here are also in Emu Web 0.17.

RealCalcs artwork and KML at 15cbf049 · Pioneer generators and logo in `adaptive/42`
