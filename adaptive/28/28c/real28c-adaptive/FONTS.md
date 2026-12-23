# The fonts of real28c-adaptive.face

The regular and bold lettering uses TeX Gyre Heros 2.004 by Bogusław Jackowski
and Janusz M. Nowacki of the GUST e-foundry. Nonpareil's `face_fonts.py`
converts the original outlines to TrueType and creates Medium from Regular.
The generator subsets them and adds LCD symbols and key legends. The subsets are named **Nonpareil Heros 28C** and retain the
original copyright and license records.

The GUST Font License is an instance of the LaTeX Project Public License
1.3c. Both license files and the upstream Heros readme are included with
this skin. [GUST Font License](GUST-FONT-LICENSE.txt) · [LPPL 1.3c](LPPL-1.3c.txt) · [Heros readme](README-TeX-Gyre-Heros.txt)

The archive contains `texgyreheros-regular.otf` with SHA-256
`6ae1a09d5a940367b7aaaa91ee8bd8a2c333bfe193e7096e23f931357d62081f` and
`texgyreheros-bold.otf` with SHA-256
`b170162835f4efc288886dd4231406dc47e19b614cf4416836635599d44a7d60`.
[TeX Gyre source archive](https://mirrors.ctan.org/fonts/tex-gyre.zip)

The legend outlines come from `tools/keycap_glyphs.py` and the generated
adaptive face fonts in Nonpareil's `model-expansion` checkout at
`dea36d4072086134b99555621b419b981e149c99`. The HP 65 supplies the right
arrow and its rotated counterparts next to VIEW. The 19C supplies sigma.
The 15C supplies the less-than-or-equal sign, the backspace arrow, the
custom x and the slash used in the reciprocal. The reciprocal uses
the shifted legends' Heros 1 at the same em size, with the custom x
scaled to match its ink height. The 25 supplies the matching
greater-than-or-equal sign. The 55 supplies the radical, with its x removed
and its overbar extended.

The comma key uses the regular comma outline and metrics from the HP 71B's
`real71b-adaptive-heros-regular.ttf`. The chart keeps its Heros comma.

The LCD contours in U+E110 through U+E116 are built from drawn paths and
the Heros alpha outline with a redrawn tail. The alpha lock legend and
annunciator use U+E112. The primary key legend uses U+E11A, a copy of
that outline at 75% width. The radians indicator
uses the ordinary Heros characters `(2π)`. U+E117 contains the reciprocal.
The chart asterisk shares the 71B's six-spoke outline rotated 90°. The
chart and shifted # legend share the same double-quote outline and em size.
