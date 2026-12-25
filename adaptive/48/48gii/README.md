# Eric’s Real HP 48gII

Extract the combined Adaptive ZIP beside Emu48Plus.exe. Supply the model’s
firmware as `rom.49g` and choose **Eric's Real HP 48gII, Adaptive** or
**Adaptive (Compact)** in File › New. The 49G, 49g+ and 50g also use this
ROM filename. Keep each firmware in its own install or ROM directory.

The Photo ZIP includes the Large Full photograph.
Choose **Photo** in File › New.

Emu48+ recognizes the 49G 1.19-6 and the 2.10 and 2.15 ROM images by
SHA-256 over their unpacked nibbles. On a match, the skin disables automatic
idle power-off and sets the keyboard debounce delay to zero at
boot. Other images keep their firmware settings. To use the original
settings, remove the three `Patch` lines after `Rom` in the Photo KML or
the Adaptive layout’s global KMI and start a new calculator.

The Adaptive layouts share the 49g+ keyboard geometry, key travel, Jost-derived
lettering and keyboard actions. The colours follow Eric Rechlin’s
48gII reference. The stock 48gII KML supplies Model 2, the default Class
0 and the 48gII icon. The 131 × 64 display uses six design pixels per dot.
The 839 × 464.5 screen lip leaves 26.5 design units on each side of the
active matrix and below it.
Its annunciators and menu targets align with the shorter matrix. The
physical keyboard uses the standard `keyb4950.kmi` include.

To regenerate from the repository root, use the inputs documented for
the 50g, with both the 50g and 49g+ XXXL KMLs in the RealCalcs directory.
The emulator assets directory must include the `real48gii-l` KML and PNG pair,
`48gii.ico`, and `keyb4950.kmi`.

```sh
python3 adaptive/48/make_50g.py REALCALCS/48 build/skins/42 JOST EMU48_CALCULATOR_ASSETS --model 48gII
```

`build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.

[50g generator inputs and Jost attribution](../50g/README.md) · colour reference
