"""Text blocks."""

from __future__ import annotations

from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph

from ..renderer.flow import Box, Drawn, FootnoteAnchor, Marker, spacer
from ..typography import _set_fill, _set_stroke
from ..typography.fonts import covers, draw_text, font_name, text_width, wrap_text
from ..typography.markup import plain


def heading(ctx, b) -> list:
    level = b.get("level", 1)
    nested = ctx.depth > 0
    number = b.get("number") or ("" if nested else ctx.number_heading(level))
    show = b.get("numbered", ctx.t.numbered) and not nested
    flows = ctx.t.heading(ctx, b["text"], level, number, bool(show))
    if b.get("toc", True) and not nested:
        flows[0].entry = ctx.entry(level - 1, (f"{number}  " if show else "") + plain(b["text"]))
    for flow in flows:
        flow.gp_heading = True
    ctx.after_heading = level
    return flows


def appendix(ctx, b) -> list:
    letter = chr(64 + ctx.count("appendix"))
    title = f"Appendix {letter}: {b['title']}"
    flows = ctx.t.heading(ctx, title, 1, letter, False)
    flows[0].entry = ctx.entry(0, title)
    for flow in flows:
        flow.gp_heading = True
    return [*page_break(ctx, b), *flows]


def subtitle(ctx, b) -> list:
    size = ctx.size * 1.35
    return [ctx.para(b["text"], ctx.t.subtitle_font or ctx.body, size, "muted", italic=ctx.t.subtitle_italic, leading=1.4, after=ctx.size * 1.3 * ctx.sp)]


def _add_note_marker(text, number: int):
    if isinstance(text, (list, tuple)):
        return [*text, {"text": str(number), "sup": True}]
    return f"{text.rstrip()}<sup>{number}</sup>"


def paragraph(ctx, b) -> list:
    t, text = ctx.t, b["text"]
    notes = list(b.get("_notes", [])) + ([b["footnote"]] if b.get("footnote") else [])
    anchors = []
    for note in notes:
        number = ctx.count("footnote")
        text = _add_note_marker(text, number)
        body = ctx.para(f"<sup>{number}</sup> {note}", None, ctx.size * 0.8, "muted", leading=1.35)
        anchors.append(FootnoteAnchor(body))
    lead = b.get("lead", False)
    size = b.get("size") or ctx.size * (1.22 if lead else 1)
    align = b.get("align") or t.align
    first_after_heading = getattr(ctx, "after_heading", 0)
    ctx.after_heading = 0
    if ctx.width < 170 and align == "justify":
        align = "left"
    indent = 0.0 if first_after_heading or lead or ctx.depth else t.indent * ctx.k
    after = (t.para_after * ctx.k * ctx.sp) if not lead else ctx.size * 1.2 * ctx.sp
    left = 0.0
    if b.get("indent") is not None:
        from ..utils import length

        left = length(b["indent"], ctx.width)
    options = dict(color=b.get("color") or ("text" if not lead else t.lead_color), bold=b.get("bold", False), italic=b.get("italic", False),
                   align=align, after=after, left=left, leading=1.45 if lead else None)
    wants_cap = b.get("drop_cap", t.drop_caps and first_after_heading == 1 and not ctx.depth)
    if wants_cap and isinstance(text, str) and len(plain(text)) > 160 and text[:1].isalpha():
        flows = _drop_cap(ctx, text, size, options)
    else:
        flows = [ctx.para(text, None, size, first=indent, **options)]
    return [*flows, *anchors]


def _drop_cap(ctx, text, size, options) -> list:
    lines = 3
    letter, rest = text[0].upper(), text[1:]
    name = font_name(ctx.display, True)
    body = ctx.para(rest, None, size, **options)
    leading = body.style.leading
    cap = (leading * (lines - 1) + size * 0.72) / 0.70
    indent = text_width(letter, name, cap) + size * 0.55
    if ctx.width < indent + 90:
        return [ctx.para(text, None, size, **options)]
    body.wrap(ctx.width - indent, 1e5)
    parts = body.split(ctx.width - indent, leading * lines + 1)
    top = parts[0] if parts else body
    _, height = top.wrap(ctx.width - indent, 1e5)
    height = max(height, leading * lines)

    def draw(c, w, h):
        baseline = h - leading * (lines - 1) - size * 1.02
        draw_text(c, 0, baseline, letter, name, cap, ctx.theme.accent)
        _, ph = top.wrap(w - indent, 1e5)
        top.drawOn(c, indent, h - ph)

    flow = Drawn(height, draw, after=0 if len(parts) > 1 else options["after"])
    return [flow, *parts[1:]]


def caption(ctx, b) -> list:
    return [ctx.para(b["text"], ctx.t.caption_font or ctx.label, ctx.size * 0.82, "muted", italic=ctx.t.caption_italic, align=b.get("align", "left"), leading=1.4, after=ctx.size * ctx.sp)]


def footnote(ctx, b) -> list:
    number = ctx.count("footnote")
    return [FootnoteAnchor(ctx.para(f"<sup>{number}</sup> {b['text']}", None, ctx.size * 0.8, "muted", leading=1.35))]


def quote(ctx, b) -> list:
    return ctx.t.quote(ctx, b["text"], b.get("author"))


def callout(ctx, b) -> list:
    kind = b.get("kind", "info")
    role = {"info": "info", "note": "secondary", "tip": "success"}.get(kind, kind)
    return ctx.t.callout(ctx, b["text"], b.get("title"), kind, ctx.theme.color(role), b.get("icon") or kind)


def _bullet_paragraph(ctx, text, marker, depth, ordered, after, size=None) -> Paragraph:
    from ..typography.markup import to_xml

    size = size or ctx.size
    step = size * (1.9 if ordered else 1.5)
    left = step * (depth + 1)
    accent = ctx.t.bullet_color
    marker_font = font_name(ctx.label if ordered else ctx.body, ordered)
    if not covers(marker_font, marker[0]):
        marker_font = "GlyphPressFallback"
        from ..typography.fonts import ensure

        ensure(marker_font)
    xml = to_xml(text, ctx.body, mono=ctx.mono, size=size, link_color=ctx.theme.secondary)
    style = ParagraphStyle("li", fontName=font_name(ctx.body), fontSize=size, leading=size * ctx.t.leading, textColor=ctx.theme.text,
                           leftIndent=left, bulletIndent=left - step, spaceAfter=after, bulletFontName=marker_font,
                           bulletFontSize=size * (0.95 if ordered else 1), splitLongWords=1, shaping=1 if ctx.doc.shaping else 0)
    return Paragraph(f'<bullet color="{ctx.theme.color(accent)}">{marker}</bullet>{xml}', style)


def bullet_list(ctx, b) -> list:
    out: list = []
    gap = ctx.size * 0.38 * ctx.sp

    def walk(items, depth):
        number = 0
        for item in items:
            children = []
            if isinstance(item, dict):
                children = item.get("items", [])
                item = item.get("text", "")
            if isinstance(item, (list, tuple)):
                walk(item, depth + 1)
                continue
            number += 1
            ordered = b.get("ordered", False)
            if ordered:
                marker = f"{number}." if depth == 0 else f"{chr(96 + (number - 1) % 26 + 1)}." if depth == 1 else f"{number}."
            else:
                marker = ctx.t.bullets[min(depth, len(ctx.t.bullets) - 1)]
            out.append(_bullet_paragraph(ctx, str(item), marker, depth, ordered, gap))
            if children:
                walk(children, depth + 1)

    walk(b["items"], 0)
    if out:
        out[-1].style.spaceAfter = max(ctx.t.para_after * ctx.k, ctx.size * 0.8) * ctx.sp
        out[-1].spaceAfter = out[-1].style.spaceAfter
    ctx.after_heading = 0
    return out


def code(ctx, b) -> list:
    size = ctx.size * 0.84
    mono = font_name(ctx.mono)
    line_height = size * 1.5
    fill, ink = ctx.t.code_colors(ctx)
    source = b["text"].expandtabs(4).strip("\n").split("\n")
    gutter = text_width(str(len(source)), mono, size) + size * 1.6 if b.get("line_numbers") else 0
    pad = ctx.size * 1.1
    width = ctx.width - 2 * pad - gutter
    lines = []
    for number, raw in enumerate(source, 1):
        indent = raw[: len(raw) - len(raw.lstrip())]
        for i, piece in enumerate(wrap_text(raw.lstrip(), mono, size, max(width - text_width(indent, mono, size), 40)) or [""]):
            lines.append((number if i == 0 else None, indent + piece))

    def row(number, content):
        def draw(c, w, h):
            if gutter and number:
                draw_text(c, gutter - size * 1.1, h * 0.28, str(number), mono, size, ctx.theme.muted, "right")
            draw_text(c, gutter, h * 0.28, content, mono, size, ink)

        return Drawn(line_height, draw)

    children = [row(*line) for line in lines]
    if b.get("title"):
        children.insert(0, ctx.para(b["title"], ctx.label, size * 0.95, ink, bold=True, after=size * 0.5))

    def paint(c, w, h, first, last):
        _set_fill(c, fill)
        c.roundRect(0, 0, w, h, ctx.t.radius if first and last else 0, stroke=0, fill=1)

    ctx.after_heading = 0
    return [Box(children, (pad, pad, pad * 0.85, pad * 0.85), paint, before=ctx.size * 1.1, after=ctx.size * 1.2 * ctx.sp)]


def toc(ctx, b) -> list:
    title = b.get("title", "Contents")
    flows = [f for f in ctx.t.toc_title(ctx, title)]
    for flow in flows:
        flow.gp_heading = True
    entries = [e for e in ctx.state.toc if e[0] < b.get("depth", 2)]
    flows += ctx.t.toc_rows(ctx, entries)
    return [*flows, *page_break(ctx, b)] if ctx.depth == 0 else flows


def references(ctx, b) -> list:
    flows = ctx.t.heading(ctx, b.get("title", "References"), 1, "", False)
    flows[0].entry = ctx.entry(0, b.get("title", "References"))
    for flow in flows:
        flow.gp_heading = True
    for i, item in enumerate(b["items"], 1):
        if isinstance(item, dict):
            author, year = item.get("author", ""), item.get("year", "")
            lead = f"{author}{f' ({year})' if year else ''}. " if author else ""
            source = f" {item['source']}." if item.get("source") else ""
            url = f" [{item['url']}]({item['url']})" if item.get("url") else ""
            item = f"{lead}*{item.get('title', '')}*.{source}{url}"
        flows.append(_bullet_paragraph(ctx, str(item), f"[{i}]", 0, True, ctx.size * 0.5, ctx.size * 0.94))
    return flows


def page_break(ctx, b) -> list:
    from ..renderer.engine import SoftBreak

    return [SoftBreak()] if ctx.depth == 0 else []


def spacer_block(ctx, b) -> list:
    from ..utils import length

    return [spacer(min(max(0.0, length(b.get("height", 12), 100)), ctx.frame_height - 1))]


class SideHead(Marker):
    """A heading drawn in the margin beside the text that follows it."""

    def __init__(self, paragraph, width, offset, rule=None):
        super().__init__()
        self.paragraph, self.side_width, self.offset, self.rule = paragraph, width, offset, rule

    def wrap(self, aw, ah):
        _, self.side_height = self.paragraph.wrap(self.side_width, 1e5)
        frame = getattr(self, "_frame", None)
        floor = getattr(frame, "side_floor", None)
        push = 0.0
        if frame is not None and floor is not None and floor[0] is getattr(self, "canv", None) and floor[1] == self.canv.getPageNumber():
            push = max(0.0, frame._y - floor[2])
        self._push = push
        if frame is not None and self.side_height + push > ah and not frame._atTop:
            return aw, self.side_height + push
        return 0, push

    def draw(self):
        c, frame = self.canv, getattr(self, "_frame", None)
        if self.rule:
            c.saveState()
            _set_stroke(c, self.rule)
            c.setLineWidth(0.6)
            c.line(-self.offset, 5, frame._width if frame is not None else 0, 5)
            c.restoreState()
        self.paragraph.wrap(self.side_width, 1e5)
        self.paragraph.drawOn(c, -self.offset, -self.side_height)
        if frame is not None:
            frame.side_floor = (c, c.getPageNumber(), frame._y - self._push - self.side_height - 14)
