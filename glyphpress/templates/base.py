"""The template contract and its default behaviour.

A template decides typography, spacing, page composition and how every
component looks. Subclasses override whole methods, not just colours.
"""

from __future__ import annotations

from ..assets import draw_icon, icon_name
from ..renderer.flow import Box, Columns, Drawn
from ..typography import _set_fill, _set_stroke
from ..typography.fonts import draw_text, fit_size, font_name, text_width, wrap_text
from ..typography.markup import plain
from ..utils import mix


def prefixed(text, prefix: str):
    if not prefix:
        return text
    return [{"text": prefix}, *text] if isinstance(text, (list, tuple)) else prefix + str(text)


def upper(text):
    return [{**t, "text": t["text"].upper()} if isinstance(t, dict) else t.upper() for t in text] if isinstance(text, (list, tuple)) else str(text).upper()


def fit_lines(text: str, name: str, size: float, width: float, lines: int, minimum: float = 14.0) -> tuple:
    """Shrink ``size`` until the text needs at most ``lines`` lines."""
    while size > minimum:
        wrapped = wrap_text(text, name, size, width)
        longest = max((text_width(w, name, size) for w in text.split()), default=0)
        if len(wrapped) <= lines and longest <= width:
            return wrapped, size
        size *= 0.94
    return wrap_text(text, name, minimum, width), minimum


def draw_lines(c, x, top, lines, name, size, color, leading=1.12, align="left", tracking=0.0) -> float:
    """Draw lines below ``top``; returns the y of the bottom edge."""
    y = top
    for line in lines:
        draw_text(c, x, y - size * 0.8, line, name, size, color, align, tracking)
        y -= size * leading
    return y


def fill(c, color, x, y, w, h, radius=0.0, alpha=1.0):
    c.saveState()
    _set_fill(c, color)
    if alpha < 1:
        c.setFillAlpha(alpha)
    if radius:
        c.roundRect(x, y, w, h, min(radius, w / 2, h / 2), stroke=0, fill=1)
    else:
        c.rect(x, y, w, h, stroke=0, fill=1)
    c.restoreState()


def stroke(c, color, x0, y0, x1, y1, weight=0.6, alpha=1.0):
    c.saveState()
    _set_stroke(c, color)
    c.setLineWidth(weight)
    if alpha < 1:
        c.setStrokeAlpha(alpha)
    c.line(x0, y0, x1, y1)
    c.restoreState()


def gradient(c, x, y, w, h, colors, angle="diagonal", radius=0.0):
    from reportlab.lib.colors import HexColor

    c.saveState()
    path = c.beginPath()
    if radius:
        path.roundRect(x, y, w, h, radius)
    else:
        path.rect(x, y, w, h)
    c.clipPath(path, stroke=0, fill=0)
    ends = {"diagonal": (x, y + h, x + w, y), "horizontal": (x, y, x + w, y), "vertical": (x, y + h, x, y)}[angle]
    c.linearGradient(*ends, [HexColor(v) for v in colors], extend=True)
    c.restoreState()


class Template:
    name = "base"
    description = ""
    best_for = ""
    theme = "midnight"
    page_size = "A4"
    landscape = False
    margins = (60, 60, 76, 66)  # left, right, top, bottom
    columns = 1
    gutter = 22.0

    body_font = heading_font = display_font = label_font = "Inter"
    mono_font = "JetBrains Mono"
    subtitle_font = None
    subtitle_italic = False
    caption_font = None
    caption_italic = False
    size = 10.0
    leading = 1.55
    h_sizes = (24.0, 15.0, 12.0, 10.5)

    align = "left"
    indent = 0.0
    para_after = 8.5
    lead_color = "muted"
    drop_caps = False
    bullets = ("\u2022", "\u2013", "\u00b7")
    bullet_color = "accent"

    radius = 4.0
    card_pad = 14.0
    image_radius = 0.0
    images_full = False
    numbered = False
    numbered_captions = False
    caption_above = False
    chart_height = 178.0
    chart_panel = False
    bar_radius = 2.0
    stat_height = 70.0
    has_sidebar = False
    uses_total = False

    # ------------------------------------------------------------- headings

    def opens(self, block) -> bool:
        """True when this heading starts a page with its own header area."""
        return False

    def opener_height(self, ctx, block) -> float:
        return 0.0

    def opener(self, c, ctx, block) -> None:
        pass

    def heading(self, ctx, text, level, number, show) -> list:
        size = self.h_sizes[level - 1] * ctx.k
        color = "primary" if level < 3 else "text"
        return [ctx.para(prefixed(text, f"{number}  " if show else ""), ctx.heading, size, color, bold=True, leading=1.22, before=size * 0.95 * ctx.sp, after=size * 0.5 * ctx.sp)]

    # ----------------------------------------------------------- components

    def quote(self, ctx, text, author) -> list:
        parts = [ctx.para(text, ctx.heading, ctx.size * 1.45, "primary", italic=True, leading=1.42)]
        if author:
            parts.append(ctx.para(f"\u2014 {author}", ctx.label, ctx.size * 0.9, "muted", before=ctx.size * 0.6))

        def paint(c, w, h, first, last):
            fill(c, ctx.theme.accent, 0, 0, 2.6, h)

        return [Box(parts, (18, 10, 4, 4), paint, before=ctx.size * 0.8, after=ctx.size * 1.6 * ctx.sp)]

    def callout(self, ctx, text, title, kind, color, icon) -> list:
        parts = [ctx.para(title, ctx.label, ctx.size * 1.02, color, bold=True, leading=1.35, after=3)] if title else []
        parts.append(ctx.para(text, None, ctx.size * 0.97, leading=1.5))

        def paint(c, w, h, first, last):
            fill(c, ctx.theme.tint(color, 0.92), 0, 0, w, h)
            fill(c, color, 0, 0, 3, h)

        return [Box(parts, (16, 14, 11, 12), paint, before=ctx.size * 1.3, after=ctx.size * 1.3 * ctx.sp)]

    def code_colors(self, ctx) -> tuple:
        return (ctx.theme.surface, ctx.theme.text)

    def card_paint(self, ctx, color):
        def paint(c, w, h, first, last):
            _set_fill(c, ctx.theme.surface)
            _set_stroke(c, ctx.theme.border)
            c.setLineWidth(0.7)
            c.roundRect(0, 0, w, h, self.radius if first and last else 0, stroke=1, fill=1)

        return paint

    # ---------------------------------------------------------------- stats

    def stats(self, ctx, items, columns) -> list:
        gap = 11.0
        rows = [items[i : i + columns] for i in range(0, len(items), columns)]
        out = []
        for r, row in enumerate(rows):
            def draw(c, w, h, row=row, r=r):
                width = (w - gap * (columns - 1)) / columns
                for i, item in enumerate(row):
                    c.saveState()
                    c.translate(i * (width + gap), 0)
                    self.stat(c, ctx, width, h, item, r * columns + i)
                    c.restoreState()

            height = self.stat_height * ctx.k + (ctx.size * 1.35 if any(i.get("note") for i in row) else 0)
            out.append(Drawn(height, draw, before=ctx.size * 1.4 if not r else 0, after=gap))
        out[-1].spaceAfter = ctx.size * 1.6 * ctx.sp
        return out

    def change_color(self, ctx, item) -> str:
        return {"up": ctx.theme.success, "down": ctx.theme.danger}.get(item["trend"], ctx.theme.muted)

    def draw_change(self, c, ctx, x, y, item, size, align="left", color=None) -> float:
        """Trend triangle and change text; returns the width used."""
        if not item.get("change"):
            return 0.0
        color, name = color or self.change_color(ctx, item), font_name(ctx.label, True)
        text = str(item["change"])
        mark = size * 0.95 if item["trend"] != "flat" else 0
        width = mark + text_width(text, name, size)
        if align == "right":
            x -= width
        if mark:
            _set_fill(c, color)
            path, s, up = c.beginPath(), size * 0.62, item["trend"] == "up"
            base = y if up else y + s
            path.moveTo(x, base)
            path.lineTo(x + s, base)
            path.lineTo(x + s / 2, base + (s if up else -s))
            path.close()
            c.drawPath(path, stroke=0, fill=1)
        draw_text(c, x + mark, y, text, name, size, color)
        return width

    def stat(self, c, ctx, w, h, item, index) -> None:
        th, k = ctx.theme, ctx.k
        _set_fill(c, th.surface)
        c.roundRect(0, 0, w, h, self.radius, stroke=0, fill=1)
        pad, value = 11 * k, font_name(ctx.heading, True)
        draw_text(c, pad, h - 17 * k, item["label"], font_name(ctx.label), fit_size(item["label"], font_name(ctx.label), 8 * k, w - 2 * pad), th.muted)
        size = fit_size(item["value"], value, 21 * k, w - 2 * pad)
        draw_text(c, pad, h - 40 * k, item["value"], value, size, th.primary)
        used = self.draw_change(c, ctx, pad, h - 57 * k, item, 8 * k)
        if item.get("note"):
            draw_text(c, pad, h - 57 * k - (12 * k if used else 0), item["note"], font_name(ctx.label), fit_size(item["note"], font_name(ctx.label), 7.4 * k, w - 2 * pad), th.muted)

    # -------------------------------------------------------------- figures

    def table_look(self, ctx) -> dict:
        th = ctx.theme
        return {
            "font": ctx.label, "head_font": ctx.label, "size": 9.0, "head_size": 8.8, "head_fill": th.primary, "head_color": "#ffffff",
            "head_upper": False, "zebra": th.surface, "grid": "none", "line": th.border, "pad": (8, 5.2), "top_rule": 0, "head_rule": 0,
            "bottom_rule": 0.8, "rule_color": th.primary, "radius": 0, "total_fill": None, "highlight": th.tint(th.accent, 0.84), "flush": False,
        }

    def figure_title(self, ctx, title, number) -> list:
        return [ctx.para(prefixed(title, number), ctx.label, ctx.size * 1.05, bold=True, leading=1.35, before=ctx.size * 0.4, after=ctx.size * 0.7)]

    def figure(self, ctx, drawing, title, caption, chart) -> list:
        parts = []
        number = ""
        if self.numbered_captions and (title or caption) and not ctx.depth:
            number = f"Figure {ctx.count('figure')}. "
        if title and not (self.numbered_captions and not caption):
            parts += self.figure_title(ctx, title, "")
            parts[-1].spaceBefore = 0
        parts.append(drawing)
        tail = caption or (title if number else None)
        if tail:
            drawing.spaceAfter = ctx.size * 0.7
            align = drawing._align if not chart else "left"
            parts.append(ctx.para(prefixed(tail, f"**{number}**" if number else ""), self.caption_font or ctx.label, ctx.size * 0.84, "muted", italic=self.caption_italic, align=align, leading=1.4))
        pad, paint = (0, 0, 0, 0), None
        if chart and self.chart_panel:
            pad, paint = self.panel(ctx)
        return [Box(parts, pad, paint, before=ctx.size * 1.4, after=ctx.size * 1.6 * ctx.sp, splittable=False)]

    def panel(self, ctx) -> tuple:
        return (14, 14, 14, 13), self.card_paint(ctx, ctx.theme.accent)

    def progress_color(self, ctx, index) -> str:
        return ctx.theme.accent

    def progress_bar(self, c, ctx, w, h, label, share, text, color, note) -> None:
        size, thick = ctx.size * 0.94, ctx.size * 0.62
        y = h - size * 1.1
        draw_text(c, 0, y, label, font_name(ctx.label), size, ctx.theme.text)
        draw_text(c, w, y, text, font_name(ctx.label, True), size, ctx.theme.text, "right")
        fill(c, mix(ctx.theme.border, ctx.theme.background, 0.25), 0, y - size * 1.4, w, thick, min(self.bar_radius * 2, thick / 2))
        if share > 0:
            fill(c, color, 0, y - size * 1.4, max(w * share, thick * 0.6), thick, min(self.bar_radius * 2, thick / 2))
        if note:
            draw_text(c, 0, 2, note, font_name(ctx.label), size * 0.85, ctx.theme.muted)

    # ------------------------------------------------------------- contents

    toc_leader = "none"  # none, dots or line

    def toc_title(self, ctx, title) -> list:
        return self.heading(ctx, title, 1, "", False)

    def toc_rows(self, ctx, entries) -> list:
        out = []
        for level, text, page, key in entries:
            size = ctx.size * (1.12 if level == 0 else 1.0)
            name = font_name(ctx.label if level else ctx.heading, level == 0)
            ink = ctx.theme.text if level == 0 else ctx.theme.muted

            def draw(c, w, h, level=level, text=text, page=page, key=key, size=size, name=name, ink=ink):
                x, y = level * 16.0, h - size * 1.25
                number = str(page)
                right = text_width(number, name, size)
                lines = wrap_text(text, name, size, w - x - right - 20)
                end = 0.0
                for i, line in enumerate(lines):
                    end = draw_text(c, x, y - i * size * 1.3, line, name, size, ink)
                y -= (len(lines) - 1) * size * 1.3
                draw_text(c, w, y, number, name, size, ink, "right")
                if self.toc_leader == "dots":
                    c.saveState()
                    _set_stroke(c, ctx.theme.muted)
                    c.setLineWidth(0.8)
                    c.setLineCap(1)
                    c.setDash([0.1, 4])
                    c.line(x + end + 7, y + 1.5, w - right - 7, y + 1.5)
                    c.restoreState()
                elif self.toc_leader == "line" and level == 0:
                    stroke(c, ctx.theme.border, 0, 1, w, 1, 0.6)
                c.linkRect("", key, (0, 0, w, h), relative=1)

            def height(w, text=text, size=size, name=name, level=level):
                return size * 1.3 * len(wrap_text(text, name, size, w - level * 16.0 - 40)) + size * (1.0 if level == 0 else 0.5)

            out.append(Drawn(height, draw))
        return out

    # ------------------------------------------------------------ page parts

    def background(self, c, ctx, page) -> None:
        """Painted before the content of every body page."""

    def default_header(self, ctx) -> dict:
        return {"left": "{title}", "right": "{section}"}

    def default_footer(self, ctx) -> dict:
        return {"left": "{author}", "right": "{page}"}

    def chrome(self, c, ctx, page) -> None:
        """Header and footer, painted after the content."""
        from ..renderer.engine import fill_tokens

        tokens = ctx.tokens(page)
        for setting, default, method in ((ctx.doc.header, self.default_header, self.draw_header), (ctx.doc.footer, self.default_footer, self.draw_footer)):
            if setting is False or setting is None:
                continue
            parts = default(ctx) if setting is True else {"center": setting} if isinstance(setting, str) else setting
            filled = {k: fill_tokens(v, tokens) for k, v in parts.items() if v}
            c.saveState()
            method(c, ctx, page, filled)
            c.restoreState()

    def running_line(self, c, ctx, y, parts, name, size, color, x0=None, x1=None) -> None:
        """Left, centre and right text that never overlap."""
        x0 = ctx.margins[0] if x0 is None else x0
        x1 = ctx.page_width - ctx.margins[1] if x1 is None else x1
        spots = [(k, parts[k]) for k in ("left", "center", "right") if parts.get(k)]
        room = (x1 - x0) / max(len(spots), 1) - 10
        for spot, text in spots:
            limit = (x1 - x0) * 0.8 if len(spots) == 1 else max(room, (x1 - x0) - sum(text_width(t, name, size) for s, t in spots if s != spot) - 24)
            point = size
            if text_width(text, name, point) > limit:
                while text and text_width(text + "\u2026", name, point) > limit:
                    text = text[:-1]
                text = text.rstrip() + "\u2026"
            x = {"left": x0, "center": (x0 + x1) / 2, "right": x1}[spot]
            draw_text(c, x, y, text, name, point, color, spot)

    def draw_header(self, c, ctx, page, parts) -> None:
        y = ctx.page_height - ctx.margins[2] * 0.52
        self.running_line(c, ctx, y, parts, font_name(ctx.label), 8 * ctx.k, ctx.theme.muted)

    def draw_footer(self, c, ctx, page, parts) -> None:
        self.running_line(c, ctx, ctx.margins[3] * 0.45, parts, font_name(ctx.label), 8 * ctx.k, ctx.theme.muted)

    # -------------------------------------------------------------- full pages

    def cover(self, c, ctx, d) -> None:
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        fill(c, th.primary, 0, h - 14, w, 14)
        lines, size = fit_lines(d["title"] or "Untitled", font_name(ctx.display, True), 40, w - 120, 4)
        y = draw_lines(c, 60, h * 0.66, lines, font_name(ctx.display, True), size, th.primary)
        if d.get("subtitle"):
            draw_lines(c, 60, y - 12, wrap_text(d["subtitle"], font_name(ctx.body), 14, w - 160), font_name(ctx.body), 14, th.muted, 1.45)
        self.running_line(c, ctx, 60, {"left": d.get("author"), "right": d.get("date")}, font_name(ctx.label), 10, th.muted, 60, w - 60)

    def section(self, c, ctx, d) -> None:
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        fill(c, th.primary, 0, 0, w, h)
        ink = th.on(th.primary)
        name = font_name(ctx.display, True)
        draw_text(c, 60, h * 0.62, str(d["number"]), name, 60, th.accent)
        lines, size = fit_lines(d["title"], name, 38, w - 120, 3)
        y = draw_lines(c, 60, h * 0.57, lines, name, size, ink)
        if d.get("subtitle"):
            draw_lines(c, 60, y - 10, wrap_text(d["subtitle"], font_name(ctx.body), 13, w - 180), font_name(ctx.body), 13, mix(ink, th.primary, 0.25), 1.45)

    def cover_image(self, c, d, x, y, w, h, radius=0.0) -> bool:
        if not d.get("image"):
            return False
        from ..components.media import Picture

        Picture(d["image"]).draw(c, x, y, w, h, "cover", radius)
        return True

    # ---------------------------------------------------------------- resume

    def profile(self, ctx, b) -> list:
        """Name, role and contact line for templates without a side column."""
        from ..components.media import Picture

        k = ctx.size
        parts = [ctx.para(b["name"], ctx.display, k * 2.6, "primary", bold=True, leading=1.15)]
        if b.get("role"):
            parts.append(ctx.para(b["role"], ctx.label, k * 1.25, ctx.theme.secondary, leading=1.4, after=k * 0.4))
        if b.get("contact"):
            parts.append(ctx.para("   \u00b7   ".join(str(x) for x in b["contact"]), ctx.label, k * 0.92, "muted", leading=1.5))
        flows: list = parts
        if b.get("photo"):
            picture, side = Picture(b["photo"]), 72.0
            photo = Drawn(side, lambda c, w, h: picture.draw(c, 0, 0, side, side, "cover", side / 2), width=side)
            flows = [Columns([[photo], parts], [side, max(ctx.width - side - 18, 60)], 18, valign="middle")]
        if b.get("summary"):
            flows.append(ctx.para(b["summary"], None, k * 1.05, before=k * 0.8, after=k * 1.2))
        else:
            flows[-1].spaceAfter = k * 1.2
        return flows


__all__ = ["Box", "Columns", "Drawn", "Template", "draw_icon", "draw_lines", "draw_text", "fill", "fit_lines", "fit_size", "font_name",
           "gradient", "icon_name", "mix", "plain", "prefixed", "stroke", "text_width", "upper", "wrap_text"]
