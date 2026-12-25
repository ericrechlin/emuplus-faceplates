# Eric’s Real HP-32S

Put this folder alongside `Emu42Plus.exe` and supply `HP32S.ROM` here or beside
the executable. **File › New** offers Photo, Adaptive, and Adaptive (Compact).

Both Adaptive layouts preserve the 32S keyboard mapping and the twelve
spaced five-by-seven LCD cells, with independently controlled annunciators
and punctuation. The LCD uses the 42S Adaptive palette. Compact starts
just above the screen and removes the band between the display and keyboard.
Full also shows the embossed emblem and nameplate.

The legends and annunciators use modified TeX Gyre Heros 2.004. The font
license and upstream readme accompany the fonts.

Regenerate the package with:

```sh
python3 adaptive/42/make_pioneer_scientific.py 32s /path/to/realcalcs/42 /path/to/nonpareil/tools
```

Photo source: Real Calcs by Eric Rechlin.
