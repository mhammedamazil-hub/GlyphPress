"""Font registry with per-character fallback.

Families are registered lazily: a font file is only parsed when it is used.
"""

from __future__ import annotations

import io
import os
import threading
from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFError, TTFont

from ..errors import SpecError, suggest

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FALLBACK = "GlyphPressFallback"

#: family -> (regular, bold, italic, bold italic)
FAMILIES: dict[str, tuple] = {
    "Inter": ("Inter-Regular", "Inter-Bold", "Inter-Italic", "Inter-BoldItalic"),
    "Inter Light": ("Inter-Light", "Inter-SemiBold", "Inter-Italic", "Inter-BoldItalic"),
    "Inter SemiBold": ("Inter-SemiBold", "Inter-Bold", "Inter-BoldItalic", "Inter-BoldItalic"),
    "EB Garamond": ("EBGaramond-Regular", "EBGaramond-Bold", "EBGaramond-Italic", "EBGaramond-BoldItalic"),
    "Newsreader": ("Newsreader-Regular", "Newsreader-Bold", "Newsreader-Italic", "Newsreader-BoldItalic"),
    "Newsreader Display": ("NewsreaderDisplay-Medium", "NewsreaderDisplay-Medium", "NewsreaderDisplay-Italic", "NewsreaderDisplay-Italic"),
    "Fraunces": ("Fraunces-Black", "Fraunces-Black", "Fraunces-Italic", "Fraunces-Italic"),
    "Space Grotesk": ("SpaceGrotesk-Regular", "SpaceGrotesk-Bold", "SpaceGrotesk-Regular", "SpaceGrotesk-Bold"),
    "Archivo Narrow": ("ArchivoNarrow-Regular", "ArchivoNarrow-Bold", "ArchivoNarrow-Italic", "ArchivoNarrow-Bold"),
    "Archivo ExtraBold": ("Archivo-ExtraBold",) * 4,
    "Manrope": ("Manrope-Regular", "Manrope-Bold", "Manrope-Regular", "Manrope-Bold"),
    "Source Serif 4": ("SourceSerif4-Regular", "SourceSerif4-Bold", "SourceSerif4-Italic", "SourceSerif4-Bold"),
    "JetBrains Mono": ("JetBrainsMono-Regular", "JetBrainsMono-Bold", "JetBrainsMono-Italic", "JetBrainsMono-Bold"),
    "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"),
    "Times": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
    "Courier": ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"),
}
ALIASES = {
    "sans": "Inter", "sans-serif": "Inter", "arial": "Helvetica", "serif": "Source Serif 4", "garamond": "EB Garamond",
    "times new roman": "Times", "times roman": "Times", "times-roman": "Times", "mono": "JetBrains Mono",
    "monospace": "JetBrains Mono", "courier new": "Courier", "georgia": "Source Serif 4", "calibri": "Inter",
}
STANDARD = {n for family in ("Helvetica", "Times", "Courier") for n in FAMILIES[family]} | {"Symbol", "ZapfDingbats"}

_paths: dict[str, bytes | Path] = {}
_extra_fallbacks: list[str] = []
_lock = threading.RLock()


def families() -> list[str]:
    """Names of the font families that can be used right now."""
    return sorted(FAMILIES)


def family_name(name: str) -> str:
    key = str(name).strip()
    if key in FAMILIES:
        return key
    lowered = {k.lower(): k for k in FAMILIES}
    if key.lower() in lowered:
        return lowered[key.lower()]
    if key.lower() in ALIASES:
        return ALIASES[key.lower()]
    for family, styles in FAMILIES.items():
        if key in styles:
            return family
    raise SpecError(f"Unknown font family '{name}'.{suggest(name, FAMILIES)} Add your own with glyphpress.register_font().")


def font_name(family: str, bold: bool = False, italic: bool = False) -> str:
    """Resolve a family and style to a registered ReportLab font name."""
    styles = FAMILIES[family_name(family)]
    return ensure(styles[(1 if bold else 0) + (2 if italic else 0)])


def ensure(name: str) -> str:
    """Register the font file behind ``name`` if that has not happened yet."""
    if name in STANDARD:
        return name
    with _lock:
        if name not in pdfmetrics.getRegisteredFontNames():
            source = _paths.get(name, FONT_DIR / f"{name}.ttf")
            stream = io.BytesIO(source) if isinstance(source, bytes) else str(source)
            pdfmetrics.registerFont(TTFont(name, stream))
    return name


def register_font(family: str, regular, bold=None, italic=None, bold_italic=None, fallback: bool = False) -> str:
    """Add a TrueType or OpenType family.

    ``fallback=True`` also uses the font for characters other fonts lack, which
    is how you add CJK, Devanagari or emoji-free symbol coverage.
    """
    names = []
    for style, source in (("Regular", regular), ("Bold", bold), ("Italic", italic), ("BoldItalic", bold_italic)):
        if source is None:
            names.append(None)
            continue
        name = f"{family.replace(' ', '')}-{style}"
        data = source if isinstance(source, bytes) else None
        if data is None:
            path = Path(os.fspath(source))
            if not path.is_file():
                raise SpecError(f"Font file not found: '{path}'.")
            data = path.read_bytes()
        if data[:4] in (b"OTTO", b"wOFF", b"wOF2"):
            data = _to_truetype(data)
        try:
            pdfmetrics.registerFont(TTFont(name, io.BytesIO(data)))
        except TTFError as exc:
            raise SpecError(f"Font '{source}' cannot be embedded: {exc}") from None
        _paths[name] = data
        names.append(name)
    r, b, i, bi = names
    FAMILIES[family] = (r, b or r, i or r, bi or b or i or r)
    if fallback and r not in _extra_fallbacks:
        _extra_fallbacks.append(r)
    covers.cache_clear()
    return family


def _to_truetype(data: bytes) -> bytes:
    """Convert CFF outlines (.otf) or web fonts to a plain TrueType font."""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont as FT, newTable

    font = FT(io.BytesIO(data))
    font.flavor = None
    if "CFF " in font:
        glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
        table = {}
        for name in order:
            pen = TTGlyphPen(glyphs)
            glyphs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
            table[name] = pen.glyph()
        del font["CFF "]
        if "VORG" in font:
            del font["VORG"]
        font["loca"] = newTable("loca")
        glyf = font["glyf"] = newTable("glyf")
        glyf.glyphOrder, glyf.glyphs = order, table
        maxp = font["maxp"]
        maxp.tableVersion = 0x00010000
        for attr in ("maxZones", "maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
                     "maxStackElements", "maxSizeOfInstructions", "maxComponentElements", "maxPoints", "maxContours",
                     "maxCompositePoints", "maxCompositeContours", "maxComponentDepth"):
            setattr(maxp, attr, 1 if attr == "maxZones" else 0)
        font["post"].formatType = 3.0
        font.sfntVersion = "\000\001\000\000"
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


# ------------------------------------------------------------------- coverage


@lru_cache(maxsize=65536)
def covers(name: str, char: str) -> bool:
    if name in STANDARD:
        try:
            char.encode("cp1252")
            return True
        except UnicodeEncodeError:
            return False
    font = pdfmetrics.getFont(ensure(name))
    return ord(char) in getattr(font.face, "charToGlyph", {})


def _cjk_font(char: str, text: str) -> str | None:
    cp = ord(char)
    if 0xAC00 <= cp <= 0xD7A3 or 0x1100 <= cp <= 0x11FF or 0x3130 <= cp <= 0x318F:
        name = "HYGothic-Medium"
    elif 0x3040 <= cp <= 0x30FF or 0x31F0 <= cp <= 0x31FF:
        name = "HeiseiKakuGo-W5"
    elif 0x3000 <= cp <= 0x303F or 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0xFF00 <= cp <= 0xFFEF or 0xF900 <= cp <= 0xFAFF:
        japanese = any(0x3040 <= ord(c) <= 0x30FF for c in text)
        name = "HeiseiKakuGo-W5" if japanese else "STSong-Light"
    else:
        return None
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(UnicodeCIDFont(name))
    return name


#: Characters that no available font could draw, collected for diagnostics.
missing_characters: set = set()
_INVISIBLE = {0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0xFE0E, 0xFE0F, 0x00AD}


def split_runs(text: str, name: str) -> list[tuple[str, str]]:
    """Split ``text`` into (font name, text) runs so every glyph can be drawn."""
    ensure(name)
    if text.isascii():
        return [(name, text)] if text else []
    bold = "Bold" in name or "Black" in name
    chain = [name, "Inter-Bold" if bold else "Inter-Regular", *_extra_fallbacks, FALLBACK]
    runs: list[list] = []
    for char in text:
        if char.isspace() and char not in " \u00a0" and char != "\n":
            char = " "
        if ord(char) in _INVISIBLE:
            continue
        if runs and not char.isalnum() and runs[-1][0] in chain and covers(runs[-1][0], char):
            chosen = runs[-1][0]  # punctuation stays with its word
        else:
            chosen = next((f for f in chain if covers(f, char)), None) or _cjk_font(char, text)
        if chosen is None:
            missing_characters.add(char)
            chosen, char = FALLBACK, "\u25a1"
        if char == " " and runs:
            chosen = runs[-1][0]
        if runs and runs[-1][0] == chosen:
            runs[-1][1] += char
        else:
            runs.append([chosen, char])
    if len(runs) > 1 and not any(c.isalnum() for c in runs[0][1]) and runs[1][0] in chain and all(covers(runs[1][0], c) for c in runs[0][1]):
        opening = runs.pop(0)[1]  # an opening bracket joins the word it opens
        runs[0][1] = opening + runs[0][1]
    return [(f, t) for f, t in runs]


def text_width(text: str, name: str, size: float) -> float:
    return sum(pdfmetrics.stringWidth(t, f, size) for f, t in split_runs(text, name))


def ascent_descent(name: str, size: float) -> tuple:
    return pdfmetrics.getAscentDescent(ensure(name), size)


def draw_text(canvas, x: float, y: float, text: str, name: str, size: float, color=None, align: str = "left", tracking: float = 0.0) -> float:
    """Draw one line with font fallback. Returns the drawn width."""
    from . import _set_fill

    runs = split_runs(str(text), name)
    width = sum(pdfmetrics.stringWidth(t, f, size) + tracking * len(t) for f, t in runs)
    if align == "right":
        x -= width
    elif align == "center":
        x -= width / 2
    if color is not None:
        _set_fill(canvas, color)
    for font, part in runs:
        canvas.setFont(font, size)
        canvas.drawString(x, y, part, charSpace=tracking)
        x += pdfmetrics.stringWidth(part, font, size) + tracking * len(part)
    return width


def wrap_text(text: str, name: str, size: float, width: float) -> list[str]:
    """Greedy line breaking that also splits words longer than the line."""
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        line = ""
        for word in paragraph.split(" "):
            trial = f"{line} {word}" if line else word
            if not line and not word:
                continue
            if text_width(trial, name, size) <= width:
                line = trial
                continue
            if line:
                lines.append(line)
            while text_width(word, name, size) > width and len(word) > 1:
                cut = len(word)
                while cut > 1 and text_width(word[:cut], name, size) > width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    return lines


def fit_size(text: str, name: str, size: float, width: float, minimum: float = 5.0) -> float:
    """Largest size not above ``size`` at which ``text`` fits on one line."""
    natural = text_width(text, name, size)
    return size if natural <= width or natural == 0 else max(minimum, size * width / natural)
