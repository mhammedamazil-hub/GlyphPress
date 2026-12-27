"""Portfolio and Resume templates."""

from __future__ import annotations

from dataclasses import replace

from ..typography import _set_fill, _set_stroke
from .base import (Box, Drawn, Template, draw_lines, draw_text, fill, fit_lines, fit_size, font_name, mix, plain, prefixed, stroke,
                   text_width, upper, wrap_text)


class Portfolio(Template):
    name = "portfolio"
    description = "Landscape case studies on a dark page: project title in a left rail, large images and oversized figures."
    best_for = "design portfolios, case studies, lookbooks, showreels"
    theme = "noir"
    landscape = True
    margins = (304, 52, 52, 58)
    body_font = "Inter"
    heading_font = display_font = label_font = "Manrope"
    size = 10.4
    leading = 1.62
    h_sizes = (31.0, 17.0, 11.0, 10.4)
    images_full = True
    bullets = ("\u2014", "\u2013", "\u00b7")
    radius = 0.0
    bar_radius = 0.0
    stat_height = 66.0
    rail = 48.0

    def opens(self, block):
        return block.get("level", 1) == 1

    def opener(self, c, ctx, block):
        th, x, top = ctx.theme, self.rail, ctx.page_height - ctx.margins[2]
        width = ctx.margins[0] - x - 40
        number = str(block["number"]).zfill(2)
        draw_text(c, x, top - 11, number, font_name(ctx.label, True), 12, th.accent)
        stroke(c, th.accent, x + text_width(number, font_name(ctx.label, True), 12) + 10, top - 6.6, x + width, top - 6.6, 1.0)
        name = font_name(ctx.display, True)
        lines, size = fit_lines(plain(block["text"]), name, self.h_sizes[0] * ctx.k, width, 7, 15)
        draw_lines(c, x, top - 34, lines, name, size, th.primary, 1.14)

    def heading(self, ctx, text, level, number, show):
        size = self.h_sizes[level - 1] * ctx.k
        text = prefixed(text, f"{number}  " if show else "")
        color = "accent" if level == 3 else "primary"
        return [ctx.para(text, ctx.heading, size, color, bold=True, leading=1.22, before=size * 0.9 * ctx.sp, after=size * 0.5 * ctx.sp)]

    def quote(self, ctx, text, author):
        parts = [ctx.para(text, ctx.heading, ctx.size * 2.05, "primary", bold=True, leading=1.26)]
        if author:
            parts.append(ctx.para(author, ctx.label, ctx.size * 0.94, "accent", before=ctx.size * 0.8))
        return [Box(parts, before=ctx.size * 1.2, after=ctx.size * 2.2 * ctx.sp)]

    def stat(self, c, ctx, w, h, item, index):
        k, th = ctx.k, ctx.theme
        value, label = font_name(ctx.display, True), font_name(ctx.label)
        draw_text(c, 0, h - 35 * k, item["value"], value, fit_size(item["value"], value, 40 * k, w - 6), th.primary)
        draw_text(c, 0, h - 51 * k, item["label"], label, fit_size(item["label"], label, 9 * k, w - 6), th.muted)
        extra = " \u00b7 ".join(str(v) for v in (item.get("change"), item.get("note")) if v)
        draw_text(c, 0, h - 63.5 * k, extra, label, fit_size(extra, label, 8.4 * k, w - 6), th.accent)

    def callout(self, ctx, text, title, kind, color, icon):
        parts = [ctx.para(title, ctx.label, ctx.size * 1.05, ctx.theme.accent, bold=True, leading=1.3, after=4)] if title else []
        parts.append(ctx.para(text, None, ctx.size, leading=1.55))

        def paint(c, w, h, first, last):
            fill(c, ctx.theme.surface, 0, 0, w, h)
            if first:
                fill(c, ctx.theme.accent, 0, h - 14, 14, 14)

        return [Box(parts, (26, 20, 18, 18), paint, before=ctx.size * 0.4, after=ctx.size * 1.7 * ctx.sp)]

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "head_fill": None, "head_color": th.accent, "zebra": None, "grid": "horizontal", "pad": (6, 7), "top_rule": 0, "head_rule": 1.0,
                "bottom_rule": 0, "rule_color": th.muted, "flush": True, "highlight": th.surface}

    def toc_title(self, ctx, title):
        return [ctx.para(title, ctx.heading, 24 * ctx.k, "primary", bold=True, after=18)]

    toc_leader = "line"

    def default_header(self, ctx):
        return {}

    def draw_footer(self, c, ctx, page, parts):
        if ctx.doc.footer is not True:
            return self.running_line(c, ctx, 32, parts, font_name(ctx.label), 8.4, ctx.theme.muted, self.rail)
        draw_text(c, self.rail, 32, str(page.number).zfill(2), font_name(ctx.label, True), 9, ctx.theme.accent)
        draw_text(c, self.rail + 26, 32, ctx.doc.title, font_name(ctx.label), 9, ctx.theme.muted)
        if page.section:
            draw_text(c, ctx.page_width - ctx.margins[1], 32, page.section, font_name(ctx.label), 9, ctx.theme.muted, "right")

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        split = w * 0.54
        if not self.cover_image(c, d, split, 0, w - split, h):
            fill(c, th.surface, split, 0, w - split, h)
            _set_fill(c, th.accent)
            c.circle(split + (w - split) * 0.52, h * 0.46, h * 0.30, stroke=0, fill=1)
            _set_stroke(c, th.primary)
            c.setLineWidth(1.2)
            c.circle(split + (w - split) * 0.30, h * 0.66, h * 0.16, stroke=1, fill=0)
        x, name = self.rail, font_name(ctx.display, True)
        draw_text(c, x, h - 62, d.get("author") or "", font_name(ctx.label, True), 11, th.primary)
        lines, size = fit_lines(d["title"] or "Untitled", name, 64, split - x - 28, 4)
        bottom = 104 + (44 if d.get("subtitle") else 0)
        y = draw_lines(c, x, bottom + len(lines) * size * 1.04, lines, name, size, th.primary, 1.04)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, x, y - 8, wrap_text(d["subtitle"], text, 12.5, split - x - 50)[:3], text, 12.5, th.muted, 1.45)
        small = font_name(ctx.label)
        draw_text(c, x, 44, d.get("label") or "", small, 9.6, th.accent)
        draw_text(c, split - 28, 44, d.get("date") or "", small, 9.6, th.muted, "right")

    def section(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        fill(c, th.accent, 0, 0, w, h)
        ink, name = th.on(th.accent), font_name(ctx.display, True)
        lines, size = fit_lines(d["title"], name, 84, w - 2 * self.rail, 3)
        draw_text(c, self.rail, h - 64, str(d["number"]).zfill(2), name, 16, ink)
        y = draw_lines(c, self.rail, 70 + len(lines) * size * 1.02 + (30 if d.get("subtitle") else 0), lines, name, size, ink, 1.02)
        if d.get("subtitle"):
            draw_text(c, self.rail, y - 14, d["subtitle"], font_name(ctx.body), fit_size(d["subtitle"], font_name(ctx.body), 14, w - 96), ink)


class Resume(Template):
    name = "resume"
    description = "Two-part CV: dark side column for contact and skills, main column for experience."
    best_for = "resumes, CVs, speaker profiles"
    theme = "ocean"
    margins = (232, 42, 46, 42)
    body_font = "Inter"
    heading_font = display_font = "Manrope"
    label_font = "Manrope"
    size = 9.5
    leading = 1.5
    h_sizes = (11.0, 10.4, 10.0, 9.5)
    para_after = 6.0
    radius = 4.0
    has_sidebar = True
    side = 198.0
    bullets = ("\u2022", "\u2013", "\u00b7")
    _pending: list = []

    def heading(self, ctx, text, level, number, show):
        size, th = self.h_sizes[level - 1] * ctx.k, ctx.theme
        if level > 1:
            return [ctx.para(text, ctx.label, size, "text", bold=True, leading=1.3, before=size * 0.6 * ctx.sp, after=size * 0.3 * ctx.sp)]
        label = upper(text)
        width = text_width(plain(label), font_name(ctx.heading, True), size) + 12

        def paint(c, w, h, first, last):
            if width < w - 20:
                stroke(c, th.accent, width, h / 2, w, h / 2, 1.0)

        return [Box([ctx.para(label, ctx.heading, size, "primary", bold=True, leading=1.3)], (0, 0, 0, 0), paint, before=size * 1.25 * ctx.sp, after=size * 0.75 * ctx.sp, splittable=False)]

    def profile(self, ctx, b):
        k = ctx.size
        parts = [ctx.para(b["name"], ctx.display, k * 3.0, "primary", bold=True, leading=1.1, after=k * 0.2)]
        if b.get("role"):
            parts.append(ctx.para(b["role"], ctx.label, k * 1.35, "secondary", leading=1.35, after=k * 0.7))
        if b.get("summary"):
            parts.append(ctx.para(b["summary"], None, k * 1.03, leading=1.55, after=k * 0.9))
        ctx.sidebars.insert(0, {"type": "_contact", "photo": b.get("photo"), "items": b.get("contact") or []})
        return parts

    def _side_theme(self, ctx):
        th = ctx.theme
        base = th.primary if not th.dark else th.surface
        ink = th.on(base)
        return replace(th, background=base, text=ink, primary=ink, secondary=mix(ink, base, 0.2), muted=mix(ink, base, 0.32), surface=mix(base, ink, 0.12), border=mix(base, ink, 0.25))

    def _side_flows(self, ctx):
        from ..components.business import contact_rows
        from ..components.media import Picture

        flows = []
        for block in ctx.sidebars:
            if block["type"] == "_contact":
                if block["photo"]:
                    picture, size = Picture(block["photo"]), 104.0
                    flows.append(Drawn(size, lambda c, w, h, p=picture: p.draw(c, 0, 0, size, size, "cover", size / 2), width=size, align="center", after=20))
                if block["items"]:
                    flows += self.heading(ctx, "Contact", 1, "", False)
                    flows += contact_rows(ctx, block["items"])
                    flows[-1].spaceAfter = ctx.size * 1.4
            else:
                flows += ctx.build([block], ctx.width)
        return flows

    def background(self, c, ctx, page):
        from ..renderer.flow import place

        saved = ctx.theme, ctx.width, ctx.depth
        ctx.theme = self._side_theme(ctx)
        fill(c, ctx.theme.background, 0, 0, self.side, ctx.page_height)
        fill(c, saved[0].accent, self.side, 0, 3, ctx.page_height)
        ctx.width, ctx.depth = self.side - 48, 1
        try:
            if page.number == 1 or getattr(self, "_for", None) is not ctx:
                self._for = ctx
                self._pending = self._side_flows(ctx)
            top = ctx.page_height - ctx.margins[2]
            placed, self._pending, _ = place(self._pending, ctx.width, top - 34)
            for flow, y, height in placed:
                flow.drawOn(c, 24, top - y - height)
        finally:
            ctx.theme, ctx.width, ctx.depth = saved

    def default_header(self, ctx):
        return {}

    def default_footer(self, ctx):
        return {"right": "{page}"}

    def draw_footer(self, c, ctx, page, parts):
        if ctx.doc.footer is True and page.number == 1:
            return
        self.running_line(c, ctx, 22, parts, font_name(ctx.label), 8 * ctx.k, ctx.theme.muted)
