"""The document generation API.

A :class:`Document` is a list of plain blocks plus a few settings. Method calls
and JSON specifications produce exactly the same blocks, so everything that can
be written in Python can be written in JSON and the other way round.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .errors import MissingDependencyError, SpecError, suggest
from .themes import get_theme
from .utils import hex_color, length, read_bytes
from .validation import BLOCK_ALIASES, BLOCKS, check

PAGE_SIZES = {
    "A3": (841.89, 1190.55), "A4": (595.28, 841.89), "A5": (419.53, 595.28), "LETTER": (612.0, 792.0),
    "LEGAL": (612.0, 1008.0), "TABLOID": (792.0, 1224.0), "SLIDE": (595.28, 1058.27),
}
_SETTINGS = ("title", "template", "theme", "author", "subject", "keywords", "page_size", "landscape", "margins", "fonts",
             "colors", "font_size", "spacing", "header", "footer", "watermark", "background", "language", "shaping")


def page_size(value, landscape: bool = False) -> tuple:
    if isinstance(value, (tuple, list)):
        if len(value) != 2:
            raise SpecError("page_size must be a name such as 'A4' or [width, height].")
        size = (length(value[0]), length(value[1]))
        if min(size) < 72:
            raise SpecError("page_size is too small: both sides must be at least 72 points (1 inch).")
    else:
        key = str(value).upper()
        if key not in PAGE_SIZES:
            raise SpecError(f"Unknown page_size '{value}'.{suggest(key, PAGE_SIZES)} Or pass [width, height].")
        size = PAGE_SIZES[key]
    return (max(size), min(size)) if landscape else size


class Document:
    """Create a PDF from simple building blocks.

    >>> doc = Document(title="Report", template="executive", theme="midnight")
    >>> doc.add_heading("Results").add_paragraph("Revenue grew **18%**.")
    >>> doc.save("report.pdf")

    Every ``add_*`` method returns the document, so calls can be chained.
    """

    def __init__(self, title: str = "", template: str = "modern", theme: Any = None, *, author: str = "", subject: str = "",
                 keywords: Any = "", page_size: Any = None, landscape: bool | None = None, margins: Any = None,
                 fonts: dict | None = None, colors: dict | None = None, font_size: float | None = None, spacing: float = 1.0,
                 header: Any = True, footer: Any = True, watermark: str | None = None, background: Any = None,
                 language: str = "en", shaping: bool = False):
        from .templates import get_template

        self.title, self.author, self.subject = str(title or ""), str(author or ""), str(subject or "")
        self.keywords = ", ".join(keywords) if isinstance(keywords, (list, tuple)) else str(keywords or "")
        self._template = get_template(template)
        self.template = self._template.name
        self._theme = get_theme(theme or self._template.theme).customise(colors)
        self.theme, self.colors = theme, colors
        self.page_size, self.landscape = page_size, landscape
        self.margins, self.fonts = margins, fonts
        self.font_size, self.spacing = font_size, float(spacing)
        if not 0.3 <= self.spacing <= 3:
            raise SpecError("spacing is a multiplier and must be between 0.3 and 3 (1 is normal).")
        self.header, self.footer = header, footer
        self.watermark = watermark
        self.background = background  # a colour or an image file, painted on every page
        self._paper = self._parse_background(background)
        self.language, self.shaping = language, bool(shaping)
        if self.shaping:
            try:
                import uharfbuzz  # noqa: F401
            except ImportError:
                raise MissingDependencyError("Shaping complex scripts", "uharfbuzz", "shaping") from None
        self.blocks: list[dict] = []
        self.pages_rendered: int | None = None  # set by save() and to_bytes()
        self.warnings: list[str] = []  # set by save() and to_bytes()
        self._geometry()  # validate page size, margins and fonts early

    # ------------------------------------------------------------- settings

    @staticmethod
    def _parse_background(value) -> tuple:
        """(colour or None, image source or None)."""
        if not value:
            return None, None
        if isinstance(value, bytes) or hasattr(value, "read") or hasattr(value, "save") or isinstance(value, os.PathLike) or "." in str(value):
            read_bytes(value, "Background image")
            return None, value
        return hex_color(value), None

    def _geometry(self) -> tuple:
        """(page width, page height, (left, right, top, bottom))."""
        t = self._template
        flip = t.landscape if self.landscape is None else self.landscape
        width, height = page_size(self.page_size or t.page_size, flip)
        margins = list(t.margins)
        if isinstance(self.margins, dict):
            for key, value in self.margins.items():
                if key not in ("left", "right", "top", "bottom"):
                    raise SpecError(f"Unknown margin '{key}'.{suggest(key, ('left', 'right', 'top', 'bottom'))}")
                margins[("left", "right", "top", "bottom").index(key)] = length(value)
        elif self.margins is not None:
            margins = [length(self.margins)] * 4
        if width - margins[0] - margins[1] < 100 or height - margins[2] - margins[3] < 120:
            raise SpecError("The margins leave too little room for content. Use smaller margins or a larger page.")
        if self.fonts:
            from .typography.fonts import family_name

            for role, family in self.fonts.items():
                if role not in ("body", "heading", "display", "label", "mono"):
                    raise SpecError(f"Unknown font role '{role}'.{suggest(role, ('body', 'heading', 'display', 'label', 'mono'))}")
                family_name(family)
        return width, height, tuple(margins)

    def set_header(self, left: str = "", center: str = "", right: str = "") -> "Document":
        """Custom header. Tokens: {page} {total} {title} {section} {date} {author}."""
        self.header = {"left": left, "center": center, "right": right}
        return self

    def set_footer(self, left: str = "", center: str = "", right: str = "") -> "Document":
        """Custom footer. Tokens: {page} {total} {title} {section} {date} {author}."""
        self.footer = {"left": left, "center": center, "right": right}
        return self

    def set_watermark(self, text: str | None) -> "Document":
        self.watermark = text
        return self

    # --------------------------------------------------------------- blocks

    def add(self, type: str, **options) -> "Document":
        """Add any block by name, for example ``doc.add("heading", text="Hi")``."""
        self.blocks.append(self.check_block({"type": type, **options}, f"block {len(self.blocks)}"))
        return self

    @staticmethod
    def check_block(block: Any, where: str = "block") -> dict:
        if isinstance(block, str):
            block = {"type": "paragraph", "text": block}
        if not isinstance(block, dict) or "type" not in block:
            raise SpecError(f"{where}: every block needs a \"type\", for example {{\"type\": \"paragraph\", \"text\": \"Hello\"}}.")
        options = dict(block)
        raw = str(options.pop("type"))
        kind = BLOCK_ALIASES.get(raw, raw)
        if raw == "numbered_list":
            kind, options["ordered"] = "list", True
        if kind not in BLOCKS:
            raise SpecError(f"{where}: unknown block type '{raw}'.{suggest(raw, BLOCKS)}")
        if kind == "paragraph" and "runs" in options:
            options["text"] = options.pop("runs")
        clean = check(f"{where} ({kind})", BLOCKS[kind][1], options)
        if kind == "heading" and not 1 <= clean.get("level", 1) <= 4:
            raise SpecError(f"{where} (heading): level must be 1, 2, 3 or 4.")
        for key in ("blocks",):
            if key in clean:
                clean[key] = [Document.check_block(b, f"{where}.{key}[{i}]") for i, b in enumerate(clean[key])]
        if kind == "columns":
            clean["columns"] = [
                [Document.check_block(b, f"{where}.columns[{i}]") for b in (column if isinstance(column, (list, tuple)) else [column])]
                for i, column in enumerate(clean["columns"])
            ]
        return {"type": kind, **clean}

    def add_cover(self, title: str | None = None, subtitle: str | None = None, author: str | None = None, date: str | None = None, image=None, label: str | None = None):
        """Full-page cover. ``title`` and ``author`` default to the document's."""
        return self.add("cover", title=title, subtitle=subtitle, author=author, date=date, image=image, label=label)

    def add_toc(self, title: str = "Contents", depth: int = 2):
        return self.add("toc", title=title, depth=depth)

    def add_section(self, title: str, subtitle: str | None = None, number: str | None = None):
        return self.add("section", title=title, subtitle=subtitle, number=number)

    def add_heading(self, text, level: int = 1, **options):
        return self.add("heading", text=text, level=level, **options)

    def add_subtitle(self, text):
        return self.add("subtitle", text=text)

    def add_paragraph(self, text, **options):
        """Body text. Supports ``**bold**``, ``*italic*``, `` `code` `` and links."""
        return self.add("paragraph", text=text, **options)

    def add_rich_text(self, runs: list, **options):
        """Paragraph from runs: ``[{"text": "Hi", "bold": True, "color": "#c00"}]``."""
        return self.add("paragraph", text=runs, **options)

    def add_caption(self, text, align: str | None = None):
        return self.add("caption", text=text, align=align)

    def add_footnote(self, text: str):
        """Footnote for the paragraph added just before."""
        return self.add("footnote", text=text)

    def add_quote(self, text, author: str | None = None):
        return self.add("quote", text=text, author=author)

    def add_list(self, items: list, ordered: bool = False):
        return self.add("list", items=items, ordered=ordered)

    def add_numbered_list(self, items: list):
        return self.add("list", items=items, ordered=True)

    def add_code(self, text: str, title: str | None = None, line_numbers: bool = False, language: str | None = None):
        return self.add("code", text=text, title=title, line_numbers=line_numbers, language=language)

    def add_callout(self, text, title: str | None = None, kind: str = "info", icon: str | None = None):
        return self.add("callout", text=text, title=title, kind=kind, icon=icon)

    def add_stat(self, label: str, value, change: str | None = None, **options):
        """KPI card. Several calls in a row share one row of cards."""
        return self.add("stat", label=label, value=value, change=change, **options)

    def add_stats(self, items: list, columns: int | None = None):
        """KPI cards from ``[{"label": "Revenue", "value": "12.5L", "change": "+8%"}]``."""
        return self.add("stats", items=items, columns=columns)

    def add_table(self, headers: list | None = None, rows: list | None = None, **options):
        return self.add("table", headers=headers, rows=rows, **options)

    def add_bar_chart(self, data=None, title: str | None = None, **options):
        """``data`` is ``{"Q1": 10, "Q2": 14}`` or use ``labels=`` with ``values=`` or ``series=``."""
        return self.add("bar_chart", data=data, title=title, **options)

    def add_line_chart(self, data=None, title: str | None = None, **options):
        return self.add("line_chart", data=data, title=title, **options)

    def add_pie_chart(self, data=None, title: str | None = None, **options):
        return self.add("pie_chart", data=data, title=title, **options)

    def add_donut_chart(self, data=None, title: str | None = None, **options):
        return self.add("donut_chart", data=data, title=title, **options)

    def add_comparison_chart(self, labels: list, left: list, right: list, **options):
        return self.add("comparison_chart", labels=labels, left=left, right=right, **options)

    def add_progress(self, label: str, value: float, **options):
        return self.add("progress", label=label, value=value, **options)

    def add_timeline(self, items: list, **options):
        """Events from ``[{"date": "2024", "title": "Launch", "text": "..."}]``."""
        return self.add("timeline", items=items, **options)

    def add_image(self, file, width=None, height=None, caption: str | None = None, **options):
        return self.add("image", file=file, width=width, height=height, caption=caption, **options)

    def add_svg(self, markup: str, width=None, height=None, **options):
        return self.add("svg", markup=markup, width=width, height=height, **options)

    def add_icon(self, name: str, text=None, **options):
        return self.add("icon", name=name, text=text, **options)

    def add_shape(self, kind: str, width=None, height=None, **options):
        return self.add("shape", kind=kind, width=width, height=height, **options)

    def add_divider(self, style: str = "line", **options):
        return self.add("divider", style=style, **options)

    def add_card(self, title: str | None = None, text=None, **options):
        return self.add("card", title=title, text=text, **options)

    def add_columns(self, columns: list, widths: list | None = None, gap: float = 18):
        return self.add("columns", columns=columns, widths=widths, gap=gap)

    def add_sidebar(self, blocks: list):
        return self.add("sidebar", blocks=blocks)

    def add_spacer(self, height=12):
        return self.add("spacer", height=height)

    def add_page_break(self):
        return self.add("page_break")

    def add_appendix(self, title: str):
        return self.add("appendix", title=title)

    def add_references(self, items: list, title: str = "References"):
        return self.add("references", items=items, title=title)

    def add_pdf_pages(self, file, pages="all", password: str | None = None):
        """Insert pages of an existing PDF (0-based indexes, or 'all')."""
        return self.add("pdf_pages", file=file, pages=pages, password=password)

    def add_invoice(self, number: str, items: list, **options):
        return self.add("invoice", number=number, items=items, **options)

    def add_signatures(self, items: list):
        return self.add("signatures", items=items)

    def add_profile(self, name: str, role: str | None = None, contact: list | None = None, summary=None, photo=None):
        return self.add("profile", name=name, role=role, contact=contact, summary=summary, photo=photo)

    def add_experience(self, role: str, company: str | None = None, period: str | None = None, points: list | None = None, **options):
        return self.add("experience", role=role, company=company, period=period, points=points, **options)

    add_education = add_experience

    def add_skills(self, items, title: str | None = None):
        return self.add("skills", items=items, title=title)

    # ----------------------------------------------------------------- JSON

    @classmethod
    def from_json(cls, spec: Any) -> "Document":
        """Build a document from a dict, a JSON string or a path to a .json file."""
        if isinstance(spec, (str, os.PathLike)):
            text = str(spec)
            if not text.lstrip().startswith("{"):
                path = Path(text)
                if not path.is_file():
                    raise SpecError(f"JSON file not found: '{path}'. Pass a dict, a JSON string or an existing path.")
                text = path.read_text("utf-8")
            try:
                spec = json.loads(text)
            except json.JSONDecodeError as exc:
                raise SpecError(f"The specification is not valid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}.") from None
        if not isinstance(spec, dict):
            raise SpecError("The specification must be an object with a \"blocks\" list.")
        settings = {k: v for k, v in spec.items() if k != "blocks"}
        for key in settings:
            if key not in _SETTINGS:
                raise SpecError(f"Unknown document setting '{key}'.{suggest(key, [*_SETTINGS, 'blocks'])}")
        blocks = spec.get("blocks", [])
        if not isinstance(blocks, list):
            raise SpecError("\"blocks\" must be a list of objects.")
        doc = cls(**settings)
        doc.blocks = [cls.check_block(b, f"blocks[{i}]") for i, b in enumerate(blocks)]
        return doc

    def to_json(self) -> dict:
        """The document as a JSON-ready specification (see :meth:`from_json`)."""
        defaults = {"header": True, "footer": True, "spacing": 1.0, "language": "en"}
        settings = {k: getattr(self, k) for k in _SETTINGS}
        spec = {k: v for k, v in settings.items() if v not in (None, "", False) and defaults.get(k) != v or (k in ("header", "footer") and v is False)}
        spec["blocks"] = [dict(b) for b in self.blocks]
        return spec

    # --------------------------------------------------------------- output

    def to_bytes(self) -> bytes:
        """Render the document and return the PDF bytes."""
        from .renderer import render

        return render(self)

    def save(self, path) -> str:
        """Render the document to ``path`` and return the path."""
        data = self.to_bytes()
        target = Path(path)
        if target.parent and not target.parent.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return str(target)

    def to_pdf(self):
        """Render and open the result for editing without touching the disk."""
        from .pdf import PDF

        return PDF.open(self.to_bytes())

    def __repr__(self) -> str:
        return f"<Document '{self.title}' template={self.template} blocks={len(self.blocks)}>"
