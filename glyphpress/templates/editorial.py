"""Minimal, Modern, Academic and Magazine templates."""

from __future__ import annotations

from ..typography import _set_fill, _set_stroke
from .base import (Box, Columns, Drawn, Template, draw_icon, draw_lines, draw_text, fill, fit_lines, fit_size, font_name, gradient,
                   icon_name, mix, plain, prefixed, stroke, text_width, upper, wrap_text)


class Minimal(Template):
    name = "minimal"
    description = "Swiss-style page: light type, hairlines, wide left margin with side headings, no fills."
    best_for = "briefs, essays, design documents, one-pagers"
    theme = "mono"
    margins = (176, 60, 78, 74)
    heading_font = display_font = "Inter Light"
    size = 9.7
    leading = 1.68
    h_sizes = (29.0, 9.7, 9.7, 9.7)
    para_after = 10.0
    bullets = ("\u2013", "\u2013", "\u00b7")
    bullet_color = "muted"
    radius = 0.0
    bar_radius = 0.0
    chart_height = 150.0
    stat_height = 62.0
    toc_leader = "line"
    rail = 60.0

    def heading(self, ctx, text, level, number, show):
        from ..components.text import SideHead

        size = self.h_sizes[level - 1] * ctx.k
        text = prefixed(text, f"{number}  " if show else "")
        if level == 1:
            return [ctx.para(text, ctx.display, size, "text", leading=1.18, before=size * 0.9 * ctx.sp, after=size * 0.62 * ctx.sp)]
        side = ctx.margins[0] - self.rail - 18
        if level == 2 and ctx.depth == 0 and side > 60:
            head = SideHead(ctx.para(text, ctx.label, size, bold=True, leading=1.4), side, ctx.margins[0] - self.rail, ctx.theme.border)
            gap = Drawn(size * 1.7 * ctx.sp, lambda c, w, h: None)
            return [gap, head]
        return [ctx.para(text, ctx.label, size, "text", bold=True, leading=1.4, before=size * 0.8 * ctx.sp, after=size * 0.35 * ctx.sp)]

    def quote(self, ctx, text, author):
        parts = [ctx.para(text, ctx.display, ctx.size * 1.95, leading=1.38)]
        if author:
            parts.append(ctx.para(author, ctx.label, ctx.size * 0.9, "muted", before=ctx.size * 0.8))
        return [Box(parts, before=ctx.size * 1.6, after=ctx.size * 2.4 * ctx.sp)]

    def callout(self, ctx, text, title, kind, color, icon):
        size = ctx.size * 0.62
        body = ([ctx.para(title, ctx.label, ctx.size, bold=True, leading=1.4, after=2)] if title else []) + [ctx.para(text, None, ctx.size)]
        dot = Drawn(ctx.size * 1.15, lambda c, w, h: (_set_fill(c, color), c.circle(size / 2, size / 2, size / 2, stroke=0, fill=1)), width=size)
        row = Columns([[dot], body], [size, max(ctx.width - size - 12, 40)], 12)

        def paint(c, w, h, first, last):
            stroke(c, ctx.theme.border, 0, h, w, h)
            stroke(c, ctx.theme.border, 0, 0, w, 0)

        return [Box([row], (0, 0, 12, 12), paint, before=ctx.size * 0.5, after=ctx.size * 1.6 * ctx.sp)]

    def card_paint(self, ctx, color):
        def paint(c, w, h, first, last):
            _set_stroke(c, ctx.theme.border)
            c.setLineWidth(0.6)
            c.rect(0, 0, w, h, stroke=1, fill=0)

        return paint

    def stat(self, c, ctx, w, h, item, index):
        k, th = ctx.k, ctx.theme
        stroke(c, th.text, 0, h, w, h, 0.7)
        label, value = font_name(ctx.label), font_name(ctx.display)
        draw_text(c, 0, h - 31 * k, item["value"], value, fit_size(item["value"], value, 27 * k, w - 4), th.text)
        draw_text(c, 0, h - 45 * k, item["label"], label, fit_size(item["label"], label, 8.2 * k, w - 4), th.muted)
        extra = " ".join(str(v) for v in (item.get("change"), item.get("note")) if v)
        draw_text(c, 0, h - 57 * k, extra, label, fit_size(extra, label, 8.2 * k, w - 4), th.text)

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "head_fill": None, "head_color": th.muted, "zebra": None, "grid": "horizontal", "pad": (6, 6.4), "top_rule": 0.7, "head_rule": 0.7,
                "bottom_rule": 0.7, "rule_color": th.text, "flush": True, "highlight": th.surface}

    def default_header(self, ctx):
        return {}

    def draw_footer(self, c, ctx, page, parts):
        name = font_name(ctx.label)
        if ctx.doc.footer is True:
            draw_text(c, self.rail, 40, str(page.number), name, 8 * ctx.k, ctx.theme.text)
            self.running_line(c, ctx, 40, {"left": ctx.doc.title, "right": page.section if page.section != ctx.doc.title else ""}, name, 8 * ctx.k, ctx.theme.muted)
        else:
            self.running_line(c, ctx, 40, parts, name, 8 * ctx.k, ctx.theme.muted, self.rail)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        x, small = self.rail, font_name(ctx.label)
        _set_fill(c, th.accent)
        c.circle(w - x - 9, h - 72, 9, stroke=0, fill=1)
        draw_text(c, x, h - 75, d.get("label") or d.get("author") or "", small, 9.4, th.text)
        name = font_name(ctx.display)
        lines, size = fit_lines(d["title"] or "Untitled", name, 54, w - 2 * x, 4)
        if self.cover_image(c, d, x, h * 0.45, w - 2 * x, h * 0.42):
            top = h * 0.38
        else:
            top = 118 + len(lines) * size * 1.08 + 100
        y = draw_lines(c, x, top, lines, name, size, th.text, 1.08)
        if d.get("subtitle"):
            draw_lines(c, x, y - 16, wrap_text(d["subtitle"], small, 11, w * 0.55), small, 11, th.muted, 1.6)
        stroke(c, th.text, x, 72, w - x, 72, 0.6)
        self.running_line(c, ctx, 54, {"left": d.get("author"), "right": d.get("date")}, small, 9, th.text, x, w - x)

    def section(self, c, ctx, d):
        w, h, th, x = ctx.page_width, ctx.page_height, ctx.theme, self.rail
        name = font_name(ctx.display)
        stroke(c, th.text, x, h - 90, w - x, h - 90, 0.7)
        draw_text(c, x, h - 114, str(d["number"]), font_name(ctx.label), 10, th.muted)
        lines, size = fit_lines(d["title"], name, 44, w - ctx.margins[0] - x, 4)
        y = draw_lines(c, ctx.margins[0], h - 100, lines, name, size, th.text, 1.12)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, ctx.margins[0], y - 16, wrap_text(d["subtitle"], text, 11, w - ctx.margins[0] - x), text, 11, th.muted, 1.6)


class Modern(Template):
    name = "modern"
    description = "Product-style layout: geometric headings, gradients, rounded tinted cards and pill page numbers."
    best_for = "product reports, tech one-pagers, marketing summaries"
    theme = "cobalt"
    margins = (54, 54, 64, 66)
    heading_font = display_font = "Space Grotesk"
    h_sizes = (26.0, 16.0, 12.5, 10.5)
    radius = 11.0
    image_radius = 11.0
    chart_panel = True
    bar_radius = 4.0
    stat_height = 80.0
    bullets = ("\u25cf", "\u25cb", "\u2022")

    def heading(self, ctx, text, level, number, show):
        size, th = self.h_sizes[level - 1] * ctx.k, ctx.theme
        text = prefixed(text, f"{number}  " if show else "")
        if level == 1 and not ctx.depth:
            return [Box([ctx.para(text, ctx.heading, size, "text", bold=True, leading=1.16)], (17, 0, 0, size * 0.12),
                        lambda c, w, h, a, b: gradient(c, 0, 0, 6, h, [th.accent, th.primary], "vertical", 3), before=size * 0.7 * ctx.sp, after=size * 0.6 * ctx.sp, splittable=False)]
        if level == 2:
            return [Box([ctx.para(text, ctx.heading, size, "text", bold=True, leading=1.2)], (0, 0, 0, 7), lambda c, w, h, a, b: fill(c, th.accent, 0, 0, 24, 3, 1.5), before=size * 0.9 * ctx.sp, after=size * 0.55 * ctx.sp, splittable=False)]
        return [ctx.para(text, ctx.heading, size, "primary", bold=True, leading=1.25, before=size * 0.8 * ctx.sp, after=size * 0.35 * ctx.sp)]

    def quote(self, ctx, text, author):
        th = ctx.theme
        parts = [ctx.para(text, ctx.heading, ctx.size * 1.5, "primary", bold=True, leading=1.35)]
        if author:
            parts.append(ctx.para(author, ctx.label, ctx.size * 0.92, "muted", before=ctx.size * 0.7))

        def paint(c, w, h, first, last):
            fill(c, th.tint(th.primary, 0.93), 0, 0, w, h, self.radius if first and last else 0)
            if first:
                _set_fill(c, th.accent)
                c.circle(27, h - 27, 13, stroke=0, fill=1)
                draw_text(c, 27, h - 40, "\u201d", font_name(ctx.heading, True), 30, th.on(th.accent), "center")

        return [Box(parts, (54, 20, 18, 18), paint, before=ctx.size * 0.5, after=ctx.size * 1.6 * ctx.sp)]

    def callout(self, ctx, text, title, kind, color, icon):
        size = ctx.size * 2.7
        body = ([ctx.para(title, ctx.heading, ctx.size * 1.12, bold=True, leading=1.3, after=2)] if title else []) + [ctx.para(text, None, ctx.size * 0.97, leading=1.5)]

        def mark(c, w, h):
            fill(c, color, 0, 0, size, size, size / 2)
            draw_icon(c, icon_name(icon), size * 0.22, size * 0.22, size * 0.56, ctx.theme.on(color), 2.1)

        row = Columns([[Drawn(size, mark, width=size)], body], [size, max(ctx.width - size - 42, 40)], 13, valign="middle")
        return [Box([row], (14, 16, 13, 13), lambda c, w, h, a, b: fill(c, ctx.theme.tint(color, 0.90), 0, 0, w, h, self.radius), before=ctx.size * 1.3, after=ctx.size * 1.4 * ctx.sp, splittable=False)]

    def card_paint(self, ctx, color):
        def paint(c, w, h, first, last):
            fill(c, ctx.theme.surface, 0, 0, w, h, self.radius if first and last else 0)

        return paint

    def stat(self, c, ctx, w, h, item, index):
        th, k, pad = ctx.theme, ctx.k, 13 * ctx.k
        tone = th.series(index)
        fill(c, th.tint(tone, 0.88 if not th.dark else 0.8), 0, 0, w, h, self.radius)
        side = 21 * k
        if w > 100:
            fill(c, tone, w - pad - side + 3, h - pad - side + 5, side, side, side / 2)
            glyph = item.get("icon") or {"up": "trend-up", "down": "trend-down"}.get(item["trend"], "chart")
            draw_icon(c, glyph, w - pad - side + 3 + side * 0.22, h - pad - side + 5 + side * 0.22, side * 0.56, th.on(tone), 2.2)
        label, value = font_name(ctx.label), font_name(ctx.heading, True)
        room = w - 2 * pad - (side if w > 100 else 0)
        draw_text(c, pad, h - 21 * k, item["label"], label, fit_size(item["label"], label, 8.4 * k, room), mix(th.text, th.muted, 0.5))
        draw_text(c, pad, h - 49 * k, item["value"], value, fit_size(item["value"], value, 23 * k, w - 2 * pad), th.text)
        used = self.draw_change(c, ctx, pad, h - 66 * k, item, 8.2 * k)
        if item.get("note"):
            draw_text(c, pad, h - 66 * k - (12 * k if used else 0), item["note"], label, fit_size(item["note"], label, 7.6 * k, w - 2 * pad), th.muted)

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "head_fill": th.tint(th.primary, 0.88), "head_color": th.primary if not th.dark else th.text, "zebra": None, "grid": "horizontal", "pad": (10, 6.6), "radius": 9, "bottom_rule": 0}

    def progress_color(self, ctx, index):
        return ctx.theme.series(index)

    def background(self, c, ctx, page):
        gradient(c, 0, ctx.page_height - 6, ctx.page_width, 6, [ctx.theme.primary, ctx.theme.secondary, ctx.theme.accent], "horizontal")

    def default_header(self, ctx):
        return {"right": "{section}"}

    def default_footer(self, ctx):
        return {"left": "{title}", "right": "{page}"}

    def draw_footer(self, c, ctx, page, parts):
        name, right = font_name(ctx.label, True), ctx.page_width - ctx.margins[1]
        number = parts.get("right", "")
        if number:
            width = text_width(number, name, 8.4) + 20
            fill(c, ctx.theme.primary, right - width, 27, width, 18, 9)
            draw_text(c, right - width / 2, 33, number, name, 8.4, ctx.theme.on(ctx.theme.primary), "center")
        self.running_line(c, ctx, 33, {k: v for k, v in parts.items() if k != "right"}, font_name(ctx.label), 8.2 * ctx.k, ctx.theme.muted, x1=right - 60)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        start, end = (th.primary, th.secondary) if not th.dark else (th.surface, mix(th.surface, th.accent, 0.35))
        gradient(c, 0, 0, w, h, [mix(start, "#000000", 0.25), start, end])
        ink = th.on(start)
        c.saveState()
        _set_fill(c, ink)
        for x, y, r, a in ((w * 0.92, h * 0.80, 190, 0.08), (w * 0.70, h * 0.98, 130, 0.07), (w * 0.08, h * 0.12, 150, 0.05)):
            c.setFillAlpha(a)
            c.circle(x, y, r, stroke=0, fill=1)
        c.restoreState()
        fill(c, th.accent, w * 0.84, h * 0.62, 34, 34, 17)
        top = h * 0.50
        if self.cover_image(c, d, 54, h * 0.52, w - 108, h * 0.37, 20):
            top = h * 0.45
        label = d.get("label")
        if label:
            name = font_name(ctx.label, True)
            width = text_width(label, name, 9.5) + 26
            fill(c, ink, 54, top + 12, width, 23, 11.5, 0.18)
            draw_text(c, 67, top + 20, label, name, 9.5, ink)
        name = font_name(ctx.display, True)
        lines, size = fit_lines(d["title"] or "Untitled", name, 56, w - 118, 4)
        y = draw_lines(c, 54, top - 6, lines, name, size, ink, 1.04)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, 54, y - 14, wrap_text(d["subtitle"], text, 13.5, w * 0.68), text, 13.5, mix(ink, start, 0.18), 1.5)
        x, small = 54.0, font_name(ctx.label)
        for value in (d.get("author"), d.get("date")):
            if value:
                width = text_width(value, small, 9.4) + 26
                fill(c, ink, x, 50, width, 25, 12.5, 0.14)
                draw_text(c, x + 13, 58.8, value, small, 9.4, ink)
                x += width + 8

    def section(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        fill(c, th.surface, 0, 0, w, h)
        gradient(c, 54, h * 0.30, w - 108, h * 0.42, [th.primary, th.secondary] if not th.dark else [th.surface, th.accent], radius=24)
        ink, name = th.on(th.primary), font_name(ctx.display, True)
        draw_text(c, 84, h * 0.72 - 74, str(d["number"]).zfill(2), name, 44, mix(ink, th.primary, 0.45))
        lines, size = fit_lines(d["title"], name, 38, w - 176, 3)
        y = draw_lines(c, 84, h * 0.56, lines, name, size, ink, 1.1)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, 84, y - 12, wrap_text(d["subtitle"], text, 12, w - 200), text, 12, mix(ink, th.primary, 0.15), 1.5)


class Academic(Template):
    name = "academic"
    description = "Journal paper: justified Garamond, numbered sections, booktabs tables and numbered figures."
    best_for = "papers, theses, research reports, white papers"
    theme = "slate"
    margins = (88, 88, 84, 80)
    body_font = heading_font = display_font = label_font = "EB Garamond"
    size = 11.4
    leading = 1.36
    h_sizes = (16.5, 13.5, 12.0, 11.4)
    subtitle_italic = True
    caption_italic = False
    align = "justify"
    indent = 17.0
    para_after = 1.5
    lead_color = "text"
    numbered = True
    numbered_captions = True
    caption_above = True
    bullet_color = "text"
    toc_leader = "dots"
    radius = 0.0
    bar_radius = 0.0
    chart_height = 165.0

    def heading(self, ctx, text, level, number, show):
        size = self.h_sizes[level - 1] * ctx.k
        prefix = f"{number}\u2002" if show else ""
        return [ctx.para(prefixed(text, prefix), ctx.heading, size, "text", bold=level < 3, italic=level >= 3, leading=1.22, before=size * 1.15 * ctx.sp, after=size * 0.5 * ctx.sp)]

    def quote(self, ctx, text, author):
        parts = [ctx.para(text, None, ctx.size * 0.96, align="justify", leading=1.36)]
        if author:
            parts.append(ctx.para(f"\u2014 {author}", None, ctx.size * 0.92, "muted", align="right", before=3))
        return [Box(parts, (30, 30, 0, 0), before=ctx.size * 0.9, after=ctx.size * 1.2 * ctx.sp)]

    def callout(self, ctx, text, title, kind, color, icon):
        lead = f"{title or kind.capitalize()}. "
        content = [{"text": lead, "bold": True}, *text] if isinstance(text, list) else f"**{lead.strip()}** {text}"

        def paint(c, w, h, first, last):
            _set_stroke(c, ctx.theme.text)
            c.setLineWidth(0.5)
            c.rect(0, 0, w, h, stroke=1, fill=0)

        return [Box([ctx.para(content, None, ctx.size * 0.96, align="justify" if ctx.width > 260 else "left", leading=1.36)], (12, 12, 8, 9), paint, before=ctx.size * 0.8, after=ctx.size * 1.3 * ctx.sp)]

    def card_paint(self, ctx, color):
        def paint(c, w, h, first, last):
            stroke(c, ctx.theme.text, 0, h, w, h, 0.9)
            stroke(c, ctx.theme.text, 0, 0, w, 0, 0.9)

        return paint

    def stats(self, ctx, items, columns):
        """Summary statistics set as a small ruled table, not as cards."""
        rows = [items[i : i + columns] for i in range(0, len(items), columns)]
        out, k, th = [], ctx.k, ctx.theme
        italic, bold, plain_name = font_name(ctx.label, italic=True), font_name(ctx.label, True), font_name(ctx.label)
        for row in rows:
            def draw(c, w, h, row=row):
                cell = w / columns
                stroke(c, th.text, 0, h, w, h, 1.0)
                stroke(c, th.text, 0, h - 19 * k, w, h - 19 * k, 0.5)
                stroke(c, th.text, 0, 0, w, 0, 1.0)
                for i, item in enumerate(row):
                    x = (i + 0.5) * cell
                    draw_text(c, x, h - 13.5 * k, item["label"], italic, fit_size(item["label"], italic, 10 * k, cell - 8), th.text, "center")
                    draw_text(c, x, h - 36 * k, item["value"], bold, fit_size(item["value"], bold, 14.5 * k, cell - 8), th.text, "center")
                    extra = " ".join(str(v) for v in (item.get("change") and f"({item['change']})", item.get("note")) if v)
                    draw_text(c, x, h - 48 * k, extra, plain_name, fit_size(extra, plain_name, 8.8 * k, cell - 8), th.muted, "center")

            extra = any(i.get("change") or i.get("note") for i in row)
            out.append(Drawn((54 if extra else 44) * k, draw, before=ctx.size if not out else 0, after=8))
        out[-1].spaceAfter = ctx.size * 1.4 * ctx.sp
        return out

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "size": 10.2, "head_size": 10.2, "head_fill": None, "head_color": th.text, "zebra": None, "pad": (7, 3.0), "top_rule": 1.1, "head_rule": 0.55,
                "bottom_rule": 1.1, "rule_color": th.text, "highlight": th.surface}

    def figure_title(self, ctx, title, number):
        return [ctx.para(prefixed(title, f"**{number}**" if number else ""), ctx.label, ctx.size * 0.92, leading=1.35, before=ctx.size * 0.6, after=ctx.size * 0.5)]

    def toc_title(self, ctx, title):
        return [ctx.para(title, ctx.heading, 16.5 * ctx.k, bold=True, align="center", after=16)]

    def default_header(self, ctx):
        return {"left": "{author}", "right": "{title}"}

    def default_footer(self, ctx):
        return {"center": "{page}"}

    def draw_header(self, c, ctx, page, parts):
        if page.number == 1:
            return
        y = ctx.page_height - 52
        self.running_line(c, ctx, y, parts, font_name(ctx.label, italic=True), 9.6 * ctx.k, ctx.theme.text)
        stroke(c, ctx.theme.text, ctx.margins[0], y - 6, ctx.page_width - ctx.margins[1], y - 6, 0.4)

    def draw_footer(self, c, ctx, page, parts):
        self.running_line(c, ctx, 44, parts, font_name(ctx.label), 10 * ctx.k, ctx.theme.text)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        name, middle = font_name(ctx.display), w / 2
        if d.get("label"):
            draw_text(c, middle, h - 130, d["label"].upper(), name, 11, th.text, "center", 2)
        lines, size = fit_lines(d["title"] or "Untitled", name, 32, w - 170, 5)
        top = h * 0.68
        stroke(c, th.text, middle - 120, top + 24, middle + 120, top + 24, 1.2)
        stroke(c, th.text, middle - 120, top + 20.5, middle + 120, top + 20.5, 0.4)
        y = draw_lines(c, middle, top, lines, name, size, th.text, 1.2, "center")
        if d.get("subtitle"):
            italic = font_name(ctx.display, italic=True)
            y = draw_lines(c, middle, y - 10, wrap_text(d["subtitle"], italic, 15, w - 200), italic, 15, th.text, 1.35, "center")
        stroke(c, th.text, middle - 120, y - 16, middle + 120, y - 16, 0.4)
        stroke(c, th.text, middle - 120, y - 19.5, middle + 120, y - 19.5, 1.2)
        if d.get("author"):
            y = draw_lines(c, middle, y - 62, wrap_text(d["author"], name, 14, w - 200), name, 14, th.text, 1.3, "center")
        if d.get("image"):
            from ..components.media import Picture

            Picture(d["image"]).draw(c, middle - 90, 170, 180, 120)
        draw_text(c, middle, 110, d.get("date") or "", name, 12, th.text, "center")

    def section(self, c, ctx, d):
        w, h, th, name = ctx.page_width, ctx.page_height, ctx.theme, font_name(ctx.display)
        draw_text(c, w / 2, h * 0.64, f"Part {d['number']}", font_name(ctx.display, italic=True), 17, th.text, "center")
        lines, size = fit_lines(d["title"], name, 30, w - 180, 4)
        y = draw_lines(c, w / 2, h * 0.61, lines, name, size, th.text, 1.2, "center")
        stroke(c, th.text, w / 2 - 40, y - 12, w / 2 + 40, y - 12, 0.6)
        if d.get("subtitle"):
            draw_lines(c, w / 2, y - 28, wrap_text(d["subtitle"], name, 13, w - 220), name, 13, th.text, 1.35, "center")


class Magazine(Template):
    name = "magazine"
    description = "Two-column feature layout: headline openers across the page, drop caps, column rules and pull quotes."
    best_for = "feature articles, newsletters, storytelling"
    theme = "ember"
    margins = (46, 46, 58, 64)
    columns = 2
    gutter = 26.0
    body_font = "Newsreader"
    heading_font = display_font = "Fraunces"
    label_font = "Archivo Narrow"
    size = 10.6
    leading = 1.42
    h_sizes = (40.0, 16.0, 10.5, 10.5)
    align = "justify"
    indent = 13.0
    para_after = 1.5
    lead_color = "text"
    drop_caps = True
    images_full = True
    caption_italic = True
    caption_font = "Newsreader"
    radius = 0.0
    bar_radius = 0.0
    chart_height = 160.0
    toc_leader = "line"

    def opens(self, block):
        return block.get("level", 1) == 1

    def _headline(self, ctx, block):
        width = ctx.frame_width
        name = font_name(ctx.display, True)
        return fit_lines(plain(block["text"]), name, self.h_sizes[0] * ctx.k, width, 3, 20)

    def opener_height(self, ctx, block):
        lines, size = self._headline(ctx, block)
        return len(lines) * size * 1.06 + 44

    def opener(self, c, ctx, block):
        th, x = ctx.theme, ctx.margins[0]
        top = ctx.page_height - ctx.margins[2]
        fill(c, th.text, x, top - 4, ctx.frame_width, 4)
        fill(c, th.accent, x, top - 4, 74, 4)
        lines, size = self._headline(ctx, block)
        draw_lines(c, x, top - 20, lines, font_name(ctx.display, True), size, th.primary, 1.06)

    def heading(self, ctx, text, level, number, show):
        size = self.h_sizes[level - 1] * ctx.k
        text = prefixed(text, f"{number}  " if show else "")
        if level == 1:
            size = 24 * ctx.k
        if level < 3:
            return [ctx.para(text, ctx.heading, size, "text", bold=True, leading=1.14, before=size * 0.9 * ctx.sp, after=size * 0.45 * ctx.sp)]
        return [ctx.para(upper(text), ctx.label, size, "secondary", bold=True, leading=1.25, before=size * 1.0 * ctx.sp, after=size * 0.35 * ctx.sp)]

    def quote(self, ctx, text, author):
        parts = [ctx.para(text, ctx.display, ctx.size * 1.95, "secondary", italic=True, leading=1.22)]
        if author:
            parts.append(ctx.para(author.upper(), ctx.label, ctx.size * 0.82, bold=True, before=ctx.size * 0.8))

        def paint(c, w, h, first, last):
            fill(c, ctx.theme.text, 0, h - 3, w, 3)
            fill(c, ctx.theme.text, 0, 0, w, 0.7)

        return [Box(parts, (0, 0, 14, 12), paint, before=ctx.size * 1.2, after=ctx.size * 1.5 * ctx.sp, splittable=False)]

    def callout(self, ctx, text, title, kind, color, icon):
        th = ctx.theme
        base = th.primary if not th.dark else th.surface
        ink = th.on(base)
        parts = [ctx.para((title or "").upper(), ctx.label, ctx.size * 0.95, th.accent, bold=True, leading=1.3, after=4)] if title else []
        parts.append(ctx.para(text, ctx.label, ctx.size * 1.02, ink, leading=1.42, link=th.accent))
        return [Box(parts, (14, 14, 13, 14), lambda c, w, h, a, b: fill(c, base, 0, 0, w, h), before=ctx.size * 0.8, after=ctx.size * 1.4 * ctx.sp)]

    def stats(self, ctx, items, columns):
        per_row = 1 if ctx.width < 330 else 2
        k, th = ctx.k, ctx.theme
        value, label, small = font_name(ctx.display, True), font_name(ctx.label, True), font_name(ctx.label)
        out = []
        for start in range(0, len(items), per_row):
            row = items[start : start + per_row]

            def draw(c, w, h, row=row, first=start == 0):
                cell = w / per_row
                for i, item in enumerate(row):
                    x, inner = i * cell, cell - (12 if per_row > 1 else 0)
                    stroke(c, th.text, x, h - 0.5, x + inner, h - 0.5, 1.6 if first else 0.5)
                    size = fit_size(item["value"], value, 29 * k, inner * 0.56)
                    used = draw_text(c, x, h - 33 * k, item["value"], value, size, th.secondary)
                    left = x + used + 12
                    draw_text(c, left, h - 20 * k, item["label"], label, fit_size(item["label"], label, 9.4 * k, inner - used - 12), th.text)
                    note = " \u00b7 ".join(str(v) for v in (item.get("change"), item.get("note")) if v)
                    draw_text(c, left, h - 32 * k, note, small, fit_size(note, small, 8.6 * k, inner - used - 12), th.muted)

            out.append(Drawn(44 * k, draw))
        out[0].spaceBefore = ctx.size * 0.8
        out[-1].spaceAfter = ctx.size * 1.2 * ctx.sp
        return out

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "size": 9.2, "head_size": 8.4, "head_fill": None, "head_color": th.secondary, "head_upper": True, "zebra": None, "grid": "horizontal", "pad": (5, 4.4),
                "top_rule": 2.6, "bottom_rule": 0.7, "rule_color": th.text, "flush": True}

    def background(self, c, ctx, page):
        if page.kind == "body" and self.columns == 2:
            x = ctx.margins[0] + ctx.width + self.gutter / 2
            stroke(c, ctx.theme.border, x, ctx.margins[3], x, ctx.page_height - ctx.margins[2], 0.6)

    def default_header(self, ctx):
        return {}

    def draw_footer(self, c, ctx, page, parts):
        if ctx.doc.footer is not True:
            return super().draw_footer(c, ctx, page, parts)
        even = page.number % 2 == 0
        left, right = ctx.margins[0], ctx.page_width - ctx.margins[1]
        number, name = str(page.number), font_name(ctx.display, True)
        fill(c, ctx.theme.text, left if even else right - 22, 48, 22, 2.4)
        draw_text(c, left if even else right, 32, number, name, 12, ctx.theme.text, "left" if even else "right")
        gap = text_width(number, name, 12) + 10
        draw_text(c, left + gap if even else right - gap, 32.6, ctx.doc.title.upper(), font_name(ctx.label), 8 * ctx.k, ctx.theme.muted, "left" if even else "right", 0.6)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        base = th.primary if not th.dark else th.surface
        ink = th.on(base)
        fill(c, base, 0, 0, w, h)
        if self.cover_image(c, d, 0, 0, w, h):
            ink = "#ffffff"
            for i in range(24):
                fill(c, "#000000", 0, i * h * 0.022, w, h * 0.022, alpha=0.70 * (1 - i / 24))
                fill(c, "#000000", 0, h - (i + 1) * h * 0.012, w, h * 0.012, alpha=0.45 * (1 - i / 24))
        else:
            _set_fill(c, th.accent)
            c.circle(w * 0.70, h * 0.50, w * 0.40, stroke=0, fill=1)
            _set_fill(c, th.secondary)
            c.circle(w * 0.20, h * 0.36, w * 0.17, stroke=0, fill=1)
        name = font_name(ctx.display, True)
        masthead = d.get("label") or ctx.doc.author or "The Review"
        size = min(110, 72 * (w - 92) / max(text_width(masthead, name, 72), 1))
        draw_text(c, w / 2, h - 46 - size * 0.74, masthead, name, size, ink, "center")
        y = h - 62 - size * 0.80
        stroke(c, ink, 46, y, w - 46, y, 0.8)
        self.running_line(c, ctx, y - 15, {"left": d.get("date"), "right": d.get("author") if d.get("author") != masthead else ""}, font_name(ctx.label, True), 9.4, ink, 46, w - 46)
        lines, size = fit_lines(d["title"] or "Untitled", name, 50, w * 0.80, 4)
        top = 96 + len(lines) * size * 1.04 + (46 if d.get("subtitle") else 0)
        y = draw_lines(c, 46, top, lines, name, size, ink, 1.04)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, 46, y - 10, wrap_text(d["subtitle"], text, 14, w * 0.72)[:3], text, 14, ink, 1.35)

    def section(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        fill(c, th.accent, 0, 0, w, h)
        ink, name = th.on(th.accent), font_name(ctx.display, True)
        draw_text(c, 40, h * 0.60, str(d["number"]), name, 230, mix(th.accent, ink, 0.20))
        fill(c, ink, 46, h * 0.50, w - 92, 5)
        lines, size = fit_lines(d["title"], name, 54, w - 92, 3)
        y = draw_lines(c, 46, h * 0.47, lines, name, size, ink, 1.04)
        if d.get("subtitle"):
            text = font_name(ctx.body, italic=True)
            draw_lines(c, 46, y - 12, wrap_text(d["subtitle"], text, 16, w - 160), text, 16, ink, 1.35)
