# Eric’s Real HP 49G

Extract the Photo and Adaptive skin archives beside Emu48Plus.exe. Put your HP 49G ROM in the skin or ROM directory as `rom.49g`. In File › New, select **Eric's Real HP 49G, Photo**, **Adaptive**, **Adaptive (Compact)**, **Adaptive Landscape**, or **Adaptive Landscape (Compact)**. Use a separate ROM directory or installation for the 49g+ and 50g, whose firmware shares that filename.

Emu48+ recognizes the 49G 1.19-6 and the 2.10 and 2.15 ROM images by
SHA-256 over their unpacked nibbles. On a match, the skin disables automatic
idle power-off and sets the keyboard debounce delay to zero at
boot. Other images keep their firmware settings. To use the original
settings, remove the three `Patch` lines after `Rom` in the Photo KML or
the Adaptive layout’s global KMI and start a new calculator.

The Photo entry ships Eric Rechlin's finished photograph and pressed sprites from RealCalcs 66a46cfb, and the KML that belongs to it, with the chooser title updated. All four adaptive layouts share the original Model X wiring, 131 × 64 display, six annunciators, 51 physical keys and eight touch targets. Portrait Compact crops the case and removes the model-name band below the glass, leaving a five-unit black rim above the function row. The two menu-edge targets move inside its narrower window. Rotate Calculator switches between the matching portrait and landscape faces. Landscape places the LCD, function keys, and cursor pad on the left and the main keyboard on the right.

## Regeneration

From the repository root, run the following with Python 3, NumPy, Pillow, fontTools 4.46.0, skia-pathops 0.9.2 and potrace 1.16. A newer fontTools drops two unused name records from the fonts.

The last argument is optional. Without the Ascender font, the generator keeps the model name already in the portrait face. `python3 tests/check.py generators` checks the output against the committed files.

```sh
python3 adaptive/48/make_49g.py REALCALCS/48 build/skins/42 JOST EMU48_CALCULATOR_ASSETS /outside/repo/AscenderUniW01-Regular.ttf \
  --adaptive-photo REALCALCS_b797047b/48/real49g-xxxl.png
```

REALCALCS is a checkout of RealCalcs 66a46cfb: the Photo entry copies its photograph and KML. The Adaptive faces are measured from the earlier scan at b797047b, given with `--adaptive-photo`, so that the newer photograph changes the Photo entry only. Both images are pinned by SHA-256. The generator uses the shared 1979 Hewlett-Packard wordmark from Emu42 and the standard Emu Web 0.21 files `49g.ico` and `keyb49g.kmi`. Save the upstream variable font as `JOST/Jost-Italic.ttf` with its `OFL.txt`. Three static subsets at weights 475, 575 and 690, Bezel Sans Italic in Regular, Medium and Bold, carry the upstream license. The single-stroke numeral and annunciators follow the RealCalcs photograph. The alphabet Q uses the bold O bowl. The Q in EQW uses the medium weight of its adjacent letters. Both carry the upturned tail. The nameplate G is an italicized vector outline from the external Ascender font. The three non-directional key moulds and the alphabet patch are repeated shapes. The function-row socket curves out at the top as much as at the bottom, and the four direction sockets are rounder: both were measured from the 66a46cfb photograph within their earlier extents, so the hit boxes are unchanged, and are fixed in the generator. The 39G and 40G share these moulds. Lower caps have equal side and vertical clearances. The up and down caps use a parallel inset of the triangular socket. Each cap and its ink move up five design units on a press, or four on the function row.

The generator reads finished paths, text and font outlines from the sibling 49g+ skin. Its legend anchors and key numbers are listed in `adaptive/48/legends_49g.py`. The 49G uses the 49g+ radical, powers, operators, delimiters and punctuation with an italic shear. The partial derivative retains the Bezel Sans bowl with a curled terminal, and the integral has a curved stem. The comparison rules are fitted to the 49g+ less-than and greater-than shapes. The program delimiters, return and arrows come from `adaptive/48/program_symbols.py`.

A smooth case path clips the reflected light. In portrait, a 93 × 200 grid samples the low-frequency blue lighting, and the signed sheen adds dark and light speckles at the final device resolution. Landscape uses a separate lighting field for each crop, with a shallow recess around the cursor pad. The speckles fade below a rendered height of 2000 pixels. `FACE.md` in the Emu48+ source package describes the material syntax.

RealCalcs 66a46cfb · RealCalcs b797047b, the Adaptive scan · Emu42+ faceplates in `adaptive/42` · [Jost 3.710 and OFL](https://github.com/google/fonts/tree/6e4b84c976cadb3c49a40fd9a1c203e4f7fcf2da/ofl/jost)
