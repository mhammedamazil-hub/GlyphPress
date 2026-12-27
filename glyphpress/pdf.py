"""Open, inspect and edit existing PDF files.

Coordinates everywhere: points from the top-left corner of the visible page.
Page numbers in calls are 0-based; ``pages`` also accepts "all", "first",
"last", "odd", "even", a list, or a range such as "0-4".
"""

from __future__ import annotations

import functools
import hashlib
import io
import math
import os
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.errors import DependencyError, PyPdfError
from pypdf.generic import (ArrayObject, DictionaryObject, FloatObject, IndirectObject, NameObject, NumberObject, RectangleObject,
                           TextStringObject)

from .editor import annotations as notes
from .editor import content
from .editor.stamp import draw_forms, make_stream, matrix_bytes, page_as_form, paint, place_form, stamp
from .errors import (EditError, ElementNotFoundError, GlyphPressError, MissingDependencyError, PasswordError, SpecError, UnsupportedError,
                     suggest)
from .inspector import LEGEND, IdBook, PageModel, Structure, check_detail, compact_page, detailed_page, font_report
from .inspector.interpreter import Geometry
from .layout import collides, empty_spaces, find_issues
from .positioning import ANCHORS, position_name, region_name, resolve
from .typography import _set_fill, _set_stroke, markup
from .typography.fonts import FAMILIES, draw_text, font_name, text_width
from .utils import area, hex_color, intersect, is_svg, length, luminance, mul, read_bytes, rounded, union

_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg")


def edits(method):
    """Mark a public method as a change: journaled, undoable, all-or-nothing."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        if self._depth:
            return method(self, *args, **kwargs)
        if not self.can_edit:
            raise PasswordError("The owner of this PDF does not allow changes. Open it with the owner password to edit it.")
        self._depth, self._changed, self._reads = 1, False, []
        try:
            result = method(self, *args, **kwargs)
        except Exception:
            self._depth = 0
            if self._changed:
                self._replay(self._journal)
            raise
        self._depth = 0
        self._journal.append((method.__name__, args, kwargs, self._reads))
        self._undone.clear()
        return result

    wrapper.is_edit = True
    return wrapper


class PDF:
    """An open PDF document."""

    def __init__(self, data: bytes, password: str | None = None, path: str | None = None):
        self._original, self._password, self.path = data, password, path
        self._journal: list[tuple] = []
        self._undone: list[tuple] = []
        self._pool: dict[bytes, bytes] = {}  # file contents used by edits, stored once
        self._reads: list[bytes] = []  # contents read by the edit that is running
        self._feed: list[bytes] | None = None  # recorded contents while an edit is replayed
        self._ids = IdBook()
        self.log: list[dict] = []
        self._load()

    # ------------------------------------------------------ open and close

    @classmethod
    def open(cls, source, password: str | None = None) -> "PDF":
        """Open a path, bytes, or a binary file object."""
        path = os.fspath(source) if isinstance(source, (str, os.PathLike)) else None
        return cls(read_bytes(source, "PDF file"), password, path)

    @classmethod
    def new(cls, page_size: Any = "A4", pages: int = 1, landscape: bool = False) -> "PDF":
        """Create a PDF with blank pages."""
        from .document import page_size as size_of

        writer = PdfWriter()
        width, height = size_of(page_size, landscape)
        for _ in range(max(1, int(pages))):
            writer.add_blank_page(width, height)
        buffer = io.BytesIO()
        writer.write(buffer)
        return cls(buffer.getvalue())

    @classmethod
    def merge(cls, sources: list) -> "PDF":
        """Join several PDFs (paths, bytes or PDF objects) into a new one."""
        if not sources:
            raise SpecError("merge() needs at least one PDF.")
        first, *rest = sources
        merged = cls(first.to_bytes()) if isinstance(first, PDF) else cls(cls.open(first).to_bytes())
        for source in rest:
            merged.append(source)
        return merged

    def _load(self) -> None:
        try:
            reader = PdfReader(io.BytesIO(self._original), strict=False)
            self.encrypted = bool(reader.is_encrypted)
            self.can_edit, self._owner = True, False
            if self.encrypted:
                level = int(reader.decrypt(self._password or ""))
                if not level:
                    hint = "The password is wrong." if self._password else "It is encrypted. Pass password='...'."
                    raise PasswordError(f"This PDF could not be opened. {hint}")
                self._owner = level == 2
                rights = reader.user_access_permissions
                if level == 1 and rights is not None:
                    from pypdf.constants import UserAccessPermissions

                    self.can_edit = bool(rights & UserAccessPermissions.MODIFY)
            self.writer = PdfWriter(clone_from=reader)
            self.pdf_version = str(reader.pdf_header).replace("%PDF-", "")
            self._pages = list(self.writer.pages)
        except DependencyError:
            raise MissingDependencyError("Opening an AES-encrypted PDF", "cryptography", "crypto") from None
        except (PyPdfError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
            if isinstance(exc, GlyphPressError):
                raise
            head = self._original[:8]
            what = "The file is not a PDF." if b"%PDF" not in self._original[:1024] else "The PDF is damaged and could not be read."
            raise GlyphPressError(f"{what} (starts with {head!r}; {type(exc).__name__}: {str(exc)[:160]})") from exc
        if not self._pages:
            raise GlyphPressError("The PDF has no pages.")
        self._keep_password = self.encrypted and bool(self._password)
        self._encryption: dict | None = None
        self._depth, self._changed, self._orphans, self._counter = 0, False, False, 0
        self._models: dict[int, PageModel] = {}
        self._fonts: dict = {}
        self._isolated: set[int] = set()
        self._brackets: tuple | None = None
        self._owned: dict = {}
        self._uids: dict[int, int] = {}
        for page in self._pages:
            self._uids[page.indirect_reference.idnum] = len(self._uids)

    def _replay(self, journal: list) -> None:
        """Rebuild the state from the original file plus a list of edits."""
        self._load()
        entries, self.log = list(journal), []
        self._depth = 1
        try:
            for name, args, kwargs, reads in entries:
                self._feed = list(reads)
                getattr(self, name)(*args, **kwargs)
        finally:
            self._depth, self._feed = 0, None
        self._journal = entries

    def undo(self, steps: int = 1) -> "PDF":
        """Take back the last edit (or the last ``steps`` edits)."""
        for _ in range(steps):
            if not self._journal:
                raise EditError("There is nothing to undo.")
            self._undone.append(self._journal[-1])
            self._journal = self._journal[:-1]
        self._replay(self._journal)
        return self

    def redo(self) -> "PDF":
        """Apply the last undone edit again."""
        if not self._undone:
            raise EditError("There is nothing to redo.")
        name, args, kwargs, reads = self._undone.pop()
        rest, self._feed = list(self._undone), list(reads)
        try:
            getattr(self, name)(*args, **kwargs)
        finally:
            self._undone, self._feed = rest, None
        return self

    # ------------------------------------------------------------ plumbing

    def __len__(self) -> int:
        return len(self._pages)

    def __repr__(self) -> str:
        return f"<PDF {self.path or 'in memory'} pages={len(self)} edits={len(self._journal)}>"

    @property
    def page_count(self) -> int:
        return len(self._pages)

    def page(self, index: int = 0) -> "Page":
        """Handle for one page (0-based; -1 is the last page)."""
        return Page(self, self._uid(self._index(index)))

    @property
    def pages(self) -> list["Page"]:
        return [self.page(i) for i in range(len(self))]

    def _index(self, index: Any) -> int:
        if isinstance(index, Page):
            return index.index
        if index in ("first", "last"):
            return 0 if index == "first" else len(self) - 1
        if isinstance(index, str) and index.lstrip("-").isdigit():
            index = int(index)
        if isinstance(index, bool) or not isinstance(index, int):
            raise SpecError(f"page must be a 0-based number, got {index!r}.")
        if not -len(self) <= index < len(self):
            raise ElementNotFoundError(f"Page {index} does not exist. This PDF has {len(self)} page(s), numbered 0 to {len(self) - 1}.")
        return index % len(self)

    def select_pages(self, pages: Any = "all") -> list[int]:
        """Resolve a page selection to a list of 0-based indexes."""
        if pages is None or pages == "all":
            return list(range(len(self)))
        if isinstance(pages, (list, tuple, set, range)):
            return [self._index(p) for p in pages]
        if isinstance(pages, str):
            key = pages.strip().lower()
            if key in ("odd", "even"):  # odd and even as printed, page 1 is odd
                return [i for i in range(len(self)) if (i % 2 == 0) == (key == "odd")]
            if re.fullmatch(r"[\d\s,-]+", key) and ("-" in key[1:] or "," in key):
                out: list[int] = []
                for part in key.split(","):
                    low, _, high = part.strip().partition("-")
                    out += range(self._index(int(low)), self._index(int(high)) + 1) if high else [self._index(int(low))]
                return out
        return [self._index(pages)]

    def _uid(self, index: int) -> int:
        number = self._pages[index].indirect_reference.idnum
        if number not in self._uids:
            self._uids[number] = max(self._uids.values(), default=-1) + 1
        return self._uids[number]

    def _geometry(self, index: int) -> Geometry:
        return Geometry(self._pages[index])

    def _touch(self, index: int | None = None) -> None:
        self._changed = True
        if index is None:
            self._models.clear()
        else:
            self._models.pop(self._uid(index), None)

    def _note(self, action: str, **detail) -> None:
        self.log.append({"step": len(self.log) + 1, "action": action, **{k: v for k, v in detail.items() if v is not None}})

    def model(self, index: int) -> PageModel:
        """Cached structural model of one page."""
        uid = self._uid(index)
        found = self._models.get(uid)
        if found is None or found.index != index:
            numbers = {p.indirect_reference.idnum: i for i, p in enumerate(self._pages)}
            self._sync()
            found = PageModel(self._pages[index], self.writer, uid, index, self._ids, self._fonts, numbers)
            self._models[uid] = found
        return found

    def _sync(self) -> None:
        """Write the page list back into the document's page tree."""
        root = self.writer.root_object
        tree = root["/Pages"].get_object()
        reference = root.raw_get("/Pages")
        tree[NameObject("/Kids")] = ArrayObject(p.indirect_reference for p in self._pages)
        tree[NameObject("/Count")] = NumberObject(len(self._pages))
        for page in self._pages:
            page[NameObject("/Parent")] = reference
        self.writer.flattened_pages = list(self._pages)
        prefix = getattr(self.writer, "_root_page_prefix", None)
        if prefix is not None:
            prefix.reset()

    def _file(self, source: Any, what: str = "file") -> bytes:
        """Read an input and remember its content, so undo never needs the disk."""
        if self._feed:
            data = self._feed.pop(0)
        else:
            data = source.to_bytes(encrypt=False) if isinstance(source, PDF) else read_bytes(source, what)
            data = self._pool.setdefault(hashlib.sha256(data).digest(), data)
        self._reads.append(data)
        return data

    # ---------------------------------------------------------- inspection

    def inspect(self, pages: Any = "all", include_text: bool = True, include_images: bool = True, include_fonts: bool = True,
                include_positions: bool = True, include_vectors: bool = True, render_pages: bool = False, detail: str = "standard",
                preview_dir: str = "previews") -> Structure:
        """Describe the document structure. No page is rendered unless asked."""
        full = check_detail(detail) == "full"
        indexes = self.select_pages(pages)
        models = [self.model(i) for i in indexes]
        report = Structure(self._document_info())
        report["legend"] = LEGEND
        report["pages"] = [detailed_page(m, full, include_text, include_images, include_fonts, include_positions, include_vectors) for m in models]
        if include_fonts:
            report["fonts"] = font_report(models)
        report["unavailable"] = self._gaps(models)
        if render_pages:
            report["previews"] = self.render_pages(indexes, output_dir=preview_dir)
        return report

    def to_json(self, detail: str = "compact", pages: Any = "all") -> Structure:
        """AI-readable structure: "compact", "standard" or "full"."""
        if check_detail(detail) != "compact":
            return self.inspect(pages=pages, detail=detail)
        indexes = self.select_pages(pages)
        info = self._document_info()
        out = Structure({"page_count": len(self)})
        if info["metadata"].get("title"):
            out["title"] = info["metadata"]["title"]
        if info["bookmarks"]:
            out["bookmarks"] = [{"title": b["title"], "page_index": b["page_index"]} for b in info["bookmarks"][:40]]
        out["units"] = "points from top-left; bbox=[left,top,right,bottom]; use page_index in calls"
        out["pages"] = [compact_page(self.model(i)) for i in indexes]
        return out

    def _document_info(self) -> dict:
        root = self.writer.root_object
        marks = root.get("/MarkInfo")
        fields = notes.widgets(self)
        return {
            "page_count": len(self), "pdf_version": self.pdf_version, "encrypted": self.encrypted, "metadata": self.metadata,
            "bookmarks": self.bookmarks(), "tagged": bool(marks and marks.get_object().get("/Marked")), "form_fields": len(fields),
        }

    def _gaps(self, models) -> list[str]:
        gaps = []
        if not self._document_info()["tagged"]:
            gaps.append("semantic structure: the file has no structure tags, so headings, tables and reading order are inferred")
        scans = [m.index for m in models if m.kind == "scanned"]
        if scans:
            gaps.append(f"text of scanned pages (page_index {scans}): run pdf.ocr_page(index)")
        gaps.append("original document model: paragraphs, styles and layout rules of the authoring program are not stored in a PDF")
        return gaps

    def elements(self, page: Any = "all", type: str | None = None) -> list:
        """Element objects with ``id``, ``type``, ``bbox``, ``text`` and ``data``."""
        return [e for i in self.select_pages(page) for e in self.model(i).elements if type is None or e.type == type]

    def element(self, id: str):
        """Look up one element by id."""
        if not isinstance(id, str):
            return id
        key = re.sub(r"^p1_", "", id.strip())
        match = re.match(r"p(\d+)_", key)
        uid = int(match.group(1)) - 1 if match else 0
        index = next((i for i in range(len(self)) if self._uid(i) == uid), None)
        if index is None:
            raise ElementNotFoundError(f"No element '{id}': its page is not part of this document. Call pdf.to_json() for current ids.")
        found = self.model(index).by_id.get(key)
        if found is None:
            options = list(self.model(index).by_id)
            raise ElementNotFoundError(f"No element '{id}' on page {index}.{suggest(key, options[:40]) if options else ' The page has no elements.'} Ids change when content changes; call pdf.to_json() again.")
        return found

    def text(self, pages: Any = "all") -> str:
        """Plain text in reading order; pages are separated by a form feed."""
        return "\f".join("\n\n".join(e.text for e in self.model(i).of("text") if e.text) for i in self.select_pages(pages))

    def search(self, text: str, pages: Any = "all", case: bool = False) -> list[dict]:
        """Find text. Returns page_index, bbox, element id and context."""
        return [m.public() for i in self.select_pages(pages) for m in self._matches(i, text, case)]

    def _matches(self, index: int, text: str, case: bool = False) -> list["_Match"]:
        needle = _fold(" ".join(str(text).split()), case)
        if not needle:
            raise SpecError("The text to search for is empty.")
        out = []
        for element in self.model(index).of("text"):
            chars, owners = [], []
            for n, line in enumerate(element.block.lines):
                if n:
                    chars.append(" ")
                    owners.append(None)
                for w, word in enumerate(line.words):
                    if w:
                        chars.append(" ")
                        owners.append(None)
                    for glyph, record in word[2]:
                        for ch in glyph.text:
                            chars.append(ch)
                            owners.append((glyph, record, n))
            hay = _fold("".join(chars), case)
            if len(hay) != len(chars):
                hay = "".join(chars)
            start = hay.find(needle)
            while start >= 0:
                found = [o for o in owners[start : start + len(needle)] if o]
                shown = "".join(chars)
                out.append(_Match(index, element, found, shown[start : start + len(needle)], shown[max(0, start - 30) : start + len(needle) + 30]))
                start = hay.find(needle, start + len(needle))
        return out

    def find_empty_spaces(self, page: Any = 0, min_width: Any = 60, min_height: Any = 40, margin: Any = 24, limit: int = 5) -> list[dict]:
        """Free rectangles for new content, largest first."""
        return empty_spaces(self.model(self._index(page)), min_width, min_height, margin, limit)

    def find_issues(self, pages: Any = "all") -> list[dict]:
        """Overlaps, clipping and content outside the page."""
        return [{"page_index": i, **issue} for i in self.select_pages(pages) for issue in find_issues(self.model(i))]

    def extract_images(self, output_dir: str | None = None, pages: Any = "all") -> list[dict]:
        """Extract embedded images; writes files when ``output_dir`` is given."""
        out, seen = [], {}
        for index in self.select_pages(pages):
            for element in self.model(index).of("image"):
                obj = (element.records[0].data or {}).get("object")
                entry = {"id": element.id, "page_index": index, "width": element.data["width"], "height": element.data["height"], "bbox": rounded(element.bbox)}
                if obj is None:
                    entry["error"] = "inline images cannot be extracted"
                    out.append(entry)
                    continue
                try:
                    if id(obj) not in seen:
                        seen[id(obj)] = content.image_file(obj)
                    data, extension = seen[id(obj)]
                except Exception as exc:  # exotic encodings: report, do not fail
                    entry["error"] = f"cannot decode this image: {exc}"
                    out.append(entry)
                    continue
                entry["format"] = extension
                if output_dir:
                    folder = Path(output_dir)
                    folder.mkdir(parents=True, exist_ok=True)
                    target = folder / f"page{index}_{element.id}.{extension}"
                    target.write_bytes(data)
                    entry["file"] = str(target)
                else:
                    entry["data"] = data
                out.append(entry)
        return out

    # ----------------------------------------------------------- placement

    def _place(self, index: int, width: float, height: float, options: dict, default="top_left") -> tuple:
        """Resolve position options to the top-left corner of a box."""
        g = self._geometry(index)
        anchors = [(k, options[k]) for k in ANCHORS if options.get(k) is not None]
        if len(anchors) > 1:
            raise SpecError(f"Use only one of {', '.join(ANCHORS)}; got {' and '.join(k for k, _ in anchors)}.")
        anchor = relation = None
        if anchors:
            relation, target = anchors[0]
            element = self.element(target)
            if element.page_index != index:
                raise SpecError(f"Element '{target}' is on page {element.page_index}, not on page {index}.")
            anchor = element.bbox
        return resolve(g.width, g.height, width, height, position=options.get("position"), x=options.get("x"), y=options.get("y"),
                       margin=options.get("margin", 36), anchor=anchor, relation=relation, align=options.get("align") or "left",
                       spacing=options.get("spacing", 12), default=default)

    def _anchor_page(self, page: Any, options: dict) -> int:
        """An anchor element decides the page when no page is given."""
        if page is None:
            target = next((options[k] for k in ANCHORS if options.get(k) is not None), None)
            return self.element(target).page_index if target is not None else 0
        return self._index(page)

    def _under(self, index: int) -> tuple:
        """(paint below?, blend mode) for content that should sit behind text."""
        paper = [e for e in self.model(index).of("vector", "image") if self.model(index).is_background(e)]
        if not paper:
            return True, None
        fill = paper[-1].data.get("fill")
        dark = isinstance(fill, str) and fill.startswith("#") and luminance(fill) < 0.25
        return False, "Screen" if dark else "Multiply"

    def _stamp(self, index: int, draw, layer: str = "over") -> None:
        below, blend = self._under(index) if layer == "under" else (False, None)

        def run(c, _i, w, h):
            if blend:
                c.setBlendMode(blend)
            draw(c, w, h)

        stamp(self, [index], run, below)

    # ---------------------------------------------------------------- text

    @edits
    def add_text(self, text, page: Any = None, *, position=None, x=None, y=None, width=None, size: float = 12, font: str = "Inter",
                 color="#111111", bold: bool = False, italic: bool = False, align: str | None = None, rotation: float = 0, opacity: float = 1,
                 margin=36, background=None, border=None, padding=None, radius: float = 3, line_height: float = 1.32, below=None, above=None,
                 left_of=None, right_of=None, inside=None, spacing=12, layer: str = "over") -> "PDF":
        """Write text. Long text wraps inside ``width`` (or the page margins)."""
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import Paragraph

        where = {"position": position, "x": x, "y": y, "margin": margin, "below": below, "above": above, "left_of": left_of, "right_of": right_of,
                 "inside": inside, "spacing": spacing, "align": align}
        index = self._anchor_page(page, where)
        g = self._geometry(index)
        if not markup.plain(text).strip():
            raise SpecError("The text is empty. Give at least one visible character.")
        size = length(size, None, "size")
        if size <= 0:
            raise SpecError("size must be greater than 0.")
        pad = length(padding, None, "padding") if padding is not None else (size * 0.6 if background or border else 0.0)
        name = position_name(position) if position else ""
        inner = align or ("center" if name.endswith("center") else "right" if name.endswith("right") else "left")
        if inside is not None or left_of is not None or right_of is not None or inner in ("top", "middle", "bottom"):
            inner = "center" if inside is not None else "left"  # here align positions the box, not the lines
        styles = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}
        if inner not in styles:
            raise SpecError(f"align is {align!r}.{suggest(align, styles)}")
        style = ParagraphStyle("t", fontName=font_name(font, bold, italic), fontSize=size, leading=size * line_height, textColor=hex_color(color), alignment=styles[inner], splitLongWords=1)
        body = Paragraph(markup.to_xml(text, font, bold=bold, italic=italic, size=size), style)
        side = min(length(margin if not isinstance(margin, (list, tuple)) else margin[0], g.width, "margin"), g.width * 0.12)
        room = g.width - 2 * side
        if x is not None:
            room = max(24.0, g.width - length(x, g.width, "x") - min(side, 24))
        elif below is not None or above is not None:
            room = max(24.0, g.width - self.element(below or above).bbox[0] - min(side, 24)) if (align or "left") == "left" else room
        if width is not None:
            limit = length(width, g.width, "width") - 2 * pad
        else:
            body.wrap(1e5, 1e5)
            limit = min(max(body.getActualLineWidths0(), default=1.0) + 0.5, room - 2 * pad)
        if limit < size * 0.5:
            raise SpecError(f"There is no room for this text on a page {g.width:.0f} points wide. Use a smaller size, a larger width or a different position.")
        _, tall = body.wrap(limit, 1e5)
        w, h = limit + 2 * pad, tall + 2 * pad
        left, top = self._place(index, w, h, where)
        back, edge = hex_color(background) if background else None, hex_color(border) if border else None

        def draw(c, pw, ph):
            c.translate(left + w / 2, ph - top - h / 2)
            c.rotate(rotation)
            if opacity < 1:
                c.setFillAlpha(opacity)
                c.setStrokeAlpha(opacity)
            if back or edge:
                if back:
                    _set_fill(c, back)
                if edge:
                    _set_stroke(c, edge)
                    c.setLineWidth(0.9)
                c.roundRect(-w / 2, -h / 2, w, h, min(radius, w / 2, h / 2), stroke=1 if edge else 0, fill=1 if back else 0)
            body.drawOn(c, -w / 2 + pad, -h / 2 + pad)

        self._stamp(index, draw, layer)
        box = (left, top, left + w, top + h)
        outside = box[0] < -1 or box[1] < -1 or box[2] > g.width + 1 or box[3] > g.height + 1
        self._note("add_text", page=index, text=markup.plain(text)[:60], bbox=rounded(box), warning="part of the text is outside the page" if outside else None)
        return self

    def add_paragraph(self, text, page: Any = None, *, size: float = 11, width=None, **options) -> "PDF":
        """Text that wraps between the page margins."""
        if width is None and options.get("position") is None and options.get("x") is None and not any(options.get(k) for k in ANCHORS):
            index = self._index(page or 0)
            side = length(options.get("margin", 36), self._geometry(index).width, "margin")
            width = self._geometry(index).width - 2 * side
        return self.add_text(text, page, size=size, width=width, line_height=options.pop("line_height", 1.45), **options)

    def add_heading(self, text, page: Any = None, *, size: float = 22, bold: bool = True, **options) -> "PDF":
        return self.add_text(text, page, size=size, bold=bold, **options)

    def add_text_box(self, text, page: Any = None, *, background="#f4f6fa", border="#c9d1de", size: float = 11, width=220, **options) -> "PDF":
        """Text in a filled, outlined box."""
        return self.add_text(text, page, size=size, width=width, background=background, border=border, **options)

    def add_label(self, text, page: Any = None, *, background="#1d3fbb", color="#ffffff", size: float = 9, **options) -> "PDF":
        """Small rounded tag."""
        return self.add_text(text, page, size=size, color=color, background=background, bold=True, radius=20, padding=options.pop("padding", size * 0.55), **options)

    # -------------------------------------------------------------- images

    def _picture(self, file):
        from .components.media import Picture

        if isinstance(file, str) and file.lstrip().startswith("<"):
            return Picture(file)
        data = self._file(file, "Image")
        return Picture(data.decode("utf-8", "replace") if is_svg(file, data) else data)

    @edits
    def add_image(self, file, page: Any = None, *, position=None, x=None, y=None, width=None, height=None, fit: str = "contain", crop=None,
                  rotation: float = 0, opacity: float = 1, margin=36, below=None, above=None, left_of=None, right_of=None, inside=None,
                  align: str | None = None, spacing=12, radius: float = 0, layer: str = "over") -> "PDF":
        """Place a PNG, JPEG, WebP or SVG image. The aspect ratio is kept."""
        where = {"position": position, "x": x, "y": y, "margin": margin, "below": below, "above": above, "left_of": left_of, "right_of": right_of,
                 "inside": inside, "spacing": spacing, "align": align}
        index, picture = self._anchor_page(page, where), self._picture(file)
        if fit not in ("contain", "cover", "stretch"):
            raise SpecError(f"fit is {fit!r}.{suggest(fit, ('contain', 'cover', 'stretch'))}")
        g = self._geometry(index)
        cut = _crop(crop)
        natural_w, natural_h = picture.width * (1 - cut[0] - cut[2]), picture.height * (1 - cut[1] - cut[3])
        w = length(width, g.width, "width") if width is not None else None
        h = length(height, g.height, "height") if height is not None else None
        if w is None and h is None:
            w = min(natural_w, g.width * 0.3)
        if w is None:
            w = h * natural_w / natural_h
        if h is None:
            h = w * natural_h / natural_w
        if w <= 0 or h <= 0:
            raise SpecError("Image width and height must be greater than 0.")
        if fit == "contain":  # shrink the box to the image so placement is exact
            scale = min(w / natural_w, h / natural_h)
            slack = (w - natural_w * scale, h - natural_h * scale)
            box_w, box_h, (w, h) = w, h, (natural_w * scale, natural_h * scale)
        if fit == "contain" and x is not None:
            left, top = self._place(index, box_w, box_h, where)
            left, top = left + slack[0] / 2, top + slack[1] / 2
        else:
            left, top = self._place(index, w, h, where)

        def draw(c, pw, ph):
            c.translate(left + w / 2, ph - top - h / 2)
            c.rotate(rotation)
            if not any(cut):
                picture.draw(c, -w / 2, -h / 2, w, h, "stretch" if fit == "contain" else fit, radius, opacity)
                return
            path = c.beginPath()
            path.rect(-w / 2, -h / 2, w, h)
            c.clipPath(path, stroke=0, fill=0)
            sx, sy = w / natural_w, h / natural_h
            if fit == "cover":
                sx = sy = max(sx, sy)
            fw, fh = picture.width * sx, picture.height * sy
            ox = -natural_w * sx / 2 - cut[0] * fw
            oy = -natural_h * sy / 2 - cut[3] * fh
            picture.draw(c, ox, oy, fw, fh, "stretch", 0, opacity)

        box = (left, top, left + w, top + h)
        hits = collides(self.model(index), box) if layer == "over" else []
        self._stamp(index, draw, layer)
        self._note("add_image", page=index, file=str(file)[:80] if isinstance(file, (str, os.PathLike)) else "image data", bbox=rounded(box), covers=hits[:8] or None)
        return self

    def add_logo(self, file, page: Any = "all", *, position="top_right", width=90, margin=28, **options) -> "PDF":
        """Put the same logo on every selected page."""
        return self._each(page, lambda i: self.add_image(file, i, position=position, width=width, margin=margin, **options))

    def add_signature(self, file, page: Any = "last", *, position="bottom_right", width=130, margin=60, **options) -> "PDF":
        """Place a picture of a signature. This is not a cryptographic signature."""
        return self.add_image(file, self._index(page), position=position, width=width, margin=margin, **options)

    def _each(self, pages, action) -> "PDF":
        for index in self.select_pages(pages):
            action(index)
        return self

    def place(self, item, page: Any = None, **options) -> "PDF":
        """Place an image file or text, usually relative to an element.

        ``pdf.place("logo.png", below="text_001", align="left", spacing=20)``
        """
        is_image = not isinstance(item, str) or item.lower().endswith(_IMAGE_SUFFIXES) or item.lstrip().startswith("<svg")
        return self.add_image(item, page, **options) if is_image else self.add_text(item, page, **options)

    def _image_element(self, id: str):
        element = self.element(id)
        if element.type != "image":
            raise SpecError(f"'{id}' is a {element.type} element, not an image.{suggest(id, [e.id for e in self.model(element.page_index).of('image')])}")
        return element

    @edits
    def replace_image(self, element: str, file, fit: str = "contain") -> "PDF":
        """Swap an image but keep its place on the page."""
        target = self._image_element(element)
        record, index = target.records[0], target.page_index
        w = max(1.0, math.hypot(record.matrix[0], record.matrix[1]))
        h = max(1.0, math.hypot(record.matrix[2], record.matrix[3]))
        form = content.picture_form(self, self._picture(file), w, h, fit)
        self._counter += 1
        name = f"/GPR{self._counter}"
        changes: dict = {}
        content.add_edit(changes, record.path, record.op, [
            ([], b"q"), ([FloatObject(1 / w), FloatObject(0), FloatObject(0), FloatObject(1 / h), FloatObject(0), FloatObject(0)], b"cm"), ([NameObject(name)], b"Do"), ([], b"Q")])
        content._attach(self, index, record.path, (name, form), changes)
        content.apply_edits(self, index, changes)
        self._note("replace_image", page=index, element=target.id)
        return self

    @edits
    def update_image(self, element: str, *, x=None, y=None, width=None, height=None, rotation: float | None = None, crop=None, position=None, margin=36) -> "PDF":
        """Move, resize, rotate or crop an image that is already on the page."""
        target = self._image_element(element)
        record, index, g = target.records[0], target.page_index, self._geometry(target.page_index)
        w0, h0 = math.hypot(record.matrix[0], record.matrix[1]), math.hypot(record.matrix[2], record.matrix[3])
        w = length(width, g.width, "width") if width is not None else None
        h = length(height, g.height, "height") if height is not None else None
        w, h = (w or (h * w0 / h0 if h else w0)), (h or (w * h0 / w0 if w else h0))
        if position is not None:
            left, top = self._place(index, w, h, {"position": position, "margin": margin})
        else:
            left = length(x, g.width, "x") if x is not None else record.bbox[0]
            top = length(y, g.height, "y") if y is not None else record.bbox[1]
        turn = record.angle if rotation is None else rotation
        if rotation is None and (x is None and y is None and position is None and width is None and height is None):
            matrix = None
        else:
            matrix = content.unit_target(left, top, w, h, turn)
        content.transform_image(self, index, record, matrix, _crop(crop) if crop is not None else None)
        self._note("update_image", page=index, element=target.id)
        return self

    @edits
    def remove(self, element: str) -> "PDF":
        """Delete any element: text, image, vector, link, annotation or field."""
        target = self.element(element)
        index, changes = target.page_index, {}
        if target.type in ("link", "annotation", "field"):
            content.drop_annotations(self, index, lambda e: e.id == target.id)
        elif target.type == "text":
            doomed = {id(g) for line in target.block.lines for g, _ in line.glyphs}
            content.drop_glyphs(self, index, lambda g, r: id(g) in doomed, changes)
            content.apply_edits(self, index, changes)
        else:
            for record in target.records:
                content.erase_record(record, changes)
            content.apply_edits(self, index, changes)
        self._note("remove", page=index, element=target.id, type=target.type)
        return self

    remove_image = remove

    # -------------------------------------------------------------- shapes

    @edits
    def add_shape(self, kind: str, page: Any = None, *, x=None, y=None, width=None, height=None, x2=None, y2=None, position=None, fill=None,
                  stroke=None, stroke_width: float = 1, radius: float = 0, opacity: float = 1, dashed: bool = False, margin=36, below=None, above=None,
                  left_of=None, right_of=None, inside=None, align: str | None = None, spacing=12, layer: str = "over") -> "PDF":
        """Draw a line, rectangle, circle, ellipse, triangle or arrow."""
        kinds = ("line", "rectangle", "circle", "ellipse", "triangle", "arrow")
        if kind not in kinds:
            raise SpecError(f"Unknown shape '{kind}'.{suggest(kind, kinds)}")
        where = {"position": position, "x": x, "y": y, "margin": margin, "below": below, "above": above, "left_of": left_of, "right_of": right_of,
                 "inside": inside, "spacing": spacing, "align": align}
        index = self._anchor_page(page, where)
        g = self._geometry(index)
        linear = kind in ("line", "arrow")
        if linear and x is not None and x2 is not None:
            ax, ay = length(x, g.width, "x"), length(y or 0, g.height, "y")
            bx, by = length(x2, g.width, "x2"), length(y2 if y2 is not None else (y or 0), g.height, "y2")
        else:
            w = length(width, g.width, "width") if width is not None else (g.width - 72 if linear else 100.0)
            h = length(height, g.height, "height") if height is not None else (0.0 if linear else w if kind == "circle" else 60.0)
            ax, ay = self._place(index, w, h, where)
            bx, by = ax + w, ay + h
        paint_fill = hex_color(fill) if fill else None
        paint_stroke = hex_color(stroke) if stroke else ("#111111" if linear or not fill else None)

        def draw(c, pw, ph):
            if opacity < 1:
                c.setFillAlpha(opacity)
                c.setStrokeAlpha(opacity)
            if paint_fill:
                _set_fill(c, paint_fill)
            if paint_stroke:
                _set_stroke(c, paint_stroke)
                c.setLineWidth(stroke_width)
            if dashed:
                c.setDash(5, 3)
            mode = {"stroke": 1 if paint_stroke else 0, "fill": 1 if paint_fill else 0}
            x0, x1, y0, y1 = ax, bx, ph - by, ph - ay
            if linear:
                c.line(ax, ph - ay, bx, ph - by)
                if kind == "arrow":
                    angle, head = math.atan2(ay - by, bx - ax), max(7.0, stroke_width * 4)
                    _set_fill(c, paint_stroke)
                    path = c.beginPath()
                    path.moveTo(bx, ph - by)
                    for turn in (2.7, -2.7):
                        path.lineTo(bx + head * math.cos(angle + turn), ph - by + head * math.sin(angle + turn))
                    path.close()
                    c.drawPath(path, stroke=0, fill=1)
            elif kind == "rectangle":
                c.roundRect(x0, y0, x1 - x0, y1 - y0, min(radius, abs(x1 - x0) / 2, abs(y1 - y0) / 2), **mode) if radius else c.rect(x0, y0, x1 - x0, y1 - y0, **mode)
            elif kind == "circle":
                c.circle((x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2, **mode)
            elif kind == "ellipse":
                c.ellipse(x0, y0, x1, y1, **mode)
            else:
                path = c.beginPath()
                path.moveTo(x0, y0)
                path.lineTo(x1, y0)
                path.lineTo((x0 + x1) / 2, y1)
                path.close()
                c.drawPath(path, **mode)

        self._stamp(index, draw, layer)
        self._note("add_shape", page=index, kind=kind, bbox=rounded((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))))
        return self

    def add_line(self, x, y, x2, y2, page: Any = 0, *, color="#111111", width: float = 1, dashed: bool = False) -> "PDF":
        return self.add_shape("line", page, x=x, y=y, x2=x2, y2=y2, stroke=color, stroke_width=width, dashed=dashed)

    def add_rectangle(self, x, y, width, height, page: Any = 0, **options) -> "PDF":
        return self.add_shape("rectangle", page, x=x, y=y, width=width, height=height, **options)

    def add_circle(self, x, y, diameter, page: Any = 0, **options) -> "PDF":
        """Circle whose bounding box starts at x, y."""
        return self.add_shape("circle", page, x=x, y=y, width=diameter, height=diameter, **options)

    def add_divider(self, y, page: Any = 0, *, color="#c9d1de", width: float = 0.8, margin=36) -> "PDF":
        """Horizontal rule between the page margins."""
        g = self._geometry(self._index(page))
        side = length(margin, g.width, "margin")
        return self.add_line(side, y, g.width - side, y, page, color=color, width=width)

    def add_border(self, page: Any = "all", *, color="#111111", width: float = 1, margin=18, radius: float = 0) -> "PDF":
        """Frame around the page."""
        def one(index):
            g = self._geometry(index)
            inset = length(margin, g.width, "margin")
            self.add_shape("rectangle", index, x=inset, y=inset, width=g.width - 2 * inset, height=g.height - 2 * inset, stroke=color, stroke_width=width, radius=radius)

        return self._each(page, one)

    def add_panel(self, x, y, width, height, page: Any = 0, *, color="#eef2fb", radius: float = 6, opacity: float = 1) -> "PDF":
        """Background panel painted behind the existing content."""
        return self.add_shape("rectangle", page, x=x, y=y, width=width, height=height, fill=color, radius=radius, opacity=opacity, layer="under")

    # -------------------------------------------------- repeated page items

    @edits
    def add_watermark(self, text: str | None = None, image=None, pages: Any = "all", *, opacity: float = 0.12, color="#6b7280", rotation: float | None = None,
                      size: float | None = None, layer: str = "over") -> "PDF":
        """Large diagonal text (or an image) across the selected pages."""
        if (text is None) == (image is None):
            raise SpecError("add_watermark needs either text or image.")
        indexes, name = self.select_pages(pages), font_name("Inter", True)
        picture = self._picture(image) if image is not None else None

        def draw(c, index, w, h):
            below, blend = self._under(index) if layer == "under" else (False, None)
            if blend:
                c.setBlendMode(blend)
            angle = math.degrees(math.atan2(h, w)) if rotation is None else rotation
            c.translate(w / 2, h / 2)
            if picture:
                c.rotate(rotation or 0)
                side = min(w, h) * 0.6 if size is None else size
                picture.draw(c, -side / 2, -side / 2, side, side, "contain", 0, opacity)
                return
            c.rotate(angle)
            c.setFillAlpha(opacity)
            point = size or min(130.0, 0.74 * math.hypot(w, h) / max(text_width(text, name, 1), 0.1))
            draw_text(c, 0, -point * 0.35, text, name, point, hex_color(color), "center")

        stamp(self, indexes, draw, below=layer == "under" and all(self._under(i)[0] for i in indexes))
        self._note("add_watermark", pages=indexes, text=text)
        return self

    def _running(self, action, pages, position, size, color, font, margin, make, skip_first=False) -> "PDF":
        indexes = [i for i in self.select_pages(pages) if not (skip_first and i == 0)]
        name, ink = font_name(font), hex_color(color)
        spot = position_name(position)

        def draw(c, index, w, h):
            text = make(index)
            wide = text_width(text, name, size)
            left, top = resolve(w, h, wide, size, position=spot, margin=margin)
            draw_text(c, left, h - top - size * 0.82, text, name, size, ink)

        if indexes:
            stamp(self, indexes, draw)
        self._note(action, pages=indexes, position=spot)
        return self

    @edits
    def add_page_numbers(self, position: str = "bottom_center", format: str = "{page}", pages: Any = "all", *, start: int = 1, size: float = 9,
                         color="#4b5563", font: str = "Inter", margin=24, skip_first: bool = False) -> "PDF":
        """Page numbers. ``format`` may use {page} and {total}."""
        total = len(self) + start - 1
        return self._running("add_page_numbers", pages, position, size, color, font, margin,
                             lambda i: format.replace("{page}", str(i + start)).replace("{total}", str(total)), skip_first)

    @edits
    def add_header(self, text: str, pages: Any = "all", *, align: str = "center", size: float = 9, color="#4b5563", font: str = "Inter", margin=24, skip_first: bool = False) -> "PDF":
        """The same line at the top of the pages."""
        return self._running("add_header", pages, f"top_{align}", size, color, font, margin, lambda i: self._tokens(text, i), skip_first)

    @edits
    def add_footer(self, text: str, pages: Any = "all", *, align: str = "center", size: float = 9, color="#4b5563", font: str = "Inter", margin=24, skip_first: bool = False) -> "PDF":
        """The same line at the bottom of the pages."""
        return self._running("add_footer", pages, f"bottom_{align}", size, color, font, margin, lambda i: self._tokens(text, i), skip_first)

    def _tokens(self, text, index) -> str:
        return str(text).replace("{page}", str(index + 1)).replace("{total}", str(len(self))).replace("{title}", str(self.metadata.get("title", "")))

    # -------------------------------------------- annotations and links

    def _boxes(self, text, element, page, case=False) -> dict[int, list]:
        """Visual line boxes per page for a text search or an element."""
        out: dict[int, list] = {}
        if (text is None) == (element is None):
            raise SpecError("Give either text= or element=.")
        if element is not None:
            target = self.element(element)
            out[target.page_index] = [line.bbox for line in target.block.lines] if target.block is not None else [target.bbox]
            return out
        for index in self.select_pages(page):
            for match in self._matches(index, text, case):
                out.setdefault(index, []).extend(match.boxes)
        if not out:
            raise ElementNotFoundError(f"The text {text!r} was not found{'' if page in (None, 'all') else f' on page {page}'}. Check spelling with pdf.search() or pdf.text().")
        return out

    def _markup(self, kind, text, element, page, color, note, author, case) -> "PDF":
        boxes = self._boxes(text, element, page, case)
        for index, found in boxes.items():
            for box in found if element is None else [found]:
                notes.markup(self, index, kind, box if element is not None else [box], hex_color(color), note, author)
        self._note(kind.lower(), pages=sorted(boxes), text=text, element=element, matches=sum(len(b) for b in boxes.values()))
        return self

    @edits
    def highlight(self, text: str | None = None, page: Any = "all", *, element: str | None = None, color="#ffe066", note: str | None = None, author: str | None = None, case: bool = False) -> "PDF":
        """Highlight every occurrence of ``text``, or one element."""
        return self._markup("Highlight", text, element, page, color, note, author, case)

    @edits
    def underline(self, text: str | None = None, page: Any = "all", *, element: str | None = None, color="#1d4ed8", note: str | None = None, author: str | None = None, case: bool = False) -> "PDF":
        return self._markup("Underline", text, element, page, color, note, author, case)

    @edits
    def strike(self, text: str | None = None, page: Any = "all", *, element: str | None = None, color="#dc2626", note: str | None = None, author: str | None = None, case: bool = False) -> "PDF":
        return self._markup("StrikeOut", text, element, page, color, note, author, case)

    @edits
    def add_link(self, url: str | None = None, page: Any = None, *, target_page: int | None = None, text: str | None = None, element: str | None = None, x=None, y=None, width=None, height=None) -> "PDF":
        """Make text, an element or a rectangle clickable."""
        if (url is None) == (target_page is None):
            raise SpecError("add_link needs either url or target_page.")
        target = self._index(target_page) if target_page is not None else None
        if text is None and element is None:
            if None in (x, y, width, height):
                raise SpecError("add_link needs text=, element=, or x, y, width and height.")
            index = self._index(page or 0)
            g = self._geometry(index)
            left, top = length(x, g.width, "x"), length(y, g.height, "y")
            boxes = {index: [(left, top, left + length(width, g.width, "width"), top + length(height, g.height, "height"))]}
        else:
            boxes = self._boxes(text, element, "all" if page is None else page)
        for index, found in boxes.items():
            for box in found:
                notes.link(self, index, box, url, target)
        self._note("add_link", pages=sorted(boxes), url=url, target_page=target)
        return self

    @edits
    def add_note(self, text: str, page: Any = None, *, x=None, y=None, position=None, author: str | None = None, color="#ffd43b", below=None, above=None, left_of=None, right_of=None, spacing=6, margin=36) -> "PDF":
        """Sticky note (a comment annotation)."""
        where = {"x": x, "y": y, "position": position, "below": below, "above": above, "left_of": left_of, "right_of": right_of, "spacing": spacing, "margin": margin}
        index = self._anchor_page(page, where)
        left, top = self._place(index, 20, 20, where, "top_right")
        notes.note(self, index, left, top, text, author, hex_color(color))
        self._note("add_note", page=index, text=text[:60])
        return self

    # ---------------------------------------------- replace and redact

    @edits
    def replace_text(self, find: str, replace: str, page: Any = "all", *, case: bool = False, strategy: str = "auto") -> list[dict]:
        """Replace text and report how each match was handled.

        ``in_place`` rewrites the text operator with the document's own font.
        ``redraw`` deletes the old glyphs and writes the new text with the
        closest bundled font. ``auto`` tries the first, then the second.
        Matches that would not fit are left unchanged and reported.
        """
        if strategy not in ("auto", "in_place", "redraw"):
            raise SpecError(f"strategy is {strategy!r}.{suggest(strategy, ('auto', 'in_place', 'redraw'))}")
        replace = " ".join(str(replace).split("\n"))
        again = _fold(replace, case).count(_fold(" ".join(find.split()), case))
        report: list[dict] = []
        for index in self.select_pages(page):
            skip = 0
            while True:
                matches = self._matches(index, find, case)
                if skip >= len(matches) or len(report) > 5000:
                    break
                match = matches[skip]
                result = {"page_index": index, "found": match.text, "bbox": rounded(match.bbox), "element": match.element.id}
                reason = None
                if strategy != "redraw":
                    reason = self._replace_in_place(index, match, replace)
                    if reason is None:
                        result.update(replaced=True, strategy="in_place")
                if strategy == "redraw" or (strategy == "auto" and reason is not None):
                    reason = self._replace_redraw(index, match, replace)
                    if reason is None:
                        result.update(replaced=True, strategy="redraw", note="drawn with the closest available font")
                if reason is not None:
                    result.update(replaced=False, reason=reason)
                    skip += 1
                else:
                    skip += again
                report.append(result)
        if not report:
            raise ElementNotFoundError(f"The text {find!r} was not found. Check it with pdf.search({find!r}).")
        self._note("replace_text", find=find, replaced=sum(r["replaced"] for r in report), not_replaced=sum(not r["replaced"] for r in report) or None,
                   reasons=sorted({r["reason"] for r in report if not r["replaced"]}) or None)
        return report

    def _room(self, index: int, match: "_Match", record) -> tuple:
        """(end of the text that moves along, x where other content starts)."""
        model, line = self.model(index), match.element.block.lines[match.glyphs[0][2]]
        ours = {id(g) for g, _, _ in match.glyphs}
        moving = [g for g in record.glyphs if g.text.strip() and g.origin[0] > match.bbox[0] and id(g) not in ours]
        tail = max([match.bbox[2], *(g.bbox[2] for g in moving)])
        others = [ln.bbox[0] for ln in model.lines if ln is not line and ln.bbox[0] >= tail - 0.5 and min(ln.bbox[3], line.bbox[3]) - max(ln.bbox[1], line.bbox[1]) > 0.3 * line.size]
        others += [g.bbox[0] for g, r in line.glyphs if r is not record and g.bbox[0] >= tail - 0.5]
        others += [e.bbox[0] for e in model.of("image") if e.bbox[0] >= tail and intersect((tail, line.bbox[1], self._geometry(index).width, line.bbox[3]), e.bbox)]
        edge = max(match.element.bbox[2], self._geometry(index).width - max(20.0, min(48.0, line.bbox[0])))
        return tail, min([edge, *(o - 0.12 * line.size for o in others)])

    def _replace_in_place(self, index: int, match: "_Match", text: str) -> str | None:
        records = list({id(r): r for _, r, _ in match.glyphs}.values())
        if len({n for _, _, n in match.glyphs}) > 1:
            return "the match spans several lines"
        record = match.glyphs[0][1]
        encoded = record.font.encode(text)
        if encoded is None:
            return "the document font lacks some of the new characters"
        first = match.glyphs[0][0]
        plain_glyph = next((g for g in record.glyphs if g.text.strip()), first)
        own = record.font.decode(encoded)
        code_width = {e[2]: e[3] for e in record.font.cache.values()}
        spacing = plain_glyph.width / record.hs - code_width.get(plain_glyph.text, 0) * record.fs if plain_glyph.text in code_width else 0.0
        fresh = sum(w * record.fs + spacing for _, _, _, w in own) * record.hs
        scale = (record.size / abs(record.fs)) if record.fs else 1.0
        ours = {id(g) for g, _, _ in match.glyphs}
        spots = [i for i, g in enumerate(record.glyphs) if id(g) in ours]
        drop = set(range(spots[0], spots[-1] + 1))
        old = sum(record.glyphs[i].width for i in drop)
        tail, limit = self._room(index, match, record)
        moves = len(records) == 1
        if record.angle == 0:
            overflow = (tail if moves else match.bbox[2]) + (fresh - old) * scale - limit
            if fresh > old and overflow > 0.5:
                return "the new text is too long for the available space"
        elif fresh > old * 1.02:
            return "the new text is too long for the available space"
        changes: dict = {}
        streams = self.model(index).run.streams
        content.add_edit(changes, record.path, record.op, content.rewrite_text(record, streams[record.path][record.op], drop, {spots[0]: (encoded, old if moves else fresh)}))
        for other in records[1:]:
            gone = {i for i, g in enumerate(other.glyphs) if id(g) in ours}
            content.add_edit(changes, other.path, other.op, content.rewrite_text(other, streams[other.path][other.op], gone))
        content.apply_edits(self, index, changes)
        return None

    def _replace_redraw(self, index: int, match: "_Match", text: str) -> str | None:
        if len({n for _, _, n in match.glyphs}) > 1:
            return "the match spans several lines; replace each line separately or use redact() and add_text()"
        first, record, _ = match.glyphs[0]
        family, bold, italic = _similar_font(record.font)
        name, size = font_name(family, bold, italic), record.size
        wide = text_width(text, name, size)
        old = math.hypot(match.glyphs[-1][0].end[0] - first.origin[0], match.glyphs[-1][0].end[1] - first.origin[1])
        room = old
        if record.angle == 0:
            ours = {id(g) for g, _, _ in match.glyphs}
            line = match.element.block.lines[match.glyphs[0][2]]
            after = [g.bbox[0] for g, _ in line.glyphs if id(g) not in ours and g.bbox[0] >= match.bbox[2] - 0.5]
            _, limit = self._room(index, match, record)
            room = max(old, (min(after) - 0.22 * size if after else limit) - match.bbox[0])
        squeeze = min(1.0, room / wide) if wide else 1.0
        if squeeze < 0.72:
            return "the new text is too long for the available space"
        doomed = {id(g) for g, _, _ in match.glyphs}
        changes: dict = {}
        content.drop_glyphs(self, index, lambda g, r: id(g) in doomed, changes)
        x, y, angle, ink = first.origin[0], first.origin[1], record.angle, record.color if record.color.startswith("#") else "#000000"
        content.apply_edits(self, index, changes)

        def draw(c, w, h):
            c.translate(x, h - y)
            c.rotate(angle)
            c.scale(squeeze, 1)
            draw_text(c, 0, 0, text, name, size, ink)

        if text:
            self._stamp(index, draw)
        return None

    @edits
    def redact(self, text: str | None = None, page: Any = "all", *, element: str | None = None, x=None, y=None, width=None, height=None,
               color="#000000", label: str | None = None, case: bool = False) -> dict:
        """Permanently delete content and cover the place with a box.

        The text, pixels and annotations are removed from the file, not hidden.
        Returns what was removed and where copies may remain.
        """
        if text is None and element is None:
            if None in (x, y, width, height):
                raise SpecError("redact needs text=, element=, or x, y, width and height.")
            boxes = {}
            for index in self.select_pages(0 if page == "all" else page):
                g = self._geometry(index)
                left, top = length(x, g.width, "x"), length(y, g.height, "y")
                boxes[index] = [(left, top, left + length(width, g.width, "width"), top + length(height, g.height, "height"))]
        else:
            boxes = self._boxes(text, element, page, case)
        total = {"pages": sorted(boxes), "areas": sum(len(b) for b in boxes.values()), "glyphs": 0, "images": 0, "vectors": 0, "annotations": 0}
        ink = hex_color(color)
        for index, found in boxes.items():
            for key, value in content.redact_boxes(self, index, found).items():
                total[key] += value

            def draw(c, w, h, found=found):
                for b in found:
                    _set_fill(c, ink)
                    c.rect(b[0], h - b[3], b[2] - b[0], b[3] - b[1], stroke=0, fill=1)
                    if label:
                        point = min((b[3] - b[1]) * 0.7, 10, (b[2] - b[0]) * 0.9 / max(text_width(label, "Helvetica", 1), 0.1))
                        draw_text(c, (b[0] + b[2]) / 2, h - (b[1] + b[3]) / 2 - point * 0.35, label, "Helvetica", point, "#ffffff" if luminance(ink) < 0.4 else "#000000", "center")

            self._stamp(index, draw)
        if text:
            needle = _fold(text, case)
            left_over = [f"metadata '{k}'" for k, v in self.metadata.items() if needle in _fold(str(v), case)]
            left_over += [f"bookmark '{b['title']}'" for b in self.bookmarks() if needle in _fold(b["title"], case)]
            if left_over:
                total["still_present_in"] = left_over
        self._note("redact", **total)
        return total

    # --------------------------------------------------------------- pages

    def _new_page(self, dictionary: DictionaryObject, at: int) -> int:
        from pypdf import PageObject

        page = PageObject(self.writer, None)
        for key in dictionary:
            page[NameObject(key)] = dictionary.raw_get(key)
        page.indirect_reference = self.writer._add_object(page)
        self._pages.insert(at, page)
        self._touch()
        return at

    @edits
    def insert_page(self, at: int | None = None, size: Any = None) -> "PDF":
        """Insert a blank page before position ``at`` (default: at the end)."""
        from .document import page_size

        at = len(self) if at is None else max(0, min(int(at) if int(at) >= 0 else len(self) + int(at), len(self)))
        if size is None:
            g = self._geometry(min(at, len(self) - 1))
            width, height = g.width, g.height
        else:
            width, height = page_size(size)
        self._new_page(DictionaryObject({NameObject("/Type"): NameObject("/Page"), NameObject("/Resources"): DictionaryObject(),
                                         NameObject("/MediaBox"): RectangleObject((0, 0, width, height))}), at)
        self._note("insert_page", at=at)
        return self

    @edits
    def delete_page(self, page: Any) -> "PDF":
        """Delete one page or a selection of pages."""
        doomed = sorted(set(self.select_pages(page)), reverse=True)
        if len(doomed) >= len(self):
            raise EditError("A PDF needs at least one page; you cannot delete all of them.")
        for index in doomed:
            del self._pages[index]
        self._orphans = True
        self._touch()
        self._prune_bookmarks()
        self._note("delete_page", pages=sorted(doomed))
        return self

    delete_pages = delete_page

    @edits
    def duplicate_page(self, page: Any = 0, to: int | None = None) -> "PDF":
        """Copy a page; the copy goes right after it or to position ``to``."""
        index = self._index(page)
        source = self._pages[index]
        copy = DictionaryObject({NameObject(k): source.raw_get(k) for k in source if k not in ("/Parent", "/Annots", "/StructParents", "/B")})
        at = index + 1 if to is None else max(0, min(int(to), len(self)))
        self._new_page(copy, at)
        annots = source.get("/Annots")
        kept = []
        for raw in annots.get_object() if annots is not None else []:
            node = raw.get_object()
            if node.get("/Subtype") in ("/Widget", "/Popup"):
                continue  # form fields must stay unique
            clone = DictionaryObject({NameObject(k): node.raw_get(k) for k in node if k not in ("/P", "/Popup", "/NM", "/StructParent")})
            clone[NameObject("/P")] = self._pages[at].indirect_reference
            kept.append(self.writer._add_object(clone))
        if kept:
            self._pages[at][NameObject("/Annots")] = ArrayObject(kept)
        self._note("duplicate_page", page=index, to=at)
        return self

    @edits
    def move_page(self, page: Any, to: int) -> "PDF":
        """Move a page to position ``to``."""
        index = self._index(page)
        target = self._index(to)
        self._pages.insert(target, self._pages.pop(index))
        self._touch()
        self._note("move_page", page=index, to=target)
        return self

    @edits
    def reorder_pages(self, order: list) -> "PDF":
        """New order as a list of current page numbers, for example [2, 0, 1]."""
        indexes = [self._index(i) for i in order]
        if sorted(indexes) != list(range(len(self))):
            raise SpecError(f"order must contain every page number from 0 to {len(self) - 1} exactly once, got {list(order)}.")
        self._pages = [self._pages[i] for i in indexes]
        self._touch()
        self._note("reorder_pages", order=indexes)
        return self

    @edits
    def rotate_page(self, page: Any = 0, angle: int = 90) -> "PDF":
        """Rotate clockwise by 90, 180 or 270 degrees."""
        if int(angle) % 90:
            raise SpecError(f"angle must be a multiple of 90, got {angle}.")
        for index in self.select_pages(page):
            self._pages[index][NameObject("/Rotate")] = NumberObject((self._geometry(index).rotation + int(angle)) % 360)
            self._touch(index)
        self._note("rotate_page", page=page, angle=angle)
        return self

    @edits
    def crop_page(self, page: Any = 0, *, left=0, top=0, right=0, bottom=0) -> "PDF":
        """Hide a strip on each side. The hidden content stays in the file."""
        for index in self.select_pages(page):
            g = self._geometry(index)
            box = (length(left, g.width, "left"), length(top, g.height, "top"), g.width - length(right, g.width, "right"), g.height - length(bottom, g.height, "bottom"))
            if box[2] - box[0] < 10 or box[3] - box[1] < 10 or min(box[:2]) < 0 or box[2] > g.width or box[3] > g.height:
                raise SpecError("The crop leaves no visible page. left, top, right and bottom are the strips to remove.")
            self._pages[index][NameObject("/CropBox")] = RectangleObject(tuple(round(v, 4) for v in g.user_rect(box)))
            self._touch(index)
        self._note("crop_page", page=page)
        return self

    @edits
    def resize_page(self, page: Any = 0, size: Any = "A4", *, scale_content: bool = True) -> "PDF":
        """Change the page size; the content is scaled to fit and centred."""
        from .document import page_size

        for index in self.select_pages(page):
            g = self._geometry(index)
            width, height = page_size(size, g.width > g.height if isinstance(size, str) else False)
            turned = g.rotation in (90, 270)
            w, h = (height, width) if turned else (width, height)
            x0, y0, x1, y1 = g.crop
            s = min(w / (x1 - x0), h / (y1 - y0)) if scale_content else 1.0
            matrix = (s, 0, 0, s, (w - s * (x1 - x0)) / 2 - s * x0, (h - s * (y1 - y0)) / 2 - s * y0)
            target = self._pages[index]
            from .editor.stamp import _contents, set_contents

            parts = _contents(target)
            if parts:
                set_contents(self, target, [make_stream(self.writer, b"q\n" + matrix_bytes(matrix) + b"\n"), *parts, make_stream(self.writer, b"\nQ\n")])
            for key in ("/CropBox", "/TrimBox", "/BleedBox", "/ArtBox"):
                if key in target:
                    del target[key]
            target[NameObject("/MediaBox")] = RectangleObject((0, 0, round(w, 4), round(h, 4)))
            annots = target.get("/Annots")
            for raw in annots.get_object() if annots is not None else []:
                node = raw.get_object()
                for key in ("/Rect", "/QuadPoints"):
                    if key in node:
                        v = [float(n) for n in node[key].get_object()]
                        node[NameObject(key)] = ArrayObject(FloatObject(round(v[i] * s + matrix[4 + i % 2], 3)) for i in range(len(v)))
            self._isolated.discard(self._uid(index))
            self._touch(index)
        self._note("resize_page", page=page, size=str(size))
        return self

    @edits
    def insert_pdf(self, file, at: int | None = None, pages: Any = "all", password: str | None = None) -> "PDF":
        """Insert pages of another PDF before position ``at`` (default: at the end)."""
        data = self._file(file, "PDF file")
        if password or PdfReader(io.BytesIO(data)).is_encrypted:
            data = PDF(data, password).to_bytes(encrypt=False)
        source = PDF(data)
        wanted = source.select_pages(pages)
        at = len(self) if at is None else max(0, min(int(at) if int(at) >= 0 else len(self) + int(at), len(self)))
        self._sync()
        reader = PdfReader(io.BytesIO(data))
        self.writer.append(reader, pages=wanted, import_outline=True)
        fresh = list(self.writer.pages)[len(self._pages):]
        self.writer.reset_translation(reader)
        self._pages[at:at] = fresh
        self._touch()
        self._note("insert_pdf", at=at, pages=len(fresh))
        return self

    def append(self, file, pages: Any = "all", password: str | None = None) -> "PDF":
        """Add pages of another PDF at the end."""
        return self.insert_pdf(file, None, pages, password)

    @edits
    def overlay_pdf(self, file, page: Any = "all", source_page: int = 0, password: str | None = None, layer: str = "under") -> "PDF":
        """Use a page of another PDF as letterhead or background."""
        source = PDF(self._file(file, "PDF file"), password)
        form = page_as_form(self, source, source._index(source_page))
        self.writer.reset_translation(None)
        g0 = source._geometry(source._index(source_page))
        for index in self.select_pages(page):
            g = self._geometry(index)
            s = min(g.width / g0.width, g.height / g0.height)
            place_form(self, index, form, (s, 0, 0, s, (g.width - s * g0.width) / 2, (g.height - s * g0.height) / 2), below=layer == "under")
        self._note("overlay_pdf", page=page)
        return self

    def extract_pages(self, pages: Any) -> "PDF":
        """New PDF with the selected pages; this document is not changed."""
        writer = PdfWriter()
        writer.append(PdfReader(io.BytesIO(self.to_bytes(encrypt=False))), pages=self.select_pages(pages), import_outline=True)
        buffer = io.BytesIO()
        writer.write(buffer)
        return PDF(buffer.getvalue())

    def split(self, every: int = 1, ranges: list | None = None, output_dir: str | None = None) -> list:
        """Split into parts of ``every`` pages, or by ``ranges`` such as ["0-2", "3-5"].

        Returns PDF objects, or file paths when ``output_dir`` is given.
        """
        if ranges is None:
            if int(every) < 1:
                raise SpecError("every must be 1 or more.")
            ranges = [list(range(i, min(i + int(every), len(self)))) for i in range(0, len(self), int(every))]
        parts = [self.extract_pages(r) for r in ranges]
        if output_dir is None:
            return parts
        folder, stem = Path(output_dir), Path(self.path).stem if self.path else "part"
        folder.mkdir(parents=True, exist_ok=True)
        return [part.save(folder / f"{stem}_{i + 1:03d}.pdf") for i, part in enumerate(parts)]

    # ------------------------------------------------- document properties

    @property
    def metadata(self) -> dict:
        """Title, author, subject, keywords, creator, producer and dates."""
        info = self.writer.metadata or {}
        out = {}
        for key, value in dict(info).items():
            value = value.get_object() if isinstance(value, IndirectObject) else value
            if value is not None and str(value):
                out[re.sub(r"(?<!^)(?=[A-Z])", "_", str(key)[1:]).lower()] = str(value)
        return out

    @edits
    def set_metadata(self, title: str | None = None, author: str | None = None, subject: str | None = None, keywords: Any = None, creator: str | None = None, **custom) -> "PDF":
        """Change document properties. An empty string clears a value."""
        if isinstance(keywords, (list, tuple)):
            keywords = ", ".join(str(k) for k in keywords)
        values = {"/Title": title, "/Author": author, "/Subject": subject, "/Keywords": keywords, "/Creator": creator, **{f"/{k[:1].upper()}{k[1:]}": v for k, v in custom.items()}}
        self.writer.add_metadata({k: str(v) for k, v in values.items() if v is not None})
        root = self.writer.root_object
        dropped = "/Metadata" in root
        if dropped:  # the XMP copy would contradict the new values
            del root["/Metadata"]
            self._orphans = True
        self._changed = True
        self._note("set_metadata", fields=[k[1:].lower() for k, v in values.items() if v is not None], xmp_removed=dropped or None)
        return self

    def bookmarks(self) -> list[dict]:
        """Flat list of bookmarks with title, level and page_index."""
        numbers = {p.indirect_reference.idnum: i for i, p in enumerate(self._pages)}
        out: list[dict] = []

        def walk(items, level):
            for item in items:
                if isinstance(item, list):
                    walk(item, level + 1)
                    continue
                page = item.get("/Page")
                raw = item.raw_get("/Page") if "/Page" in item else None
                number = getattr(raw, "idnum", None) or getattr(getattr(page, "indirect_reference", None), "idnum", None)
                out.append({"title": str(item.title), "level": level, "page_index": numbers.get(number)})

        try:
            self._sync()
            walk(self.writer.outline, 0)
        except (PyPdfError, KeyError, TypeError, AttributeError, ValueError, RecursionError):
            return out
        return out

    @edits
    def set_bookmarks(self, items: list) -> "PDF":
        """Replace all bookmarks with ``[{"title": "Intro", "page": 0, "level": 0}]``."""
        clean = []
        for i, item in enumerate(items):
            if not isinstance(item, dict) or "title" not in item:
                raise SpecError(f"Bookmark {i} must be an object like {{\"title\": \"Intro\", \"page\": 0}}.")
            clean.append((str(item["title"]), self._index(item.get("page", item.get("page_index", 0)) or 0), int(item.get("level", 0))))
        self._write_bookmarks(clean)
        self._note("set_bookmarks", count=len(clean))
        return self

    def _write_bookmarks(self, items: list[tuple]) -> None:
        self._sync()
        root = self.writer.root_object
        if "/Outlines" in root:
            del root["/Outlines"]
            self._orphans = True
        parents: list = []
        for title, page, level in items:
            level = min(level, len(parents))
            parent = parents[level - 1] if level else None
            reference = self.writer.add_outline_item(title=title, page_number=page, parent=parent)
            parents[level:] = [reference]
        self._changed = True

    @edits
    def add_bookmark(self, title: str, page: Any = 0, level: int = 0) -> "PDF":
        items = [(b["title"], b["page_index"], b["level"]) for b in self.bookmarks() if b["page_index"] is not None]
        self._write_bookmarks([*items, (str(title), self._index(page), int(level))])
        self._note("add_bookmark", title=title, page=page)
        return self

    def _prune_bookmarks(self) -> None:
        items = self.bookmarks()
        if any(b["page_index"] is None for b in items):
            self._write_bookmarks([(b["title"], b["page_index"], b["level"]) for b in items if b["page_index"] is not None])

    # --------------------------------------------------------------- forms

    def form_fields(self) -> list[dict]:
        """Name, type, value and options of every form field."""
        out: dict[str, dict] = {}
        for index, _, info in notes.widgets(self):
            entry = out.setdefault(info["name"], {**info, "page_index": index})
            if info["field_type"] == "radio" and entry is not info:
                entry["options"] = sorted(set(entry.get("options", [])) | set(info.get("options", [])))
        return list(out.values())

    @edits
    def fill_form(self, values: dict, flatten: bool = False) -> "PDF":
        """Fill form fields by name; ``flatten`` turns them into page content."""
        self._sync()
        names = notes.fill(self, values)
        self._changed = True
        if flatten:
            self.flatten_form()
        self._note("fill_form", fields=names, flattened=flatten or None)
        return self

    @edits
    def flatten_form(self) -> "PDF":
        count = notes.flatten(self)
        self._note("flatten_form", fields=count)
        return self

    # ------------------------------------------------------------ security

    @edits
    def protect(self, password: str, owner_password: str | None = None, *, allow_printing: bool = True, allow_copying: bool = True,
                allow_changes: bool = True, algorithm: str = "AES-256") -> "PDF":
        """Encrypt the saved file. ``password`` is needed to open it."""
        if not password and not owner_password:
            raise SpecError("protect() needs a password.")
        algorithms = ("AES-256", "AES-128", "RC4-128")
        if algorithm not in algorithms:
            raise SpecError(f"Unknown algorithm '{algorithm}'.{suggest(algorithm, algorithms)}")
        if algorithm.startswith("AES"):
            try:
                import cryptography  # noqa: F401
            except ImportError:
                raise MissingDependencyError("AES encryption", "cryptography", "crypto") from None
        restricted = not (allow_printing and allow_copying and allow_changes)
        if restricted and not owner_password:
            raise SpecError("Restrictions need an owner_password, otherwise everyone who can open the file has full rights.")
        self._encryption = {"user": password or "", "owner": owner_password, "algorithm": algorithm, "print": allow_printing, "copy": allow_copying, "change": allow_changes}
        self._note("protect", algorithm=algorithm)
        return self

    @edits
    def unprotect(self) -> "PDF":
        """Save without a password."""
        self._encryption, self._keep_password = None, False
        self._note("unprotect")
        return self

    # --------------------------------------------------------- JSON editing

    def edit(self, instructions: Any, dry_run: bool = False) -> list[dict]:
        """Apply a list of ``{"action": ...}`` objects as one transaction.

        Everything is validated first. If any step fails, nothing is changed.
        Returns the log of applied steps; one ``undo()`` reverts the whole list.
        """
        from .validation.actions import normalise

        steps = normalise(instructions)
        if dry_run:
            return [{"step": i + 1, **step} for i, step in enumerate(steps)]
        before = len(self.log)
        self._batch(steps)
        return self.log[before:]

    @edits
    def _batch(self, steps: list[dict]) -> "PDF":
        from .validation.actions import METHODS

        for i, step in enumerate(steps):
            options = {k: v for k, v in step.items() if k != "action"}
            method = METHODS.get(step["action"], step["action"])
            try:
                getattr(self, method)(**options)
            except GlyphPressError as exc:
                raise EditError(f"Step {i} ({step['action']}) failed: {exc} No changes were kept.") from exc
        return self

    # -------------------------------------------------------------- output

    def _write(self, stream) -> None:
        self._sync()
        if self._orphans:
            _drop_unreachable(self.writer)
        self.writer.write(stream)

    def to_bytes(self, encrypt: bool = True) -> bytes:
        """The edited PDF as bytes."""
        buffer = io.BytesIO()
        self._write(buffer)
        plan = self._encryption
        if plan is None and self._keep_password:
            plan = {"user": self._password, "owner": None, "algorithm": "AES-256", "print": True, "copy": True, "change": True}
        if not encrypt or plan is None:
            return buffer.getvalue()
        from pypdf.constants import UserAccessPermissions as Rights

        writer = PdfWriter(clone_from=PdfReader(buffer))
        rights = Rights.all()
        if not plan["print"]:
            rights &= ~(Rights.PRINT | Rights.PRINT_TO_REPRESENTATION)
        if not plan["copy"]:
            rights &= ~Rights.EXTRACT
        if not plan["change"]:
            rights &= ~(Rights.MODIFY | Rights.ADD_OR_MODIFY | Rights.ASSEMBLE_DOC)
        try:
            writer.encrypt(plan["user"], plan["owner"], permissions_flag=rights, algorithm=plan["algorithm"])
        except DependencyError:
            raise MissingDependencyError("AES encryption", "cryptography", "crypto") from None
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    def save(self, path: Any = None, overwrite: bool = False) -> str:
        """Write the edited PDF. The original file is never replaced silently."""
        if path is None:
            if self.path is None:
                raise SpecError("save() needs a path because this PDF was not opened from a file.")
            source = Path(self.path)
            path = source.with_name(f"{source.stem}_edited.pdf")
        target = Path(path)
        if self.path and target.exists() and target.resolve() == Path(self.path).resolve() and not overwrite:
            raise EditError(f"'{target}' is the original file. Save to another name, or pass overwrite=True to replace it.")
        data = self.to_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".part")
        temporary.write_bytes(data)
        os.replace(temporary, target)
        return str(target)

    # ---------------------------------------------- rendering and OCR

    def render_page(self, page: Any = 0, dpi: int = 100, path: Any = None):
        """Render one page to a PIL image (needs the optional 'render' extra)."""
        from .backends.pdfium import render

        image = render(self.to_bytes(encrypt=False), [self._index(page)], dpi)[0]
        if path is not None:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            image.save(path)
        return image

    def render_pages(self, pages: Any, output_dir: str = "previews", dpi: int = 100, max_pages: int = 20) -> list[str]:
        """Render selected pages to PNG files. Refuses large jobs by default."""
        from .backends.pdfium import render

        indexes = self.select_pages(pages)
        if len(indexes) > max_pages:
            raise SpecError(f"This would render {len(indexes)} pages. Select fewer pages or raise max_pages (now {max_pages}).")
        folder = Path(output_dir)
        folder.mkdir(parents=True, exist_ok=True)
        out = []
        for index, image in zip(indexes, render(self.to_bytes(encrypt=False), indexes, dpi)):
            target = folder / f"page_{index:03d}.png"
            image.save(target)
            out.append(str(target))
        return out

    def scanned_pages(self) -> list[int]:
        """Indexes of pages that are images without a text layer."""
        return [i for i in range(len(self)) if self.model(i).kind == "scanned"]

    def ocr_page(self, page: Any = 0, *, engine: str = "auto", language: str = "eng", dpi: int = 200, force: bool = False) -> dict:
        """Read a scanned page with a local OCR engine. The PDF is not changed."""
        from .ocr import read_page

        index = self._index(page)
        model = self.model(index)
        if model.kind == "text" and not force:
            raise UnsupportedError(f"Page {index} already has extractable text; use pdf.text({index}). Pass force=True to run OCR anyway.")
        return read_page(self, index, engine, language, dpi)

    @edits
    def add_ocr_layer(self, pages: Any = None, *, engine: str = "auto", language: str = "eng", dpi: int = 200, results: list | None = None) -> "PDF":
        """Make scanned pages searchable with invisible text."""
        from .ocr import paint_layer

        indexes = self.scanned_pages() if pages is None else self.select_pages(pages)
        if results is None:
            results = [self.ocr_page(i, engine=engine, language=language, dpi=dpi, force=True) for i in indexes]
        for result in results:
            paint_layer(self, result)
        self._note("add_ocr_layer", pages=[r["page_index"] for r in results])
        return self


class _Match:
    """One search hit and the glyphs behind it."""

    def __init__(self, index, element, glyphs, text, context):
        self.index, self.element, self.glyphs, self.text, self.context = index, element, glyphs, text, context
        rows: dict[int, list] = {}
        for glyph, _, line in glyphs:
            rows.setdefault(line, []).append(glyph.bbox)
        self.boxes = [union(b) for b in rows.values()]
        self.bbox = union(self.boxes)

    def public(self) -> dict:
        return {"page_index": self.index, "element": self.element.id, "text": self.text, "bbox": rounded(self.bbox), "boxes": [rounded(b) for b in self.boxes], "context": self.context.strip()}


class Page:
    """One page of a PDF. Every editing method of PDF works here without ``page``."""

    def __init__(self, pdf: PDF, uid: int):
        self.pdf, self._uid = pdf, uid

    @property
    def index(self) -> int:
        """Current 0-based position; follows the page when pages move."""
        for i in range(len(self.pdf)):
            if self.pdf._uid(i) == self._uid:
                return i
        raise ElementNotFoundError("This page is no longer part of the document.")

    @property
    def width(self) -> float:
        return self.pdf._geometry(self.index).width

    @property
    def height(self) -> float:
        return self.pdf._geometry(self.index).height

    @property
    def rotation(self) -> int:
        return self.pdf._geometry(self.index).rotation

    @property
    def kind(self) -> str:
        """text, scanned, scanned_with_text_layer, image_only, graphics_only or empty."""
        return self.pdf.model(self.index).kind

    @property
    def elements(self) -> list:
        return self.pdf.model(self.index).elements

    @property
    def is_empty(self) -> bool:
        return self.kind == "empty"

    def text(self) -> str:
        return self.pdf.text(self.index)

    def to_json(self, detail: str = "compact") -> dict:
        return self.pdf.to_json(detail, self.index)["pages"][0]

    def render(self, dpi: int = 100, path=None):
        return self.pdf.render_page(self.index, dpi, path)

    def region(self, bbox) -> str:
        """Which ninth of the page a box is in, such as 'top_right'."""
        return region_name(self.width, self.height, bbox)

    def __repr__(self) -> str:
        return f"<Page {self.index} {self.width:.0f}x{self.height:.0f}>"


def _page_method(name: str, keyword: str):
    source = getattr(PDF, name)

    @functools.wraps(source)
    def method(self, *args, **kwargs):
        result = getattr(self.pdf, name)(*args, **{keyword: self.index, **kwargs})
        return self if result is self.pdf else result

    return method


for _name in ("add_text", "add_paragraph", "add_heading", "add_text_box", "add_label", "add_image", "add_logo", "add_signature", "place", "add_shape", "add_line",
              "add_rectangle", "add_circle", "add_divider", "add_border", "add_panel", "highlight", "underline", "strike", "add_link", "add_note",
              "replace_text", "redact", "find_empty_spaces"):
    setattr(Page, _name, _page_method(_name, "page"))
for _name in ("add_watermark", "add_page_numbers", "add_header", "add_footer", "search", "find_issues", "extract_images"):
    setattr(Page, _name, _page_method(_name, "pages"))
for _name, _target in (("rotate", "rotate_page"), ("crop", "crop_page"), ("resize", "resize_page"), ("delete", "delete_page"), ("duplicate", "duplicate_page")):
    def _bound(self, *args, _target=_target, **kwargs):
        getattr(self.pdf, _target)(self.index, *args, **kwargs)
        return self

    _bound.__name__, _bound.__doc__ = _name, getattr(PDF, _target).__doc__
    setattr(Page, _name, _bound)


# ---------------------------------------------------------------- helpers

_FOLDS = str.maketrans({"\u00a0": " ", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u2011": "-"})


def _fold(text: str, case: bool) -> str:
    text = text.translate(_FOLDS)
    return text if case else "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


def _crop(crop) -> tuple:
    """[left, top, right, bottom] shares of the image to cut away."""
    if crop is None:
        return (0.0, 0.0, 0.0, 0.0)
    if not isinstance(crop, (list, tuple)) or len(crop) != 4:
        raise SpecError("crop must be [left, top, right, bottom], each the share of the image to cut away, such as [0.1, 0, 0.1, 0].")
    values = tuple(length(v, 1.0, "crop") if isinstance(v, str) else float(v) for v in crop)
    if min(values) < 0 or values[0] + values[2] >= 0.98 or values[1] + values[3] >= 0.98:
        raise SpecError("crop values must be between 0 and 1 and leave some of the image visible.")
    return values


def _similar_font(font) -> tuple:
    """Closest available family for a font found in the document."""
    clean = re.sub(r"\+\d+$", "", font.name)
    for family, styles in FAMILIES.items():
        if clean in styles:
            position = styles.index(clean)
            return family, position in (1, 3), position in (2, 3)
    lowered = clean.lower()
    flags = int(font.descriptor.get("/Flags", 0) or 0)
    if "mono" in lowered or "courier" in lowered or "consol" in lowered or flags & 1:
        family = "Courier" if "courier" in lowered else "JetBrains Mono"
    elif "times" in lowered:
        family = "Times"
    elif any(k in lowered for k in ("serif", "georgia", "garamond", "roman", "cambria", "minion", "book", "cmr", "palatino")) and "sans" not in lowered or flags & 2 and "sans" not in lowered:
        family = "Source Serif 4"
    elif "helvetica" in lowered or "arial" in lowered:
        family = "Helvetica"
    else:
        family = "Inter"
    return family, font.bold, font.italic


def _drop_unreachable(writer) -> None:
    """Remove objects nothing refers to, so deleted content really is gone."""
    reached: set[int] = set()
    roots = [writer.root_object, *(getattr(writer, name, None) for name in ("_info_obj", "_ID", "_encrypt_entry"))]
    if not hasattr(writer, "_info_obj"):  # older pypdf keeps the reference here
        roots.append(getattr(writer, "_info", None))
    root_reference = getattr(writer.root_object, "indirect_reference", None)
    if root_reference is not None:
        reached.add(root_reference.idnum)
    stack = [r for r in roots if r is not None]
    while stack:
        item = stack.pop()
        if isinstance(item, IndirectObject):
            if item.idnum in reached:
                continue
            reached.add(item.idnum)
            item = item.get_object()
        if isinstance(item, dict):
            stack.extend(dict.values(item))
        elif isinstance(item, list):
            stack.extend(list.__iter__(item))
    for i, obj in enumerate(writer._objects):
        if obj is not None and i + 1 not in reached:
            writer._objects[i] = None


__all__ = ["PDF", "Page", "TextStringObject", "area", "draw_forms", "mul", "paint"]
