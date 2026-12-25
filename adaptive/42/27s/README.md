# Eric’s Real HP-27S

Put this folder alongside `Emu42Plus.exe` and supply `HP27S.ROM` here or beside
the executable. **File › New** offers Photo, Adaptive, and Adaptive (Compact).

Both Adaptive layouts preserve the Photo’s key mappings, six LCD touch
targets, and 131 × 16 matrix with 2:3 dots. At 1x each dot uses 2 × 3 client
pixels. Compact starts just above the screen and removes the band between
the display and keyboard. Full also shows the embossed emblem and nameplate.

The Adaptive skin uses the HP 42S LCD palette and the HP 27S’s blue shift
legends. Its legends and annunciators use modified TeX Gyre Heros 2.004.
The font license and upstream readme accompany the fonts.

Regenerate the package with:

```sh
python3 adaptive/42/make_pioneer_scientific.py 27s /path/to/realcalcs/42 /path/to/nonpareil/tools
```

Photo source: Real Calcs by Eric Rechlin.
