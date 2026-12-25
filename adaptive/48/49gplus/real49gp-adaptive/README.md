# Eric’s Real HP 49g+

Extract the Photo and Adaptive skin ZIPs beside Emu48Plus.exe. Supply the HP 49g+ ROM as `rom.49g`. File › New offers **Eric's Real HP 49g+, Photo**, **Adaptive**, **Adaptive (Compact)**, **Adaptive Landscape** and **Adaptive Landscape (Compact)**. The 49g+ and 50g KMLs both use that ROM filename. Use separate install folders when switching between their firmware images.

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

The Photo entry ships Eric Rechlin’s finished photograph and pressed sprites from RealCalcs 66a46cfb. Its KML sets the chooser title and loads the ROM patches. The adaptive layouts use its Model Q wiring and the full and compact 50g geometry. The metallic bezel, printed nameplate, blue emblem, shift inks and faceplate colours follow the 49g+ photograph.

To regenerate from the repository root, use the same Pioneer, Jost and Emu Web inputs as the [50g generator](../../50g/README.md). The emulator assets directory must also contain `49gp.ico`.

```sh
python3 adaptive/48/make_50g.py REALCALCS/48 build/skins/42 JOST EMU48_CALCULATOR_ASSETS --model '49g+'
```

RealCalcs photograph and KML at 66a46cfb
