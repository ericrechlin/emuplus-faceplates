# Eric's Real HP 50g Blue

Extract the combined Emu48+ Adaptive skin ZIP beside Emu48Plus.exe. Supply your own
50g ROM as `rom.49g` in the skin folder or configured ROM directory. File › New
offers **Eric's Real HP 50g Blue, Adaptive**, **Adaptive (Compact)**, **Adaptive Landscape** and
**Adaptive Landscape (Compact)**. There is no Photo entry: the variant is a faceplate, not a photograph.

This is the [50g Adaptive faceplate](../README.md) with another color scheme.
It has the same contours, key travel, lettering, keyboard wiring, ROM patches, LCD and Compact
and Landscape layouts as **Eric's Real HP 50g, Adaptive**. Only the colors differ:

- a blue case and faceplate around a light aqua screen surround, the plastic insert of
  the photographed calculator, with the model caption, the alignment marker and the
  emblem letters in dark printing;
- light gray keys with dark printing, the menu keys a shade warmer;
- a dark green ALPHA key with white lettering, a teal left shift and an orange right shift,
  both with the dark shift arrow;
- green alpha letters on the keys, white left-shifted functions and yellow right-shifted
  functions on the blue faceplate;
- a silver direction pad with dark arrows.

The colors follow the blue HP 50g in the photograph
[HP 50G azul](https://commons.wikimedia.org/wiki/File:HP_50G_azul.JPG) by Syum90 on
Wikimedia Commons (CC BY-SA 3.0), white-balanced to the paper beside the calculator.
The photograph itself is not part of the skin.

`python3 adaptive/tests/48/check_skin_theme.py` compares the Blue faces with the 50g faces and reports
any difference that is not a color.

## Regenerating the artwork

Use the inputs documented for the [50g generator](../README.md). From the
repository root, run

```sh
python3 adaptive/48/make_50g.py REALCALCS/48 build/skins/42 JOST EMU48_CALCULATOR_ASSETS --model '50g Blue'
```

The generator writes both faces, both global includes, the button body and the four KMLs
into this folder. Bezel Sans and its Jost license are unchanged from the 50g.
