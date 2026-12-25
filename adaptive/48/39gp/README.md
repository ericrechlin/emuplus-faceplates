# Eric’s Real HP 39g+

Extract the Photo and Adaptive skin ZIPs beside Emu48Plus.exe and supply the
Model E firmware as `rom.39g`. File › New offers **Eric's Real HP 39g+, Photo**,
**Adaptive** and **Adaptive (Compact)**. The Photo entry uses the Large Full skin with the updated chooser title and RGB 127 transparency key. All three layouts use Class 39,
the standard `patch.39g`, the six touchscreen menu cells and the
`keyb3940.kmi` keyboard mapping from Eric Rechlin’s Real Calcs Large skin.

The 131 × 64 display, its cutout and six annunciators come from the 48gII.
The Jost-derived Bezel Sans family and the series’ finished math outlines
supply the legends. The 38G supplies theta and the radical. The generator
samples the production blue, grey and orange materials and the printed legend sizes
from the Large Full photograph. Key legends are centred on the moving cap tops.
The sockets and moving caps share the 48gII moulds. The direction pad and integral use the 49g+ geometry. The
shifted minus key uses the 48GX right-shift SPC angle.

## Regeneration

From the repository root, run the following with Python 3, NumPy, Pillow,
fontTools and skia-pathops. `python3 tests/check.py generators` checks the output against the committed files. Supply the Real Calcs directory containing
`real39gp-l.png` and `real39gp-l.kml`, the Emu42 Pioneer generator directory,
and the emulator assets directory containing `39gp.ico`, `keyb3940.kmi`
and `patch.39g`. The other artwork inputs are tracked in this repository.

```sh
python3 adaptive/48/make_39gp.py REALCALCS/48 build/skins/42 EMU48_CALCULATOR_ASSETS
```

[48gII artwork](../48gii/README.md) · [Jost attribution and OFL](../50g/real50g-adaptive/README-Bezel-Sans.txt)
