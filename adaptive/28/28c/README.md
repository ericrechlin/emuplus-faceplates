# Eric's Real HP-28C skins

Extract the skin folder alongside `Emu28Plus.exe`. Put your `HP28C.ROM` beside
the executable or in the skin folder. Select a skin under **File › New**.
The chooser also accepts the skin folder itself. **Allow Scaling** is on in the
style settings unless you turned it off; **View › Zoom** needs it.

- **Eric's Real HP-28C, Photo (XL)** (`real28c-xl.kml`)
- **Eric's Real HP-28C, Adaptive** (`real28c-adaptive.kml`)
- **Eric's Real HP-28C, Adaptive (Compact)** (`real28c-adaptive-compact.kml`)

Full shows the open clamshell with its object-type chart. Compact crops the
area above the LCD, hides the chart, centers the nameplate on the left
panel, and removes the hinge between the keyboards. Their design sizes
are 1552 × 1288 and 1306 × 992, respectively. At 1x the clients are
388 × 322 and 327 × 248. At 2x they are 776 × 644 and 653 × 496.

The reference KML places the 137 × 32 matrix at (926, 350) with `Zoom 4`.
That maps to the 548 × 128 region from (926, 350) to (1474, 478) in the
bitmap. The photograph has blank LCD glass. Dividing the mapped matrix
extent by the dot count gives 4 × 4 design pixels per dot. Both layouts
use square pixels and 1x draws one device pixel per dot.

The KMLs share the LCD palette and the original `OutIn` mappings. The face
defines 72 physical keys and six soft key hit areas in the LCD. Each physical
cap has a recessed black surround, separately shaded edges and front bevel,
centered Heros lettering and the format's upward travel. The LCD shapes
follow the original sprites and the detail photos. The chart uses one
body size and a larger size for its three column headings. The printed
nameplate uses the 1979 HP SVG and redrawn 28C lettering. Bitmap and KML source: Eric Rechlin's Real Calcs.

To regenerate just the Adaptive face, two KMLs and two KMI files, install
fontTools and run the following from the repository root. It reads the
checked-in Photo KML, SVG and fonts and writes to a separate directory.

```sh
python3 adaptive/28/28c/make_face.py --text-only build/adaptive
```

To regenerate the face, fonts and KMLs with Python 3, install fontTools and
the dependencies of Nonpareil's font tools. Use the Nonpareil model-expansion
checkout and extract the Emu71 font identified in [FONTS.md](real28c-adaptive/FONTS.md). Then run:

```sh
python3 adaptive/28/28c/make_face.py /path/to/realcalcs/28 /path/to/nonpareil-plus/tools /path/to/NonpareilHeros-71b.ttf
```

The icon and national keyboard maps are the RealCalcs originals. [Font sources and license](real28c-adaptive/FONTS.md)
