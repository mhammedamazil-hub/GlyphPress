"""Decode text shown with a PDF font: character codes to Unicode and widths."""

from __future__ import annotations

import io
import re

from fontTools import agl
from fontTools.encodings.StandardEncoding import StandardEncoding
from pypdf.generic import ArrayObject, DictionaryObject, StreamObject
from reportlab.pdfbase import _fontdata

_SUBSET = re.compile(r"^[A-Z]{6}\+")
_CODECS = (("UCS2", "utf-16-be"), ("UTF16", "utf-16-be"), ("GBK", "gbk"), ("GB-", "gb2312"), ("RKSJ", "cp932"), ("ETen", "big5"),
           ("B5pc", "big5"), ("HKscs", "big5hkscs"), ("KSCms", "cp949"), ("KSC", "euc_kr"), ("EUC-H", "euc_jp"))


def _standard_name(name: str) -> str | None:
    """Map a font name to one of the 14 standard fonts, if it is one."""
    key = name.replace(" ", "").replace(",", "-")
    if key in _fontdata.widthsByFontGlyph:
        return key
    lowered = key.lower()
    bold, italic = "bold" in lowered, "italic" in lowered or "oblique" in lowered
    if lowered.startswith(("arial", "helvetica")):
        return "Helvetica" + {(0, 0): "", (1, 0): "-Bold", (0, 1): "-Oblique", (1, 1): "-BoldOblique"}[(bold, italic)]
    if lowered.startswith("times"):
        return "Times-" + {(0, 0): "Roman", (1, 0): "Bold", (0, 1): "Italic", (1, 1): "BoldItalic"}[(bold, italic)]
    if lowered.startswith("courier"):
        return "Courier" + {(0, 0): "", (1, 0): "-Bold", (0, 1): "-Oblique", (1, 1): "-BoldOblique"}[(bold, italic)]
    return None


def _glyph_text(name: str) -> str:
    text = agl.toUnicode(name)
    if text:
        return text
    match = re.fullmatch(r"(?:uni|u)([0-9A-Fa-f]{4,6})", name)
    return chr(int(match.group(1), 16)) if match else ""


def _hex_text(token: bytes) -> str:
    digits = re.sub(rb"[^0-9A-Fa-f]", b"", token)
    if len(digits) % 2:
        digits += b"0"
    raw = bytes.fromhex(digits.decode())
    if len(raw) == 1:
        return chr(raw[0])
    return raw.decode("utf-16-be", "ignore")


def parse_cmap(data: bytes) -> tuple:
    """Return ({code: text}, [(bytes, low, high)]) from a ToUnicode CMap."""
    mapping, spaces = {}, []
    for block in re.findall(rb"begincodespacerange(.*?)endcodespacerange", data, re.S):
        for low, high in re.findall(rb"<([0-9A-Fa-f\s]+)>\s*<([0-9A-Fa-f\s]+)>", block):
            low = low.replace(b" ", b"")
            spaces.append((max(1, len(low) // 2), int(low, 16), int(high.replace(b" ", b""), 16)))
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for code, text in re.findall(rb"<([0-9A-Fa-f\s]+)>\s*<([0-9A-Fa-f\s]*)>", block):
            mapping[int(re.sub(rb"\s", b"", code), 16)] = _hex_text(text)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for low, high, target in re.findall(rb"<([0-9A-Fa-f\s]+)>\s*<([0-9A-Fa-f\s]+)>\s*(<[0-9A-Fa-f\s]*>|\[[^\]]*\])", block):
            first, last = int(re.sub(rb"\s", b"", low), 16), int(re.sub(rb"\s", b"", high), 16)
            if last - first > 0xFFFF:
                continue
            if target.startswith(b"["):
                for i, item in enumerate(re.findall(rb"<([0-9A-Fa-f\s]*)>", target)):
                    mapping[first + i] = _hex_text(item)
            else:
                base = _hex_text(target)
                for i in range(last - first + 1):
                    if base:
                        mapping[first + i] = base[:-1] + chr(min(ord(base[-1]) + i, 0x10FFFF))
    return mapping, spaces


class PDFFont:
    """One font resource, ready to decode and (when possible) encode text."""

    def __init__(self, obj: DictionaryObject):
        self.obj = obj
        self.subtype = str(obj.get("/Subtype", "/Type1"))[1:]
        base = str(obj.get("/BaseFont") or obj.get("/Name") or "/Unnamed")[1:].replace("\x00", "")
        self.subset = bool(_SUBSET.match(base))
        self.name = base[7:] if self.subset else base
        self.composite = self.subtype == "Type0"
        self.scale = 0.001
        self.widths: dict[int, float] = {}
        self.default_width = 0.0
        self.unicode: dict[int, str] = {}
        self.codec: str | None = None
        self.spaces: list = []
        self.vertical = False
        self.em = 1.0  # font size units per em; differs from 1 only in odd Type 3 fonts
        self.guessed = False  # text was read from character codes, not from a map
        descriptor_owner = obj
        if self.composite:
            kids = obj.get("/DescendantFonts")
            kids = kids.get_object() if kids is not None else []
            descriptor_owner = kids[0].get_object() if len(kids) else obj
        descriptor = descriptor_owner.get("/FontDescriptor")
        self.descriptor = descriptor.get_object() if descriptor is not None else None
        if not isinstance(self.descriptor, DictionaryObject):
            self.descriptor = DictionaryObject()
        self.embedded = any(k in self.descriptor for k in ("/FontFile", "/FontFile2", "/FontFile3")) or self.subtype == "Type3"
        self.standard = None if self.embedded else _standard_name(self.name)
        self.has_unicode_map = "/ToUnicode" in obj
        self._load_unicode()
        self._load_composite(descriptor_owner) if self.composite else self._load_simple()
        self._load_metrics()
        lowered = self.name.lower()
        flags = int(self.descriptor.get("/Flags", 0) or 0)
        self.bold = any(k in lowered for k in ("bold", "black", "heavy", "semibold", "demi")) or bool(flags & (1 << 18))
        self.italic = "italic" in lowered or "oblique" in lowered or bool(flags & 64)
        self.cache: dict[int, tuple] = {}

    # ------------------------------------------------------------- loading

    def _load_unicode(self) -> None:
        stream = self.obj.get("/ToUnicode")
        stream = stream.get_object() if stream is not None else None
        if isinstance(stream, StreamObject):
            try:
                self.unicode, self.spaces = parse_cmap(stream.get_data())
            except Exception:  # damaged CMap: fall back to the encoding
                self.unicode, self.spaces = {}, []

    def _load_metrics(self) -> None:
        ascent, descent = float(self.descriptor.get("/Ascent", 0) or 0), float(self.descriptor.get("/Descent", 0) or 0)
        if self.standard and not ascent:
            ascent, descent = _fontdata.ascent_descent.get(self.standard, (750, -250))
        ascent, descent = ascent / 1000, -abs(descent) / 1000
        self.ascent = min(1.05, ascent) if ascent > 0.4 else 0.8
        self.descent = max(-0.35, descent) if descent < -0.05 else -0.2
        if self.subtype == "Type3":
            self._load_type3_metrics()

    def _load_type3_metrics(self) -> None:
        """Type 3 glyph space can have any scale: derive the em from the font box."""
        matrix, box = self.obj.get("/FontMatrix"), self.obj.get("/FontBBox")
        try:
            unit = abs(float(matrix.get_object()[3])) or self.scale
            low, high = (float(box.get_object()[i]) * unit for i in (1, 3))
        except (AttributeError, IndexError, TypeError, ValueError):
            unit, low, high = self.scale, 0.0, 0.0
        if high <= low:
            widest = max(self.widths.values(), default=0) * self.scale
            low, high = -0.2 * widest, 0.8 * widest
        em = (high - low) / 1.25
        if em > 0 and not 0.5 < em < 2:
            self.em, self.ascent, self.descent = em, high, low

    def _load_simple(self) -> None:
        obj = self.obj
        names: dict[int, str] = {}
        encoding = obj.get("/Encoding")
        encoding = encoding.get_object() if encoding is not None else None
        base = None
        if isinstance(encoding, DictionaryObject):
            base = encoding.get("/BaseEncoding")
            code = 0
            for item in encoding.get("/Differences", ArrayObject()).get_object():
                item = item.get_object()
                if isinstance(item, (int, float)):
                    code = int(item)
                else:
                    names[code] = str(item)[1:]
                    code += 1
        elif encoding is not None:
            base = encoding
        table: dict[int, str] = {}
        if base in ("/WinAnsiEncoding", "/MacRomanEncoding"):
            codec = "cp1252" if base == "/WinAnsiEncoding" else "mac_roman"
            for code in range(32, 256):
                table[code] = bytes([code]).decode(codec, "ignore")
        elif self.standard in ("Symbol", "ZapfDingbats"):
            glyphs = _fontdata.encodings[self.standard + "Encoding"]
            table = {i: _glyph_text(g) for i, g in enumerate(glyphs) if g}
        else:
            table = self._embedded_encoding() if self.embedded and not self.unicode else {}
            if not table:
                table = {i: _glyph_text(g) for i, g in enumerate(StandardEncoding) if g != ".notdef"}
                if self.subtype == "TrueType":
                    table = {code: bytes([code]).decode("cp1252", "ignore") for code in range(32, 256)}
        table.update({code: _glyph_text(name) for code, name in names.items()})
        if not self.has_unicode_map and names:
            # Fonts made by old TeX tools name glyphs by number; use the code itself.
            lost = [code for code, name in names.items() if not table.get(code)]
            if lost and len(lost) > 0.5 * len(names) and sum(32 < c < 127 for c in lost) > 0.5 * len(lost):
                table.update({code: chr(code) for code in lost if 32 <= code < 127})
                self.guessed = True
        self.table = table
        for code, text in table.items():
            self.unicode.setdefault(code, text)
        widths = obj.get("/Widths")
        first = int(obj.get("/FirstChar", 0) or 0)
        if widths is not None:
            for i, w in enumerate(widths.get_object()):
                try:
                    self.widths[first + i] = float(w.get_object())
                except (TypeError, ValueError):
                    continue
        elif self.standard:
            known = _fontdata.widthsByFontGlyph[self.standard]
            by_text = {_glyph_text(g): w for g, w in known.items()}
            for code, text in table.items():
                self.widths[code] = by_text.get(text, known.get(names.get(code, ""), 0))
        self.default_width = float(self.descriptor.get("/MissingWidth", 0) or 0)
        if not self.widths:
            self.default_width = self.default_width or 500.0
        if self.subtype == "Type3":
            matrix = obj.get("/FontMatrix")
            self.scale = abs(float(matrix.get_object()[0])) if matrix is not None else 0.001

    def _embedded_encoding(self) -> dict:
        """Built-in encoding of an embedded font program."""
        from fontTools.ttLib import TTFont
        from fontTools.cffLib import CFFFontSet

        try:
            if "/FontFile2" in self.descriptor:
                font = TTFont(io.BytesIO(self.descriptor["/FontFile2"].get_object().get_data()), lazy=True)
                best = font.getBestCmap() or {}
                reverse = {glyph: cp for cp, glyph in best.items()}
                for table in font["cmap"].tables:
                    if (table.platformID, table.platEncID) in ((1, 0), (3, 0)):
                        return {code & 0xFF: chr(reverse[g]) if g in reverse and reverse[g] < 0xF000 else _glyph_text(g) for code, g in table.cmap.items()}
            elif "/FontFile3" in self.descriptor:
                fonts = CFFFontSet()
                fonts.decompile(io.BytesIO(self.descriptor["/FontFile3"].get_object().get_data()), None)
                encoding = fonts[0].Encoding
                glyphs = StandardEncoding if encoding == "StandardEncoding" else encoding
                return {i: _glyph_text(g) for i, g in enumerate(glyphs) if g != ".notdef"}
            elif "/FontFile" in self.descriptor:
                data = self.descriptor["/FontFile"].get_object().get_data()[:20000]
                found = re.findall(rb"dup\s+(\d+)\s*/(\S+)\s+put", data)
                return {int(code): _glyph_text(name.decode("latin-1")) for code, name in found}
        except Exception:  # unreadable font program: the caller uses a default
            return {}
        return {}

    def _load_composite(self, kid) -> None:
        encoding = self.obj.get("/Encoding")
        encoding = encoding.get_object() if encoding is not None else "/Identity-H"
        self.identity = True
        self.cids: dict[int, int] = {}
        if isinstance(encoding, StreamObject):
            data = encoding.get_data()
            _, spaces = parse_cmap(data)
            self.spaces = spaces or self.spaces
            for block in re.findall(rb"begincidrange(.*?)endcidrange", data, re.S):
                for low, high, cid in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\d+)", block):
                    for i in range(min(int(high, 16) - int(low, 16) + 1, 0x10000)):
                        self.cids[int(low, 16) + i] = int(cid) + i
            for block in re.findall(rb"begincidchar(.*?)endcidchar", data, re.S):
                for code, cid in re.findall(rb"<([0-9A-Fa-f]+)>\s*(\d+)", block):
                    self.cids[int(code, 16)] = int(cid)
            self.identity = not self.cids
        elif str(encoding) not in ("/Identity-H", "/Identity-V"):
            self.codec = next((codec for key, codec in _CODECS if key in str(encoding)), None)
            self.identity = False
        self.vertical = str(encoding).endswith("-V")
        self.default_width = float(kid.get("/DW", 1000) or 0)
        items = [x.get_object() for x in kid.get("/W", ArrayObject()).get_object()]
        i = 0
        while i < len(items):
            start = int(items[i])
            if i + 1 < len(items) and isinstance(items[i + 1], ArrayObject):
                for j, w in enumerate(items[i + 1]):
                    self.widths[start + j] = float(w.get_object())
                i += 2
            elif i + 2 < len(items):
                for cid in range(start, min(int(items[i + 1]), start + 0xFFFF) + 1):
                    self.widths[cid] = float(items[i + 2])
                i += 3
            else:
                break
        if not self.unicode and "/FontFile2" in self.descriptor:
            from fontTools.ttLib import TTFont

            try:
                font = TTFont(io.BytesIO(self.descriptor["/FontFile2"].get_object().get_data()), lazy=True)
                order = font.getReverseGlyphMap()
                by_glyph = {order[g]: chr(cp) for cp, g in (font.getBestCmap() or {}).items()}
                table = kid.get("/CIDToGIDMap")
                table = table.get_object().get_data() if isinstance(table.get_object() if table is not None else None, StreamObject) else None
                glyph = (lambda cid: int.from_bytes(table[2 * cid : 2 * cid + 2], "big")) if table else (lambda cid: cid)
                pairs = self.cids.items() if self.cids else ((c, c) for c in range(len(table) // 2 if table else max(by_glyph, default=0) + 1))
                self.unicode = {code: by_glyph[glyph(cid)] for code, cid in pairs if glyph(cid) in by_glyph}
            except Exception:  # no usable cmap: text stays unmapped
                self.unicode = {}

    # ------------------------------------------------------------ decoding

    def decode(self, data: bytes) -> list:
        """Return [(code, byte count, text, width in text space units)]."""
        out = []
        if not self.composite:
            for code in data:
                entry = self.cache.get(code)
                if entry is None:
                    entry = self.cache[code] = (code, 1, self.unicode.get(code, ""), self.widths.get(code, self.default_width) * self.scale)
                out.append(entry)
            return out
        i, size = 0, len(data)
        while i < size:
            n = 2
            if self.codec and self.codec != "utf-16-be":
                n = 1 if data[i] < 0x80 or (self.codec == "cp932" and 0xA1 <= data[i] <= 0xDF) else 2
            elif self.spaces and not self.codec:
                for count, low, high in sorted(self.spaces):
                    if i + count <= size and low <= int.from_bytes(data[i : i + count], "big") <= high:
                        n = count
                        break
            chunk = data[i : i + n]
            code = int.from_bytes(chunk, "big")
            key = code | (n << 24)
            entry = self.cache.get(key)
            if entry is None:
                text = self.unicode.get(code, "")
                if not text and self.codec:
                    text = chunk.decode(self.codec, "ignore")
                cid = code if self.identity else self.cids.get(code, code)
                width = self.widths.get(cid, self.default_width)
                if self.codec and n == 1:
                    width = self.widths.get(cid, 500.0)
                entry = self.cache[key] = (code, n, text, width / 1000)
            out.append(entry)
            i += n
        return out

    # ------------------------------------------------------------ encoding

    def encode(self, text: str) -> bytes | None:
        """Encode text with this font, or None when a glyph may be missing.

        Subset fonts only contain the glyphs the document already used, so only
        codes seen while decoding, or mapped *and* given a width, are trusted.
        """
        table: dict[str, tuple] = {}
        for code, n, char, width in self.cache.values():
            if char and (width > 0 or char.isspace()):
                table.setdefault(char, (code, n))
        if self.has_unicode_map and (not self.composite or self.identity):
            for code, char in self.unicode.items():
                if char and self.widths.get(code, 0) > 0:
                    table.setdefault(char, (code, 2 if self.composite else 1))
        if not self.composite and not self.subset:
            for code, char in self.table.items():
                if char and self.widths.get(code, self.default_width) > 0:
                    table.setdefault(char, (code, 1))
        out = b""
        for char in text:
            if char not in table:
                return None
            code, n = table[char]
            out += code.to_bytes(n, "big")
        return out

    def text_width(self, data: bytes) -> float:
        return sum(entry[3] for entry in self.decode(data))
