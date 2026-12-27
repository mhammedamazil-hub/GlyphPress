"""Turns a Document into a PDF with ReportLab.

The story is rebuilt and laid out until page numbers settle, which gives a
correct table of contents and "page X of Y" without special cases.
"""

from __future__ import annotations

import datetime
import io
from dataclasses import dataclass, field

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import ActionFlowable, BaseDocTemplate, CondPageBreak, NextPageTemplate, PageBreak, PageTemplate, Paragraph
from reportlab.platypus.doctemplate import LayoutError

from ..errors import GlyphPressError
from ..typography import _set_fill, binary_streams, markup
from ..typography.fonts import ensure, font_name, missing_characters
from .flow import Marker, NoteFrame, draw_notes, min_height

_ALIGN = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}
MAX_PASSES = 6


@dataclass
class State:
    """Facts carried from one layout pass to the next."""

    toc: list = field(default_factory=list)
    total: int = 0


@dataclass
class PageInfo:
    number: int
    total: int
    section: str
    kind: str


class Context:
    """What components and templates need to know while building the story."""

    def __init__(self, doc, state: State):
        self.doc, self.state = doc, state
        self.t, self.theme = doc._template, doc._theme
        self.page_width, self.page_height, self.margins = doc._geometry()
        left, right, _, _ = self.margins
        self.frame_width = self.page_width - left - right
        columns = self.t.columns
        self.width = (self.frame_width - self.t.gutter * (columns - 1)) / columns
        self.size = float(doc.font_size or self.t.size)
        self.k = self.size / self.t.size  # scale applied to every type size
        self.sp = doc.spacing
        fonts = doc.fonts or {}
        self.body = fonts.get("body", self.t.body_font)
        self.heading = fonts.get("heading", fonts.get("display", self.t.heading_font))
        self.display = fonts.get("display", fonts.get("heading", self.t.display_font))
        self.label = fonts.get("label", fonts.get("body", self.t.label_font))
        self.mono = fonts.get("mono", self.t.mono_font)
        self.counts: dict[str, int] = {}
        self.numbers = [0, 0, 0, 0]
        self.key = 0
        self.imports: list = []
        self.sidebars: list = []
        self.depth = 0
        self.after_heading = 0  # level of the heading just above, 0 for none
        self.date = datetime.date.today().strftime("%d %B %Y").lstrip("0")

    @property
    def frame_height(self) -> float:
        """Usable height of a page."""
        return self.page_height - self.margins[2] - self.margins[3]

    def count(self, name: str) -> int:
        self.counts[name] = self.counts.get(name, 0) + 1
        return self.counts[name]

    def para(self, text, family=None, size=None, color=None, *, bold=False, italic=False, align="left", leading=None, before=0.0, after=0.0, left=0.0, right=0.0, first=0.0, link=None) -> Paragraph:
        """A paragraph with font fallback and light Markdown."""
        family = family or self.body
        size = float(size or self.size)
        color = self.theme.color(color, self.theme.text)
        accent = self.theme.accent if self.theme.dark else self.theme.secondary
        xml = markup.to_xml(text, family, bold=bold, italic=italic, mono=self.mono, size=size, link_color=link or accent)
        style = ParagraphStyle(
            "gp", fontName=font_name(family, bold, italic), fontSize=size, leading=size * (leading or self.t.leading),
            textColor=color, alignment=_ALIGN[align], spaceBefore=before, spaceAfter=after, leftIndent=left, rightIndent=right,
            firstLineIndent=first, splitLongWords=1, allowWidows=0, allowOrphans=0, underlineWidth=0.6, strikeWidth=0.7,
            shaping=1 if self.doc.shaping else 0)
        return Paragraph(xml, style)

    def build(self, blocks, width=None) -> list:
        """Build nested blocks (cards, columns, sidebars) for a given width."""
        from ..components import build_blocks

        saved, self.width = self.width, width or self.width
        self.depth += 1
        try:
            return build_blocks(self, blocks)
        finally:
            self.width = saved
            self.depth -= 1

    def number_heading(self, level: int) -> str:
        self.numbers[level - 1] += 1
        for i in range(level, 4):
            self.numbers[i] = 0
        return ".".join(str(n) for n in self.numbers[:level] if n)

    def next_key(self) -> str:
        self.key += 1
        return f"gp-{self.key}"

    def entry(self, level: int, text: str) -> tuple:
        return (level, text, self.next_key())

    def tokens(self, page: PageInfo) -> dict:
        return {"page": page.number, "total": page.total, "title": self.doc.title, "section": page.section, "date": self.date, "author": self.doc.author}


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def fill_tokens(text: str, tokens: dict) -> str:
    try:
        return str(text).format_map(_SafeDict(tokens))
    except (ValueError, IndexError, AttributeError):
        return str(text)


class SoftBreak(ActionFlowable):
    """A page break that never leaves a blank page behind."""

    def __init__(self):
        super().__init__(("gp_soft_break",))


class _Template(BaseDocTemplate):
    def __init__(self, buffer, ctx: Context, **kw):
        self.gp_ctx = ctx
        self.gp_section = ""
        self.gp_first: dict[int, str] = {}  # first section that starts on a page
        self.gp_toc: list = []
        super().__init__(buffer, **kw)

    def handle_gp_soft_break(self):
        if self._curPageFlowableCount:
            self.handle_pageBreak()

    def afterFlowable(self, flowable):
        entry = getattr(flowable, "entry", None)
        if not entry:
            return
        level, text, key = entry
        self.gp_toc.append((level, text, self.page, key))
        self.canv.bookmarkPage(key, fit="XYZ", left=0, top=min(self.gp_ctx.page_height, getattr(self.frame, "_y", 0) + 60))
        outline = min(level, self._gp_outline + 1)
        self.canv.addOutlineEntry(text, key, outline, closed=outline > 0)
        self._gp_outline = outline
        if level == 0:
            self.gp_section = text
            self.gp_first.setdefault(self.page, text)

    _gp_outline = -1


class Engine:
    def __init__(self, document):
        self.doc = document
        self._backdrop = None

    # ------------------------------------------------------------- passes

    def render(self) -> bytes:
        missing_characters.clear()
        state = State()
        wants_toc = any(b["type"] == "toc" for b in self.doc.blocks)
        for _ in range(MAX_PASSES):
            with binary_streams():
                data, new = self._pass(state)
            if (new.toc == state.toc or not wants_toc) and (new.total == state.total or not self._uses_total()):
                break
            state = new
        self.doc.pages_rendered = new.total
        self.doc.warnings = [f"No available font can draw: {' '.join(sorted(missing_characters))}. Register one with glyphpress.register_font(..., fallback=True)."] if missing_characters else []
        if self.ctx.imports:
            from .imports import splice_pages

            data = splice_pages(data, self.ctx.imports)
        return data

    def _uses_total(self) -> bool:
        parts = [v for s in (self.doc.header, self.doc.footer) if isinstance(s, dict) for v in s.values()]
        return self.doc._template.uses_total or any("{total}" in str(p) for p in parts)

    def _pass(self, state: State):
        doc = self.doc
        ctx = self.ctx = Context(doc, state)
        groups = self._groups(ctx)
        buffer = io.BytesIO()
        ensure("Inter-Regular")
        build = _Template(
            buffer, ctx, pagesize=(ctx.page_width, ctx.page_height), title=doc.title or "Untitled", author=doc.author or None,
            subject=doc.subject or None, keywords=doc.keywords or None, creator="GlyphPress", producer="GlyphPress",
            lang=doc.language, initialFontName=font_name(ctx.body), initialFontSize=ctx.size, displayDocTitle=1, pageCompression=1, allowSplitting=1)
        templates, story = [], []
        for index, (template, flowables) in enumerate(groups):
            if template.id not in {t.id for t in templates}:
                templates.append(template)
            if index:
                story += [NextPageTemplate(template.id), PageBreak()]
            follow = getattr(template, "gp_follow", None)
            if follow and follow not in {t.id for t in templates}:
                templates.append(self._body_template(ctx))
            story += flowables
        first = groups[0][0].id
        templates.sort(key=lambda t: t.id != first)
        build.addPageTemplates(templates)
        try:
            build.build(story)
        except LayoutError as exc:
            raise GlyphPressError(
                "A block does not fit on the page. Reduce its height or use a larger page. "
                f"Details: {str(exc)[:300]}") from exc
        return buffer.getvalue(), State(build.gp_toc, build.page)

    # -------------------------------------------------------------- pages

    def _info(self, build, ctx, kind) -> PageInfo:
        return PageInfo(build.page, ctx.state.total or build.page, build.gp_first.get(build.page, build.gp_section), kind)

    def _finish(self, canvas, build, ctx, kind) -> None:
        for frame in build.pageTemplate.frames:
            draw_notes(canvas, frame, ctx.theme.border)
        if kind == "body":
            ctx.t.chrome(canvas, ctx, self._info(build, ctx, kind))
        if ctx.doc.watermark and kind != "imported":
            self._watermark(canvas, ctx)

    @staticmethod
    def _watermark(canvas, ctx) -> None:
        import math

        from ..typography.fonts import draw_text, text_width

        text, name = str(ctx.doc.watermark), font_name(ctx.heading, True)
        w, h = ctx.page_width, ctx.page_height
        angle = math.atan2(h, w)
        size = min(120.0, 0.72 * math.hypot(w, h) / max(text_width(text, name, 1), 0.1))
        canvas.saveState()
        canvas.translate(w / 2, h / 2)
        canvas.rotate(math.degrees(angle))
        canvas.setFillAlpha(0.10 if not ctx.theme.dark else 0.14)
        draw_text(canvas, 0, -size * 0.35, text, name, size, ctx.theme.text, "center")
        canvas.restoreState()

    def _paint_paper(self, canvas, ctx) -> None:
        color, image = ctx.doc._paper
        color = color or ctx.theme.background
        if color.lower() != "#ffffff":
            _set_fill(canvas, color)
            canvas.rect(0, 0, ctx.page_width, ctx.page_height, stroke=0, fill=1)
        if image is not None:
            if self._backdrop is None:
                from ..components.media import Picture

                self._backdrop = Picture(image)
            self._backdrop.draw(canvas, 0, 0, ctx.page_width, ctx.page_height, "cover")

    def _frames(self, ctx, drop: float = 0.0) -> list:
        left, right, top, bottom = ctx.margins
        height = ctx.page_height - top - bottom - drop
        n, gutter = ctx.t.columns, ctx.t.gutter
        width = (ctx.frame_width - gutter * (n - 1)) / n
        return [NoteFrame(left + i * (width + gutter), bottom, width, height, 0, 0, 0, 0, id=f"col{i}") for i in range(n)]

    def _body_template(self, ctx) -> PageTemplate:
        def begin(canvas, build):
            canvas.saveState()
            self._paint_paper(canvas, ctx)
            ctx.t.background(canvas, ctx, self._info(build, ctx, "body"))
            canvas.restoreState()

        def end(canvas, build):
            canvas.saveState()
            self._finish(canvas, build, ctx, "body")
            canvas.restoreState()

        return PageTemplate("body", self._frames(ctx), onPage=begin, onPageEnd=end)

    def _opener_template(self, ctx, block, entry) -> PageTemplate:
        """A page whose heading spans all columns (magazine, portfolio)."""
        drop = min(ctx.t.opener_height(ctx, block), ctx.frame_height * 0.7)

        def begin(canvas, build):
            canvas.saveState()
            self._paint_paper(canvas, ctx)
            ctx.t.background(canvas, ctx, self._info(build, ctx, "opener"))
            ctx.t.opener(canvas, ctx, block)
            canvas.restoreState()

        def end(canvas, build):
            canvas.saveState()
            self._finish(canvas, build, ctx, "body")
            canvas.restoreState()

        template = PageTemplate(f"opener-{entry[2]}", self._frames(ctx, drop), onPage=begin, onPageEnd=end, autoNextPageTemplate="body")
        template.gp_follow = "body"
        return template

    def _full_template(self, ctx, name, draw, size=None) -> PageTemplate:
        def begin(canvas, build):
            canvas.saveState()
            if name != "imported":
                self._paint_paper(canvas, ctx)
            draw(canvas)
            canvas.restoreState()

        def end(canvas, build):
            canvas.saveState()
            self._finish(canvas, build, ctx, name)
            canvas.restoreState()

        width, height = size or (ctx.page_width, ctx.page_height)
        frame = NoteFrame(0, 0, width, height, 0, 0, 0, 0, id="full")
        return PageTemplate(f"{name}-{ctx.next_key()}", [frame], onPage=begin, onPageEnd=end, pagesize=(width, height))

    # -------------------------------------------------------------- story

    def _groups(self, ctx) -> list:
        """Split the blocks into runs that share a page template."""
        from ..components import build_blocks

        groups: list = []
        pending: list = []

        def flush():
            if pending:
                flowables = arrange(ctx, build_blocks(ctx, pending))
                while flowables and isinstance(flowables[-1], SoftBreak):
                    flowables.pop()  # the next page starts anyway
                if not flowables:
                    pass
                elif groups and groups[-1][0].id.startswith("opener") and not groups[-1][1][1:]:
                    groups[-1][1].extend(flowables)
                else:
                    groups.append((self._body_template(ctx), flowables))
                pending.clear()

        for block in self.doc.blocks:
            kind = block["type"]
            if kind == "cover":
                flush()
                data = {"title": self.doc.title, "author": self.doc.author, "date": ctx.date, **block}
                groups.append((self._full_template(ctx, "cover", lambda c, d=data: ctx.t.cover(c, ctx, d)), [Marker()]))
            elif kind == "section":
                flush()
                data = {"number": str(ctx.count("section")), **block}
                entry = ctx.entry(0, block["title"])
                groups.append((self._full_template(ctx, "section", lambda c, d=data: ctx.t.section(c, ctx, d)), [Marker(entry)]))
            elif kind == "pdf_pages":
                flush()
                from .imports import load_pages

                for page in load_pages(block):
                    template = self._full_template(ctx, "imported", lambda c: None, page["size"])
                    groups.append((template, [Marker(on_draw=lambda canvas, _m, p=page: ctx.imports.append((canvas.getPageNumber() - 1, p)))]))
            elif kind == "heading" and ctx.t.opens(block):
                flush()
                block = dict(block)
                block["number"] = ctx.number_heading(block.get("level", 1))
                entry = ctx.entry(0, markup.plain(block["text"]))
                groups.append((self._opener_template(ctx, block, entry), [Marker(entry)]))
                ctx.after_heading = 1
            else:
                pending.append(block)
        flush()
        if not groups:
            groups.append((self._body_template(ctx), [Marker()]))
        return groups


class KeepRoom(CondPageBreak):
    """Conditional break that remembers it belongs to a heading."""


def arrange(ctx, flowables: list) -> list:
    """Keep headings attached to what follows them."""
    out: list = []
    limit = ctx.page_height - ctx.margins[2] - ctx.margins[3]
    i = 0
    while i < len(flowables):
        item = flowables[i]
        if getattr(item, "gp_heading", False):
            run, need = [], 0.0
            while i < len(flowables) and getattr(flowables[i], "gp_heading", False):
                run.append(flowables[i])
                _, h = flowables[i].wrap(ctx.width, limit)
                need += h + flowables[i].getSpaceBefore() + flowables[i].getSpaceAfter()
                i += 1
            if i < len(flowables):
                need += min_height(flowables[i], ctx.width, limit) + flowables[i].getSpaceBefore()
            out.append(KeepRoom(min(need, limit - 1)))
            out.extend(run)
            continue
        if hasattr(item, "repeatRows"):
            out.append(KeepRoom(min(min_height(item, ctx.width, limit) + item.getSpaceBefore(), limit - 1)))
        out.append(item)
        i += 1
    return out
