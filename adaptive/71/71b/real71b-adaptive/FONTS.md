# The fonts of real71b-adaptive.face

The face uses three subsets built from Nonpareil's
`tools/subset_face_fonts.py`. `make_fonts.py` adds the bitmap's straight
quote forms, reshapes the decimal point into a circle and redraws the comma
with a round head and thicker tapered tail. It also thickens the bold angle
marks within their original ink bounds. U+2009 is set to half the ordinary
space advance for the I / R legend. The script widens the Heros outlines and
metrics by 10% for Regular and 14% for Bold. Medium derives from the widened
Regular outlines, with FreeType emboldening the digits, f, g and U+E107.
The keycap symbols keep their horizontal scale.
Regular includes the Large Screen navigation hints (88 characters total).
Bold and Medium each contain 75 characters.

| File | SHA-256 |
|---|---|
| `real71b-adaptive-heros-regular.ttf` | `7b88b5f8b403b64c4d3a440946771fc0d26e5bf611f163026b1e17d64334b5b8` |
| `real71b-adaptive-heros-bold.ttf` | `2ecd9f01f95719369093972b3396f14074bdae4a5eb641d94de05b5592ea7f90` |
| `real71b-adaptive-heros-medium.ttf` | `ede136d59eeba51f941078cca3058e1b4000543e2484ca15add975c61565dcf9` |

Generate the files from the face generator's lettering inventory with
freetype-py installed:

    python3 make_fonts.py /path/to/nonpareil/tools

## TeX Gyre Heros

The letters are TeX Gyre Heros 2.004 (30 X 2009), regular and bold, by
Bogusław Jackowski and Janusz M. Nowacki of the GUST e-foundry: a
Helvetica-like family. It is used as Nonpareil's faces use it,
as the stand-in for HP's lettering.

- Licence: the GUST Font License, an instance of the LaTeX Project Public
  License 1.3c. Both texts are here: `GUST-FONT-LICENSE.txt` and
  `LPPL-1.3c.txt`. `README-TeX-Gyre-Heros.txt` is the font's own readme.
- The licence asks, without requiring it, that a modified font and its file
  be renamed. The subsets therefore are named "Nonpareil Heros 71B", say in their
  name records what they are made from, and keep the copyright and licence
  records of TeX Gyre Heros.
- Source, as Nonpareil keeps it unchanged: `https://mirrors.ctan.org/fonts/tex-gyre.zip`,
  `tex-gyre/opentype/texgyreheros-regular.otf`
  (`6ae1a09d5a940367b7aaaa91ee8bd8a2c333bfe193e7096e23f931357d62081f`)
  and `texgyreheros-bold.otf`
  (`b170162835f4efc288886dd4231406dc47e19b614cf4416836635599d44a7d60`).

## Eric Rechlin's keycap glyphs

The arrows, the slash, and the plus and minus come from Eric Rechlin's
keycap fonts for the HP-15C and HP-16C, as Nonpareil ships them in
`third_party/rechlin-fonts/`.
`tools/keycap_glyphs.py` copies their contours into the subsets at private-use
code points, scaled to the cap height of Heros:

| Code | Glyph | Where the face uses it |
|---|---|---|
| U+E100, U+E101 | left and right chevrons | the cursor keys |
| U+E107 | wide slash | the `/` key |
| U+E108, U+E10B | right and left arrows | annunciators 29 and 4 |
| U+E113, U+E114 | plus and minus | the arithmetic keys |
| U+E122, U+E123 | up and down chevrons | the cursor keys |

## Large Screen terminal fonts

The bundled scalable terminal fonts use the SIL Open Font License 1.1.
The JetBrains Mono and Cascadia Code subsets contain 98 code points:
printable ASCII (U+0020–U+007E), Greek small mu (U+03BC), Greek capital
sigma (U+03A3), and the insert-cursor left arrow (U+2190). The HP-IL
renderer draws individual cells, so the subsets omit ligatures and other
layout tables. Cascadia Code reserves its font name. The modified family
is named **Emu71 Terminal Code**.

| Upstream source | Bundled font | License |
| --- | --- | --- |
| [JetBrains Mono 2.304](https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304), `fonts/ttf/JetBrainsMono-Regular.ttf` | `JetBrainsMono-Terminal.ttf` | `OFL-JetBrainsMono.txt` |
| [Cascadia Code 2407.24](https://github.com/microsoft/cascadia-code/releases/tag/v2407.24), `ttf/static/CascadiaCode-Regular.ttf` | `Emu71TerminalCode-Regular.ttf` | `OFL-Cascadia.txt` |

Place the two original regular TTFs in one directory and run the generator
with fontTools installed.

    python3 make_terminal_fonts.py /path/to/upstream-fonts
