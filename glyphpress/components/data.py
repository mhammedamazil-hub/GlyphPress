"""KPI cards, charts, progress bars and timelines."""

from __future__ import annotations

from ..charts import draw_chart, normalise_chart
from ..errors import SpecError
from ..renderer.flow import Drawn, Flowable
from ..typography import _set_fill, _set_stroke
from ..utils import length
from ..validation import BLOCKS, check


def stats(ctx, b) -> list:
    items = []
    for i, item in enumerate(b["items"]):
        if not isinstance(item, dict):
            raise SpecError(f"stats: item {i} must be an object like {{\"label\": \"Revenue\", \"value\": \"12.5L\"}}.")
        entry = check(f"stats item {i}", BLOCKS["stat"][1], {k: v for k, v in item.items() if k != "type"})
        change = str(entry.get("change", ""))
        entry.setdefault("trend", "down" if change.strip()[:1] in "-\u2212\u2013" and change.strip() else "up" if change.strip()[:1] == "+" else "flat")
        items.append(entry)
    if not items:
        return []
    ctx.after_heading = 0
    limit = max(1, int(ctx.width // 105))
    columns = min(b.get("columns") or (len(items) if len(items) <= limit else 3 if len(items) % 3 == 0 and limit >= 3 else min(4, limit)), max(limit, 1))
    return ctx.t.stats(ctx, items, max(1, columns))


def chart(ctx, b) -> list:
    spec = normalise_chart(b)
    height = length(b["height"], ctx.width) if b.get("height") else ctx.t.chart_height * ctx.k
    if spec["kind"] in ("pie", "donut"):
        height = min(height, max(150.0, ctx.width * 0.62))
    if spec["kind"] == "comparison" or (spec["kind"] == "bar" and spec["horizontal"]):
        rows, paired = len(spec["labels"]), spec["kind"] == "bar" and not spec["stacked"] and len(spec["series"]) > 1
        if not b.get("height"):
            height = max(90.0, ctx.k * rows * (24.0 * len(spec["series"]) + 14 if paired else 29.0) + 34)
    height = min(height, ctx.frame_height * 0.9 - 50)  # a chart always fits on one page
    drawing = Drawn(height, lambda c, w, h: draw_chart(c, ctx, spec, w, h))
    ctx.after_heading = 0
    return ctx.t.figure(ctx, drawing, b.get("title"), b.get("caption"), chart=True)


def progress_group(ctx, b) -> list:
    out = []
    for i, item in enumerate(b["items"]):
        top = float(item.get("max", 100)) or 100.0
        share = min(1.0, max(0.0, float(item["value"]) / top))
        text = f"{share * 100:.0f}%" if top == 100 or "max" not in item else f"{item['value']:g} / {top:g}"
        color = ctx.theme.color(item.get("color"), ctx.t.progress_color(ctx, i))

        def draw(c, w, h, item=item, share=share, text=text, color=color):
            ctx.t.progress_bar(c, ctx, w, h, item["label"], share, text, color, item.get("note"))

        out.append(Drawn(ctx.size * (3.1 if not item.get("note") else 4.3), draw, after=ctx.size * 0.7 * ctx.sp))
    out[-1].spaceAfter = ctx.size * 1.5 * ctx.sp
    ctx.after_heading = 0
    return out


def _event(item, i) -> dict:
    if isinstance(item, (list, tuple)):
        item = dict(zip(("date", "title", "text"), item))
    if not isinstance(item, dict):
        raise SpecError(f"timeline: item {i} must be an object like {{\"date\": \"2024\", \"title\": \"Launch\", \"text\": \"...\"}}.")
    unknown = set(item) - {"date", "title", "text"}
    if unknown:
        raise SpecError(f"timeline: item {i} has unknown key '{sorted(unknown)[0]}'. Valid keys: date, title, text.")
    return {k: str(item.get(k) or "") for k in ("date", "title", "text")}


class _Event(Flowable):
    atomic = True

    def __init__(self, ctx, event, first, last):
        super().__init__()
        self.ctx, self.event, self.is_first, self.is_last = ctx, event, first, last

    def wrap(self, aw, ah):
        ctx, e = self.ctx, self.event
        self.width = aw
        self.date_width = min(aw * 0.24, 92 * ctx.k)
        inner = aw - self.date_width - 26
        self.parts = [ctx.para(e["title"], ctx.label, ctx.size * 1.04, bold=True, leading=1.35)] if e["title"] else []
        if e["text"]:
            self.parts.append(ctx.para(e["text"], None, ctx.size * 0.95, "muted" if e["title"] else "text", leading=1.45))
        self.sizes = [p.wrap(inner, 1e5)[1] for p in self.parts]
        self.date = ctx.para(e["date"], ctx.label, ctx.size * 0.92, ctx.theme.accent if ctx.theme.dark else ctx.theme.secondary, bold=True, align="right", leading=1.35)
        _, self.date_height = self.date.wrap(self.date_width, 1e5)
        self.height = max(sum(self.sizes) + 2, self.date_height) + (0 if self.is_last else ctx.size * 1.5 * ctx.sp)
        return aw, self.height

    def draw(self):
        c, ctx = self.canv, self.ctx
        x, top = self.date_width + 12, self.height
        dot = top - ctx.size * 0.72
        _set_stroke(c, ctx.theme.border)
        c.setLineWidth(1.4)
        c.line(x, dot if self.is_first else top, x, dot if self.is_last else 0)
        _set_fill(c, ctx.theme.background)
        _set_stroke(c, ctx.theme.accent)
        c.setLineWidth(1.8)
        c.circle(x, dot, 3.6, stroke=1, fill=1)
        self.date.drawOn(c, 0, top - self.date_height)
        y = top
        for part, h in zip(self.parts, self.sizes):
            y -= h
            part.drawOn(c, x + 14, y)


def timeline(ctx, b) -> list:
    events = [_event(item, i) for i, item in enumerate(b["items"])]
    if not events:
        return []
    ctx.after_heading = 0
    title = ctx.t.figure_title(ctx, b["title"], "") if b.get("title") else []
    for item in title:
        item.gp_heading = True
    if b.get("orientation") == "horizontal" and len(events) <= 7:
        width = ctx.width / len(events)
        columns = []
        for e in events:
            parts = [ctx.para(e["date"], ctx.label, ctx.size * 0.88, ctx.theme.accent if ctx.theme.dark else ctx.theme.secondary, bold=True, leading=1.3)]
            if e["title"]:
                parts.append(ctx.para(e["title"], ctx.label, ctx.size * 0.95, bold=True, leading=1.3))
            if e["text"]:
                parts.append(ctx.para(e["text"], None, ctx.size * 0.84, "muted", leading=1.4))
            columns.append([(p, p.wrap(width - 10, 1e5)[1]) for p in parts])
        body = max(sum(h for _, h in col) for col in columns)

        def draw(c, w, h):
            y = h - 6
            _set_stroke(c, ctx.theme.border)
            c.setLineWidth(1.6)
            c.line(4, y, w, y)
            for i, col in enumerate(columns):
                _set_fill(c, ctx.theme.accent)
                c.circle(i * width + 5, y, 4.2, stroke=0, fill=1)
                _set_fill(c, ctx.theme.background)
                c.circle(i * width + 5, y, 1.7, stroke=0, fill=1)
                top = y - 13
                for p, ph in col:
                    p.wrap(width - 10, 1e5)
                    p.drawOn(c, i * width, top - ph)
                    top -= ph

        return [*title, Drawn(body + 24, draw, before=4, after=ctx.size * 1.4 * ctx.sp)]
    out = [_Event(ctx, e, i == 0, i == len(events) - 1) for i, e in enumerate(events)]
    out[-1].spaceAfter = ctx.size * 1.4 * ctx.sp
    return [*title, *out]


__all__ = ["chart", "progress_group", "stats", "timeline"]
