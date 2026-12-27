#!/usr/bin/env python3
"""Rebuild the fonts bundled in ``glyphpress/assets/fonts``.

This is a maintainer script. Library users never need to run it.

It downloads the upstream *variable* fonts from the Google Fonts repository,
pins them to static instances, subsets them to the scripts GlyphPress supports
out of the box, and writes the OFL licence next to them.

Only fonts published under the SIL OFL 1.1 **without a Reserved Font Name** are
used, because subsetting counts as a modification under the OFL.

    pip install fonttools brotli
    python scripts/build_fonts.py
"""

from __future__ import annotations

import concurrent.futures as cf
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "glyphpress" / "assets" / "fonts"
CACHE = Path("/tmp/glyphpress-font-sources")
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

#: (output name, family, style, upstream dir, upstream file, axis location, tabular digits)
FONTS = [
    ("Inter-Regular", "Inter", "Regular", "inter", "Inter[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("Inter-Bold", "Inter", "Bold", "inter", "Inter[opsz,wght].ttf", {"opsz": 14, "wght": 700}, False),
    ("Inter-Italic", "Inter", "Italic", "inter", "Inter-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("Inter-BoldItalic", "Inter", "Bold Italic", "inter", "Inter-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 700}, False),
    ("Inter-Light", "Inter Light", "Regular", "inter", "Inter[opsz,wght].ttf", {"opsz": 28, "wght": 300}, False),
    ("Inter-SemiBold", "Inter SemiBold", "Regular", "inter", "Inter[opsz,wght].ttf", {"opsz": 18, "wght": 600}, False),
    ("EBGaramond-Regular", "EB Garamond", "Regular", "ebgaramond", "EBGaramond[wght].ttf", {"wght": 400}, False),
    ("EBGaramond-Bold", "EB Garamond", "Bold", "ebgaramond", "EBGaramond[wght].ttf", {"wght": 700}, False),
    ("EBGaramond-Italic", "EB Garamond", "Italic", "ebgaramond", "EBGaramond-Italic[wght].ttf", {"wght": 400}, False),
    ("EBGaramond-BoldItalic", "EB Garamond", "Bold Italic", "ebgaramond", "EBGaramond-Italic[wght].ttf", {"wght": 700}, False),
    ("Newsreader-Regular", "Newsreader", "Regular", "newsreader", "Newsreader[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("Newsreader-Bold", "Newsreader", "Bold", "newsreader", "Newsreader[opsz,wght].ttf", {"opsz": 14, "wght": 700}, False),
    ("Newsreader-Italic", "Newsreader", "Italic", "newsreader", "Newsreader-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("Newsreader-BoldItalic", "Newsreader", "Bold Italic", "newsreader", "Newsreader-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 700}, False),
    ("NewsreaderDisplay-Medium", "Newsreader Display", "Regular", "newsreader", "Newsreader[opsz,wght].ttf", {"opsz": 72, "wght": 500}, False),
    ("NewsreaderDisplay-Italic", "Newsreader Display", "Italic", "newsreader", "Newsreader-Italic[opsz,wght].ttf", {"opsz": 72, "wght": 400}, False),
    ("Fraunces-Black", "Fraunces", "Regular", "fraunces", "Fraunces[SOFT,WONK,opsz,wght].ttf", {"SOFT": 0, "WONK": 0, "opsz": 144, "wght": 800}, False),
    ("Fraunces-Italic", "Fraunces", "Italic", "fraunces", "Fraunces-Italic[SOFT,WONK,opsz,wght].ttf", {"SOFT": 0, "WONK": 0, "opsz": 144, "wght": 400}, False),
    ("SpaceGrotesk-Regular", "Space Grotesk", "Regular", "spacegrotesk", "SpaceGrotesk[wght].ttf", {"wght": 400}, False),
    ("SpaceGrotesk-Bold", "Space Grotesk", "Bold", "spacegrotesk", "SpaceGrotesk[wght].ttf", {"wght": 700}, False),
    ("ArchivoNarrow-Regular", "Archivo Narrow", "Regular", "archivo", "Archivo[wdth,wght].ttf", {"wdth": 82, "wght": 400}, True),
    ("ArchivoNarrow-Bold", "Archivo Narrow", "Bold", "archivo", "Archivo[wdth,wght].ttf", {"wdth": 82, "wght": 700}, True),
    ("ArchivoNarrow-Italic", "Archivo Narrow", "Italic", "archivo", "Archivo-Italic[wdth,wght].ttf", {"wdth": 82, "wght": 400}, True),
    ("Archivo-ExtraBold", "Archivo ExtraBold", "Regular", "archivo", "Archivo[wdth,wght].ttf", {"wdth": 100, "wght": 800}, False),
    ("Manrope-Regular", "Manrope", "Regular", "manrope", "Manrope[wght].ttf", {"wght": 400}, False),
    ("Manrope-Bold", "Manrope", "Bold", "manrope", "Manrope[wght].ttf", {"wght": 800}, False),
    ("SourceSerif4-Regular", "Source Serif 4", "Regular", "sourceserif4", "SourceSerif4[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("SourceSerif4-Bold", "Source Serif 4", "Bold", "sourceserif4", "SourceSerif4[opsz,wght].ttf", {"opsz": 24, "wght": 650}, False),
    ("SourceSerif4-Italic", "Source Serif 4", "Italic", "sourceserif4", "SourceSerif4-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 400}, False),
    ("JetBrainsMono-Regular", "JetBrains Mono", "Regular", "jetbrainsmono", "JetBrainsMono[wght].ttf", {"wght": 400}, False),
    ("JetBrainsMono-Bold", "JetBrains Mono", "Bold", "jetbrainsmono", "JetBrainsMono[wght].ttf", {"wght": 700}, False),
    ("JetBrainsMono-Italic", "JetBrains Mono", "Italic", "jetbrainsmono", "JetBrainsMono-Italic[wght].ttf", {"wght": 400}, False),
]

RANGES = [
    (0x0020, 0x007E), (0x00A0, 0x024F), (0x02B0, 0x02FF), (0x0300, 0x036F),
    (0x0370, 0x03FF), (0x0400, 0x052F), (0x1E00, 0x1EFF), (0x2000, 0x209F),
    (0x20A0, 0x20CF), (0x2100, 0x218F), (0x2190, 0x22FF), (0x2300, 0x23FF),
    (0x2500, 0x25FF), (0x2600, 0x27BF), (0xFB00, 0xFB06),
]
#: Extra scripts that need no shaping, taken from DejaVu for the fallback font.
FALLBACK_RANGES = RANGES + [(0x0250, 0x02AF), (0x0530, 0x058F), (0x10A0, 0x10FF), (0x27C0, 0x27FF), (0x2900, 0x2BFF)]


def _codepoints(ranges):
    return [cp for lo, hi in ranges for cp in range(lo, hi + 1)]


def fetch(directory: str, name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / f"{directory}__{name}"
    if not target.exists():
        url = BASE + directory + "/" + urllib.parse.quote(name)
        data = urllib.request.urlopen(url, timeout=60).read()
        target.write_bytes(data)
    return target


def rename(font: TTFont, ps_name: str, family: str, style: str) -> None:
    table = font["name"]
    keep = {0, 7, 8, 9, 11, 13, 14}
    table.names = [n for n in table.names if n.nameID in keep]
    for name_id, value in {
        1: family,
        2: style,
        3: f"GlyphPress subset; {ps_name}",
        4: f"{family} {style}",
        5: "Version 1.0; static subset for GlyphPress",
        6: ps_name,
    }.items():
        table.setName(value, name_id, 3, 1, 0x409)
        table.setName(value, name_id, 1, 0, 0)


def bake_tabular_digits(font: TTFont) -> None:
    """Point the digit code points at the tabular (tnum) glyphs."""
    if "GSUB" not in font:
        return
    gsub = font["GSUB"].table
    mapping = {}
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag != "tnum":
            continue
        for index in record.Feature.LookupListIndex:
            for sub in gsub.LookupList.Lookup[index].SubTable:
                sub = getattr(sub, "ExtSubTable", sub)
                mapping.update(getattr(sub, "mapping", {}) or {})
    for table in font["cmap"].tables:
        if table.isUnicode():
            for cp in range(0x30, 0x3A):
                name = table.cmap.get(cp)
                if name in mapping:
                    table.cmap[cp] = mapping[name]


def do_subset(font: TTFont, codepoints) -> TTFont:
    options = subset.Options()
    options.layout_features = ["kern", "mark", "mkmk", "ccmp", "locl"]
    options.hinting = False
    options.notdef_outline = True
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.glyph_names = False
    options.drop_tables += ["STAT", "DSIG", "MVAR", "HVAR", "avar", "meta"]
    sub = subset.Subsetter(options)
    sub.populate(unicodes=codepoints)
    sub.subset(font)
    return font


def build(entry) -> str:
    out, family, style, directory, filename, location, tabular = entry
    font = TTFont(fetch(directory, filename))
    font = instancer.instantiateVariableFont(font, location, inplace=False)
    if tabular:
        bake_tabular_digits(font)
    font = do_subset(font, _codepoints(RANGES))
    rename(font, out, family, style)
    path = OUT / f"{out}.ttf"
    font.save(path)
    return f"{out}: {path.stat().st_size // 1024} KB"


def build_fallback() -> str:
    source = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if not source.exists():
        return "DejaVuSans.ttf not found on this system; fallback font left unchanged"
    font = do_subset(TTFont(source), _codepoints(FALLBACK_RANGES))
    rename(font, "GlyphPressFallback", "GlyphPress Fallback", "Regular")
    path = OUT / "GlyphPressFallback.ttf"
    font.save(path)
    return f"GlyphPressFallback: {path.stat().st_size // 1024} KB"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sources = sorted({(e[3], e[4]) for e in FONTS})
    with cf.ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda s: fetch(*s), sources))
    notices = []
    for directory in sorted({e[3] for e in FONTS}):
        notices.append((directory, fetch(directory, "OFL.txt").read_text("utf-8", "replace").replace("\r", "")))
    with cf.ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, FONTS):
            print(line, flush=True)
    print(build_fallback())
    body = notices[0][1].split("\n", 1)[1].strip()
    lines = ["The fonts in this directory are static, subset instances of the following", "typefaces. None of them declares a Reserved Font Name.", ""]
    lines += ["  " + text.split("\n", 1)[0].strip() for _, text in notices]
    lines += ["", body, "", "=" * 70, "GlyphPressFallback.ttf is a subset of DejaVu Sans.", "=" * 70, "", DEJAVU_NOTICE]
    (OUT / "FONT_LICENSES.txt").write_text("\n".join(lines), "utf-8")
    return 0


DEJAVU_NOTICE = """\
Fonts are (c) Bitstream (see below). DejaVu changes are in public domain.

Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved. Bitstream Vera is a
trademark of Bitstream, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy of
the fonts accompanying this license ("Fonts") and associated documentation
files (the "Font Software"), to reproduce and distribute the Font Software,
including without limitation the rights to use, copy, merge, publish,
distribute, and/or sell copies of the Font Software, and to permit persons to
whom the Font Software is furnished to do so, subject to the following
conditions:

The above copyright and trademark notices and this permission notice shall be
included in all copies of one or more of the Font Software typefaces.

The Font Software may be modified, altered, or added to, and in particular the
designs of glyphs or characters in the Fonts may be modified and additional
glyphs or characters may be added to the Fonts, only if the fonts are renamed
to names not containing either the words "Bitstream" or the word "Vera".

This License becomes null and void to the extent applicable to Fonts or Font
Software that has been modified and is distributed under the "Bitstream Vera"
names.

The Font Software may be sold as part of a larger software package but no copy
of one or more of the Font Software typefaces may be sold by itself.

THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF COPYRIGHT, PATENT,
TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL BITSTREAM OR THE GNOME FOUNDATION
BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, INCLUDING ANY GENERAL,
SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF THE USE OR INABILITY TO
USE THE FONT SOFTWARE OR FROM OTHER DEALINGS IN THE FONT SOFTWARE.

Glyphs imported from Arev fonts are (c) Tavmjong Bah, under the same terms with
"Tavmjong Bah" and "Arev" in place of "Bitstream" and "Vera".
"""


if __name__ == "__main__":
    sys.exit(main())
