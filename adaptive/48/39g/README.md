# Eric’s Real HP 39G

Extract the Photo and Adaptive skin archives beside Emu48Plus.exe and supply the Model E firmware as `rom.39g`. File › New offers **Eric's Real HP 39G, Photo**, **Adaptive** and **Adaptive (Compact)**. All three use Eric Rechlin’s Large Full Model E wiring, Class 39, six touchscreen menu cells and the original keyboard include.

The Adaptive layouts share the HP 49G case, keyboard moulds, travel and metallic finish. The four-path emblem comes from the 49G Hewlett-Packard wordmark. The model name uses positioned Bookman Old Style Bold Italic outlines. The key legends use the 49G’s custom glyphs and Jost Italic. The keyboard and its ink colours follow Eric’s Real Calcs Large skin.

## Regeneration

Use the same Python and Emu42 generator dependencies as the 49G. The last two arguments are the upstream Jost 3.710 italic variable font and the external Bookman Old Style Bold Italic file. Keep the commercial font and any subsets outside the repository and archives.

```sh
python3 adaptive/48/make_39g.py REALCALCS/48 build/skins/42 EMU48_CALCULATOR_ASSETS 'Jost-Italic[wght].ttf' [/outside/repo/BookmanOldStyle-BoldItalic.ttf]
```

REALCALCS/48 must hold `real39g-l.png` and `real39g-l.kml` as Eric Rechlin made them, with the transparent color
190 190 190. They are not included and not in the RealCalcs repository. Without them the finished 39G faces here are the
source. The generator checks both files.

The Bookman font is optional: without it the model name already in the face is
kept. `build/skins/42` is a flat view of the Emu42+ faceplates, written by
`python3 tools/skin_layout.py 42`.
