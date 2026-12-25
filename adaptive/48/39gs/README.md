# Eric’s Real HP 39gs

Extract the Emu48+ skin packages beside Emu48Plus.exe and supply the Model E firmware as `rom.39g`. File › New offers **Eric's Real HP 39gs, Photo**, **Adaptive** and **Adaptive (Compact)**. All three use Eric Rechlin’s Class 39 wiring, keyboard mapping and ROM patch.

The Photo entry preserves the Large Full photograph and pressed sprites. Both Adaptive layouts use the 39g+ keyboard geometry, 48gII display, 50g emblem and Jost lettering.

## Regenerating the skins

From the repository root, use Python 3, NumPy, Pillow, fontTools and skia-pathops. Supply the Real Calcs directory containing `real39gs-l.png` and `real39gs-l.kml`, the Emu42 Pioneer generators and the Emu48 support files.

```sh
python3 adaptive/48/make_39gp.py REALCALCS/48 build/skins/42 EMU48_CALCULATOR_ASSETS --model 39gs
```

[39g+ geometry and lettering](../39gp/README.md) · [Jost attribution and OFL](../50g/real50g-adaptive/README-Bezel-Sans.txt)
