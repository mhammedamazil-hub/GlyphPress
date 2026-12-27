"""Executive, Financial, Business Proposal and Invoice templates."""

from __future__ import annotations

from ..typography import _set_fill, _set_stroke
from .base import (Box, Columns, Drawn, Template, draw_icon, draw_lines, draw_text, fill, fit_lines, fit_size, font_name, icon_name,
                   mix, prefixed, stroke, text_width, upper, wrap_text)


class Executive(Template):
    name = "executive"
    description = "Boardroom report: serif display headings, gold rules, dark cover, calm spacing."
    best_for = "annual reports, strategy papers, board packs"
    theme = "midnight"
    margins = (64, 64, 86, 70)
    heading_font = display_font = "Newsreader Display"
    h_sizes = (27.0, 17.0, 11.0, 10.0)
    subtitle_font = "Newsreader"
    toc_leader = "line"
    radius = 2.0
    stat_height = 74.0
    bar_radius = 1.0

    def heading(self, ctx, text, level, number, show):
        size = self.h_sizes[level - 1] * ctx.k
        text = prefixed(text, f"{number}  " if show else "")
        if level == 1:
            rule = Drawn(9, lambda c, w, h: fill(c, ctx.theme.accent, 0, 5, 34, 2.4), before=size * 0.8 * ctx.sp)
            return [rule, ctx.para(text, ctx.heading, size, "primary", leading=1.16, after=size * 0.5 * ctx.sp)]
        if level == 2:
            return [ctx.para(text, ctx.heading, size, "primary", leading=1.2, before=size * 0.9 * ctx.sp, after=size * 0.42 * ctx.sp)]
        return [ctx.para(upper(text) if level == 3 else text, ctx.label, size * (0.86 if level == 3 else 1), "secondary", bold=True, leading=1.3, before=size * ctx.sp, after=size * 0.4 * ctx.sp)]

    def quote(self, ctx, text, author):
        mark = Drawn(17, lambda c, w, h: draw_text(c, w / 2, -12, "\u201c", font_name(ctx.display), 48, ctx.theme.accent, "center"))
        parts = [mark, ctx.para(text, ctx.display, ctx.size * 1.75, "primary", italic=True, align="center", leading=1.36)]
        if author:
            parts.append(ctx.para(author, ctx.label, ctx.size * 0.88, "muted", align="center", before=ctx.size * 0.8))
        return [Box(parts, (42, 42, 8, 6), before=ctx.size * 0.6, after=ctx.size * 1.8 * ctx.sp, splittable=False)]

    def stat(self, c, ctx, w, h, item, index):
        th, k, pad = ctx.theme, ctx.k, 11 * ctx.k
        _set_stroke(c, th.border)
        _set_fill(c, th.background)
        c.setLineWidth(0.7)
        c.rect(0, 0, w, h, stroke=1, fill=1)
        fill(c, th.accent, 0, h - 2.6, w, 2.6)
        label, value = font_name(ctx.label), font_name(ctx.display)
        draw_text(c, pad, h - 19 * k, item["label"], label, fit_size(item["label"], label, 8 * k, w - 2 * pad), th.muted)
        draw_text(c, pad, h - 45 * k, item["value"], value, fit_size(item["value"], value, 25 * k, w - 2 * pad), th.primary)
        used = self.draw_change(c, ctx, pad, h - 62 * k, item, 8 * k)
        if item.get("note"):
            draw_text(c, pad, h - 62 * k - (12 * k if used else 0), item["note"], label, fit_size(item["note"], label, 7.4 * k, w - 2 * pad), th.muted)

    def figure_title(self, ctx, title, number):
        return [ctx.para(prefixed(title, number), ctx.heading, ctx.size * 1.3, "primary", leading=1.3, before=ctx.size * 0.5, after=ctx.size * 0.8)]

    def draw_header(self, c, ctx, page, parts):
        y = ctx.page_height - 44
        self.running_line(c, ctx, y, parts, font_name(ctx.label), 7.8 * ctx.k, ctx.theme.muted)
        stroke(c, ctx.theme.border, ctx.margins[0], y - 9, ctx.page_width - ctx.margins[1], y - 9, 0.6)

    def draw_footer(self, c, ctx, page, parts):
        right = ctx.page_width - ctx.margins[1]
        self.running_line(c, ctx, 34, parts, font_name(ctx.label), 8 * ctx.k, ctx.theme.muted, x1=right - 10)
        fill(c, ctx.theme.accent, right - 4, 34, 4, 5.6)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        base = th.primary if not th.dark else th.surface
        ink = th.on(base)
        fill(c, base, 0, 0, w, h)
        if d.get("image"):
            self.cover_image(c, d, 0, h * 0.52, w, h * 0.48)
            fill(c, base, 0, h * 0.52, w, h * 0.48, alpha=0.35)
            fill(c, th.accent, 0, h * 0.52 - 3, w, 3)
            top = h * 0.44
        else:
            c.saveState()
            _set_stroke(c, th.accent)
            c.setLineWidth(0.7)
            for i in range(15):
                c.setStrokeAlpha(0.75 - i * 0.045)
                c.circle(w + 20, h + 10, 90 + i * 24, stroke=1, fill=0)
            c.restoreState()
            top = h * 0.56
        name, x = font_name(ctx.display), 64
        label = (d.get("label") or "").upper()
        if label:
            draw_text(c, x, top + 26, label, font_name(ctx.label, True), 8.6, th.accent, tracking=2.2)
        lines, size = fit_lines(d["title"] or "Untitled", name, 50, w * 0.74, 4)
        y = draw_lines(c, x, top, lines, name, size, ink, 1.08)
        fill(c, th.accent, x, y - 16, 46, 2.6)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, x, y - 34, wrap_text(d["subtitle"], text, 13, w * 0.62), text, 13, mix(ink, base, 0.25), 1.5)
        stroke(c, ink, x, 74, w - x, 74, 0.5, 0.35)
        self.running_line(c, ctx, 52, {"left": d.get("author"), "right": d.get("date")}, font_name(ctx.label), 9.4, mix(ink, base, 0.2), x, w - x)

    def section(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        band = w * 0.36
        fill(c, th.primary if not th.dark else th.surface, 0, 0, band, h)
        draw_text(c, band - 26, h * 0.52, str(d["number"]).zfill(2), font_name(ctx.display), 92, th.accent, "right")
        x, name = band + 38, font_name(ctx.display)
        lines, size = fit_lines(d["title"], name, 36, w - x - 50, 4)
        y = draw_lines(c, x, h * 0.52 + 70, lines, name, size, th.primary, 1.12)
        fill(c, th.accent, x, y - 12, 34, 2.4)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            draw_lines(c, x, y - 30, wrap_text(d["subtitle"], text, 11.5, w - x - 60), text, 11.5, th.muted, 1.55)


class Financial(Template):
    name = "financial"
    description = "Dense analyst sheet: narrow type, tabular figures, ruled strips and full-width section bars."
    best_for = "financial statements, investor updates, data-heavy reports"
    theme = "forest"
    margins = (42, 42, 72, 54)
    body_font = label_font = "Archivo Narrow"
    heading_font = display_font = "Archivo ExtraBold"
    size = 9.6
    leading = 1.42
    h_sizes = (11.5, 12.0, 10.4, 9.6)
    para_after = 6.0
    bullets = ("\u25aa", "\u2013", "\u00b7")
    radius = 0.0
    card_pad = 10.0
    chart_panel = True
    chart_height = 150.0
    bar_radius = 0.0
    uses_total = True
    toc_leader = "dots"

    def heading(self, ctx, text, level, number, show):
        size, th = self.h_sizes[level - 1] * ctx.k, ctx.theme
        text = prefixed(text, f"{number}  " if show else "")
        if level == 1:
            ink = th.on(th.primary)
            return [Box([ctx.para(upper(text), ctx.heading, size, ink, leading=1.25)], (9, 9, 5, 6), lambda c, w, h, a, b: fill(c, th.primary, 0, 0, w, h), before=size * 1.1 * ctx.sp, after=size * 0.8 * ctx.sp, splittable=False)]
        if level == 2:
            return [Box([ctx.para(text, ctx.label, size, "primary", bold=True, leading=1.25)], (0, 0, 0, 4), lambda c, w, h, a, b: fill(c, th.primary, 0, 0, w, 1.1), before=size * 0.9 * ctx.sp, after=size * 0.6 * ctx.sp, splittable=False)]
        return [ctx.para(text, ctx.label, size, "secondary", bold=True, leading=1.3, before=size * 0.7 * ctx.sp, after=size * 0.3 * ctx.sp)]

    def stats(self, ctx, items, columns):
        th, k = ctx.theme, ctx.k
        rows = [items[i : i + columns] for i in range(0, len(items), columns)]
        out = []
        label, value = font_name(ctx.label), font_name(ctx.label, True)
        for row in rows:
            def draw(c, w, h, row=row):
                cell = w / columns
                _set_stroke(c, th.border)
                c.setLineWidth(0.7)
                c.rect(0, 0, w, h, stroke=1, fill=0)
                fill(c, th.primary, 0, h - 1.8, w, 1.8)
                for i, item in enumerate(row):
                    x = i * cell + 9
                    if i:
                        stroke(c, th.border, i * cell, 6, i * cell, h - 8, 0.6)
                    draw_text(c, x, h - 15 * k, item["label"].upper(), label, fit_size(item["label"].upper(), label, 7.2 * k, cell - 16), th.muted)
                    draw_text(c, x, h - 34 * k, item["value"], value, fit_size(item["value"], value, 18 * k, cell - 16), th.text)
                    used = self.draw_change(c, ctx, x, h - 47 * k, item, 8 * k)
                    if item.get("note"):
                        draw_text(c, x + (used + 6 if used else 0), h - 47 * k, item["note"], label, fit_size(item["note"], label, 7.6 * k, max(cell - 20 - used, 20)), th.muted)

            out.append(Drawn(55 * k, draw, before=ctx.size if not out else 0, after=5))
        out[-1].spaceAfter = ctx.size * 1.3 * ctx.sp
        return out

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "size": 8.9, "head_size": 8.4, "head_fill": th.tint(th.primary, 0.86), "head_color": th.primary, "head_upper": True, "zebra": None,
                "grid": "horizontal", "pad": (6, 3.4), "top_rule": 1.4, "head_rule": 0.8, "bottom_rule": 1.4}

    def callout(self, ctx, text, title, kind, color, icon):
        tag = (title or kind).upper()
        name = font_name(ctx.label, True)
        size = 7.8 * ctx.k

        def paint(c, w, h, first, last):
            _set_stroke(c, color)
            c.setLineWidth(0.8)
            c.rect(0, 0, w, h - size * 0.7, stroke=1, fill=0)
            if first:
                fill(c, color, 9, h - size * 1.5, text_width(tag, name, size) + 12, size * 1.6)
                draw_text(c, 15, h - size * 1.08, tag, name, size, ctx.theme.on(color))

        return [Box([ctx.para(text, None, ctx.size, leading=1.42)], (11, 11, size * 1.9 + 4, 9), paint, before=ctx.size * 0.5, after=ctx.size * 1.2 * ctx.sp)]

    def quote(self, ctx, text, author):
        parts = [ctx.para(text, ctx.label, ctx.size * 1.25, "primary", bold=True, leading=1.35)]
        if author:
            parts.append(ctx.para(author, ctx.label, ctx.size * 0.9, "muted", before=4))
        return [Box(parts, (0, 0, 8, 8), lambda c, w, h, a, b: (stroke(c, ctx.theme.primary, 0, h, w, h, 1.2), stroke(c, ctx.theme.primary, 0, 0, w, 0, 0.5)), before=6, after=ctx.size * 1.3 * ctx.sp)]

    def panel(self, ctx):
        def paint(c, w, h, first, last):
            _set_stroke(c, ctx.theme.border)
            c.setLineWidth(0.7)
            c.rect(0, 0, w, h, stroke=1, fill=0)
            fill(c, ctx.theme.secondary, 0, h - 1.8, 42, 1.8)

        return (10, 10, 9, 9), paint

    def default_header(self, ctx):
        return {"left": "{title}", "center": "{section}", "right": "{date}"}

    def default_footer(self, ctx):
        return {"left": "{author}", "right": "Page {page} of {total}"}

    def draw_header(self, c, ctx, page, parts):
        left, right, top = ctx.margins[0], ctx.page_width - ctx.margins[1], ctx.page_height
        fill(c, ctx.theme.primary, left, top - 30, right - left, 3)
        self.running_line(c, ctx, top - 44, parts, font_name(ctx.label, True), 8.2 * ctx.k, ctx.theme.text)
        stroke(c, ctx.theme.border, left, top - 51, right, top - 51, 0.6)

    def draw_footer(self, c, ctx, page, parts):
        stroke(c, ctx.theme.border, ctx.margins[0], 38, ctx.page_width - ctx.margins[1], 38, 0.6)
        self.running_line(c, ctx, 26, parts, font_name(ctx.label), 7.8 * ctx.k, ctx.theme.muted)

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        split = h * 0.44
        base = th.primary if not th.dark else th.surface
        fill(c, base, 0, split, w, h - split)
        if not self.cover_image(c, d, 0, split, w, h - split):
            ink = th.on(base)
            heights = [0.18, 0.24, 0.21, 0.31, 0.29, 0.38, 0.35, 0.46, 0.52, 0.49, 0.61, 0.70]
            step = w / len(heights)
            for i in range(1, 9):
                stroke(c, ink, 0, split + (h - split) * i / 9, w, split + (h - split) * i / 9, 0.4, 0.14)
            for i, v in enumerate(heights):
                fill(c, mix(base, ink, 0.16 + 0.02 * i), i * step + step * 0.18, split, step * 0.64, (h - split) * v)
            c.saveState()
            _set_stroke(c, th.accent)
            c.setLineWidth(2.4)
            c.setLineJoin(1)
            path = c.beginPath()
            for i, v in enumerate(heights):
                point = (i * step + step / 2, split + (h - split) * (v + 0.09))
                path.lineTo(*point) if i else path.moveTo(*point)
            c.drawPath(path, stroke=1, fill=0)
            c.restoreState()
        if d.get("label"):
            text, name = d["label"].upper(), font_name(ctx.label, True)
            fill(c, th.accent, 42, h - 64, text_width(text, name, 10) + 20, 22)
            draw_text(c, 52, h - 56.5, text, name, 10, th.on(th.accent))
        name = font_name(ctx.display)
        lines, size = fit_lines(d["title"] or "Untitled", name, 38, w - 84, 3)
        y = draw_lines(c, 42, split - 34, lines, name, size, th.primary, 1.1)
        if d.get("subtitle"):
            text = font_name(ctx.body)
            y = draw_lines(c, 42, y - 10, wrap_text(d["subtitle"], text, 14, w - 120)[:4], text, 14, th.muted, 1.4)
        cells = [(k, v) for k, v in (("Prepared by", d.get("author")), ("Date", d.get("date"))) if v]
        fill(c, th.primary, 42, 92, w - 84, 1.6)
        for i, (k, v) in enumerate(cells):
            x = 42 + i * (w - 84) / max(len(cells), 1)
            draw_text(c, x, 74, k.upper(), font_name(ctx.label), 7.8, th.muted)
            draw_text(c, x, 57, v, font_name(ctx.label, True), 12, th.text)


class Proposal(Template):
    name = "proposal"
    description = "Client proposal: split cover, coloured spine, oversized section numerals and warm serif headings."
    best_for = "business proposals, statements of work, pitches"
    theme = "sand"
    margins = (92, 56, 66, 64)
    heading_font = display_font = "Source Serif 4"
    h_sizes = (23.0, 15.5, 11.0, 10.0)
    subtitle_font = "Source Serif 4"
    subtitle_italic = True
    radius = 5.0
    toc_leader = "dots"
    bullets = ("\u2192", "\u2013", "\u00b7")
    image_radius = 4.0
    stat_height = 66.0

    def heading(self, ctx, text, level, number, show):
        size, th = self.h_sizes[level - 1] * ctx.k, ctx.theme
        if level == 1 and number and ctx.depth == 0:
            numeral = number.zfill(2) if number.isdigit() else number
            wide = text_width(numeral, font_name(ctx.display), size * 1.7) + 4
            mark = Drawn(size * 1.5, lambda c, w, h: draw_text(c, 0, h * 0.16, numeral, font_name(ctx.display), size * 1.7, th.accent), width=wide)
            row = Columns([[mark], [ctx.para(text, ctx.heading, size, "primary", bold=True, leading=1.18)]], [wide, max(ctx.width - wide - 14, 60)], 14, valign="middle")
            return [Box([row], (0, 0, 0, 9), lambda c, w, h, a, b: (fill(c, th.border, 0, 0, w, 0.8), fill(c, th.accent, 0, -0.6, 58, 2)), before=size * ctx.sp, after=size * 0.6 * ctx.sp, splittable=False)]
        text = prefixed(text, f"{number}  " if show else "")
        family = ctx.heading if level < 3 else ctx.label
        return [ctx.para(text, family, size, "primary" if level < 3 else "secondary", bold=True, leading=1.24, before=size * 0.85 * ctx.sp, after=size * 0.42 * ctx.sp)]

    def stats(self, ctx, items, columns):
        th, k = ctx.theme, ctx.k
        base = th.primary if not th.dark else th.surface
        ink, value, label = th.on(base), font_name(ctx.display, True), font_name(ctx.label)
        out = []
        for start in range(0, len(items), columns):
            row = items[start : start + columns]

            def draw(c, w, h, row=row):
                fill(c, base, 0, 0, w, h, self.radius)
                cell = w / columns
                for i, item in enumerate(row):
                    x = i * cell + cell / 2
                    if i:
                        stroke(c, ink, i * cell, h * 0.24, i * cell, h * 0.76, 0.6, 0.35)
                    draw_text(c, x, h - 32 * k, item["value"], value, fit_size(item["value"], value, 22 * k, cell - 16), ink, "center")
                    draw_text(c, x, h - 46 * k, item["label"], label, fit_size(item["label"], label, 8.2 * k, cell - 14), mix(ink, base, 0.22), "center")
                    extra = " \u00b7 ".join(str(v) for v in (item.get("change"), item.get("note")) if v)
                    if extra:
                        draw_text(c, x, h - 58.5 * k, extra, label, fit_size(extra, label, 7.6 * k, cell - 14), mix(th.accent, ink, 0.45), "center")

            out.append(Drawn(self.stat_height * k, draw, before=ctx.size * 1.4 if not out else 0, after=6))
        out[-1].spaceAfter = ctx.size * 1.6 * ctx.sp
        return out

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "head_fill": None, "head_color": th.primary, "zebra": None, "grid": "horizontal", "head_rule": 1.7, "rule_color": th.accent,
                "bottom_rule": 0, "pad": (8, 6.4), "total_fill": th.accent}

    def callout(self, ctx, text, title, kind, color, icon):
        size = ctx.size * 1.9
        parts = [ctx.para(title, ctx.heading, ctx.size * 1.15, "primary", bold=True, leading=1.3, after=3)] if title else []
        parts.append(ctx.para(text, None, ctx.size * 0.97, leading=1.5))
        row = Columns([[Drawn(size, lambda c, w, h: draw_icon(c, icon_name(icon), 0, 0, size, color), width=size)], parts], [size, max(ctx.width - size - 44, 40)], 12)

        def paint(c, w, h, first, last):
            _set_fill(c, ctx.theme.surface)
            _set_stroke(c, color)
            c.setLineWidth(0.9)
            c.setDash(4, 3)
            c.roundRect(0, 0, w, h, self.radius, stroke=1, fill=1)

        return [Box([row], (16, 16, 13, 13), paint, before=ctx.size * 0.4, after=ctx.size * 1.4 * ctx.sp, splittable=False)]

    def background(self, c, ctx, page):
        th = ctx.theme
        base = th.primary if not th.dark else th.surface
        fill(c, base, 0, 0, 34, ctx.page_height)
        fill(c, th.accent, 34, 0, 3, ctx.page_height)
        if ctx.doc.title:
            name = font_name(ctx.label)
            c.saveState()
            c.translate(20.5, 64)
            c.rotate(90)
            draw_text(c, 0, 0, ctx.doc.title, name, fit_size(ctx.doc.title, name, 8, ctx.page_height - 130), th.on(base), tracking=0.4)
            c.restoreState()

    def default_header(self, ctx):
        return {}

    def default_footer(self, ctx):
        return {"left": "{author}", "center": "{date}", "right": "{page}"}

    def cover(self, c, ctx, d):
        w, h, th = ctx.page_width, ctx.page_height, ctx.theme
        band = w * 0.36
        base = th.primary if not th.dark else th.surface
        ink = th.on(base)
        fill(c, base, 0, 0, band, h)
        fill(c, th.accent, band, 0, 5, h)
        x, room = band + 40, w - band - 78
        if not self.cover_image(c, d, band + 5, 0, w - band - 5, h * 0.36):
            c.saveState()
            _set_fill(c, th.surface)
            path = c.beginPath()
            path.moveTo(band + 5, 0)
            path.lineTo(w, 0)
            path.lineTo(w, h * 0.36)
            path.close()
            c.drawPath(path, stroke=0, fill=1)
            _set_fill(c, th.accent)
            c.setFillAlpha(0.85)
            path = c.beginPath()
            path.moveTo(w - 120, 0)
            path.lineTo(w, 0)
            path.lineTo(w, 110)
            path.close()
            c.drawPath(path, stroke=0, fill=1)
            c.restoreState()
        name = font_name(ctx.display, True)
        lines, size = fit_lines(d["title"] or "Untitled", name, 42, room, 5)
        y = draw_lines(c, x, h * 0.80, lines, name, size, th.primary, 1.12)
        if d.get("subtitle"):
            text = font_name(ctx.display, italic=True)
            draw_lines(c, x, y - 14, wrap_text(d["subtitle"], text, 14, room), text, 14, th.muted, 1.45)
        name = font_name(ctx.label, True)
        label = d.get("label") or "Proposal"
        draw_text(c, 32, h * 0.80 - 9, label.upper(), name, fit_size(label.upper(), name, 10, band - 80), th.accent, tracking=2)
        y = 118
        for key, value in (("Prepared by", d.get("author")), ("Date", d.get("date"))):
            if value:
                draw_text(c, 32, y, key, font_name(ctx.label), 8.4, mix(ink, base, 0.35))
                draw_text(c, 32, y - 15, value, name, fit_size(value, name, 11, band - 56), ink)
                y -= 42


class Invoice(Template):
    name = "invoice"
    description = "Letterhead with calculated totals, amount-due panel and payment details."
    best_for = "invoices, receipts, quotes, statements"
    theme = "slate"
    margins = (50, 50, 62, 62)
    size = 9.8
    h_sizes = (18.0, 13.0, 11.0, 10.0)
    radius = 6.0
    uses_total = True
    stat_height = 60.0

    def heading(self, ctx, text, level, number, show):
        size = self.h_sizes[level - 1] * ctx.k
        return [ctx.para(prefixed(text, f"{number}  " if show else ""), ctx.heading, size, "primary", bold=True, leading=1.25, before=size * 0.7 * ctx.sp, after=size * 0.45 * ctx.sp)]

    def table_look(self, ctx):
        th = ctx.theme
        return {**super().table_look(ctx), "size": 9.4, "head_fill": None, "head_color": th.muted, "head_upper": True, "head_size": 7.8, "zebra": None, "grid": "horizontal",
                "head_rule": 1.2, "bottom_rule": 1.2, "pad": (6, 7)}

    def stat(self, c, ctx, w, h, item, index):
        _set_stroke(c, ctx.theme.border)
        c.setLineWidth(0.8)
        c.roundRect(0.4, 0.4, w - 0.8, h - 0.8, self.radius, stroke=1, fill=0)
        k, label, value = ctx.k, font_name(ctx.label), font_name(ctx.label, True)
        draw_text(c, 10, h - 16 * k, item["label"].upper(), label, fit_size(item["label"].upper(), label, 7 * k, w - 20), ctx.theme.muted)
        draw_text(c, 10, h - 34 * k, item["value"], value, fit_size(item["value"], value, 15 * k, w - 20), ctx.theme.text)
        self.draw_change(c, ctx, 10, h - 49 * k, item, 7.6 * k)

    def background(self, c, ctx, page):
        w, h = ctx.page_width, ctx.page_height
        fill(c, ctx.theme.primary, 0, h - 10, w, 10)
        fill(c, ctx.theme.accent, w - 150, h - 10, 100, 10)

    def default_header(self, ctx):
        return {}

    def default_footer(self, ctx):
        return {"left": "{title}", "right": "{page} / {total}"}

    def draw_footer(self, c, ctx, page, parts):
        stroke(c, ctx.theme.border, ctx.margins[0], 44, ctx.page_width - ctx.margins[1], 44, 0.6)
        self.running_line(c, ctx, 30, parts, font_name(ctx.label), 8 * ctx.k, ctx.theme.muted)
