"""Vector charts drawn directly on the canvas."""

from __future__ import annotations

import math
import re

from ..errors import SpecError
from ..typography import _set_fill, _set_stroke
from ..typography.fonts import draw_text, font_name, text_width
from ..utils import hex_color, mix


def _number(value, where) -> float:
    if isinstance(value, bool) or value is None:
        raise SpecError(f"{where}: {value!r} is not a number.")
    if isinstance(value, str):
        cleaned = "".join(ch for ch in value if ch.isdigit() or ch in ".-")
        try:
            return float(cleaned)
        except ValueError:
            raise SpecError(f"{where}: {value!r} is not a number. Use plain numbers such as 80000 and prefix= for a currency sign.") from None
    number = float(value)
    if not math.isfinite(number):
        raise SpecError(f"{where}: {value!r} is not a finite number.")
    return number


def _affixes(values) -> tuple[str, str]:
    """('₹', '') for values like '₹80,000', so the unit is not lost."""
    parts = [re.fullmatch(r"\s*([^\d\s.+-]{0,3})\s*[-+]?[\d.,]+\s*(%?)\s*", v) if isinstance(v, str) else None for v in values]
    found = {m.groups() for m in parts if m}
    return found.pop() if len(found) == 1 and all(parts) else ("", "")


def normalise_chart(b: dict) -> dict:
    """Accept {'Q1': 10}, labels + values, or labels + series."""
    kind = b["type"].replace("_chart", "")
    labels, series, data = b.get("labels"), b.get("series"), b.get("data")
    where = b["type"]
    if kind == "comparison":
        series = {b.get("left_name", "Before"): b["left"], b.get("right_name", "After"): b["right"]}
    elif isinstance(data, dict) and data:
        if all(isinstance(v, (list, tuple)) for v in data.values()):
            series = data
        elif all(isinstance(v, dict) for v in data.values()):
            series = {k: list(v.values()) for k, v in data.items()}
            labels = labels or list(next(iter(data.values())))
        else:
            labels, series = list(data), {"": list(data.values())}
    elif isinstance(data, (list, tuple)) and data:
        if all(isinstance(d, (list, tuple)) and len(d) == 2 for d in data):
            labels, series = [d[0] for d in data], {"": [d[1] for d in data]}
        elif all(isinstance(d, dict) and "label" in d and "value" in d for d in data):
            labels, series = [d["label"] for d in data], {"": [d["value"] for d in data]}
        else:
            series = {"": list(data)}
    elif b.get("values") is not None:
        series = {"": b["values"]}
    if not series:
        raise SpecError(f"{where}: no data. Use data={{\"Q1\": 10, \"Q2\": 14}} or labels=[...] with values=[...] or series={{\"2024\": [...]}}.")
    clean = {str(name): [_number(v, f"{where}, series '{name}'") for v in values] for name, values in series.items()}
    count = max(len(v) for v in clean.values())
    if not count:
        raise SpecError(f"{where}: the data is empty.")
    labels = [str(x) for x in (labels or range(1, count + 1))]
    for name, values in clean.items():
        if len(values) != len(labels):
            raise SpecError(f"{where}: series '{name}' has {len(values)} values but there are {len(labels)} labels.")
    if kind in ("pie", "donut"):
        values = next(iter(clean.values()))
        if any(v < 0 for v in values) or sum(values) <= 0:
            raise SpecError(f"{where}: values must be zero or positive and add up to more than 0.")
    before, after = _affixes([v for values in series.values() for v in values])
    return {
        "kind": kind, "labels": labels, "series": clean, "prefix": b.get("prefix", before), "suffix": b.get("suffix", after),
        "horizontal": b.get("horizontal", False), "stacked": b.get("stacked", False), "area": b.get("area", False),
        "smooth": b.get("smooth", False), "markers": b.get("markers", True), "show_values": b.get("show_values", True),
        "center": b.get("center"), "colors": [hex_color(c) for c in b.get("colors", [])],
    }


def ticks(low: float, high: float, count: int = 5) -> list[float]:
    """Round axis values that cover [low, high]."""
    if low == high:
        high = low + (abs(low) or 1)
    raw = (high - low) / max(count, 1)
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw - 1e-12)
    start, end = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    return [round(i * step, 10) for i in range(start, end + 1)]


def number_text(value: float, prefix="", suffix="", short=False) -> str:
    sign, v = ("\u2212" if value < 0 else ""), abs(value)
    if short and v >= 1000:
        for limit, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
            if v >= limit:
                return f"{sign}{prefix}{v / limit:.1f}".rstrip("0").rstrip(".") + unit + suffix
    text = f"{v:,.0f}" if v == int(v) else f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{sign}{prefix}{text}{suffix}"


def _clip(text: str, font: str, size: float, width: float) -> str:
    if text_width(text, font, size) <= width:
        return text
    while text and text_width(text + "\u2026", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "\u2026"


class _Plot:
    def __init__(self, c, ctx, spec, w, h):
        self.c, self.ctx, self.spec, self.w, self.h = c, ctx, spec, w, h
        self.size = 7.8 * ctx.k
        self.font, self.bold = font_name(ctx.label), font_name(ctx.label, True)
        self.theme = ctx.theme
        self.names = list(spec["series"])
        self.values = list(spec["series"].values())

    def color(self, i: int) -> str:
        custom = self.spec["colors"]
        return custom[i % len(custom)] if custom else self.theme.series(i)

    def fmt(self, value, short=False):
        return number_text(value, self.spec["prefix"], self.spec["suffix"], short)

    def legend(self) -> float:
        """Draw series names at the top; returns the height used."""
        names = [n for n in self.names if n]
        if len(self.names) < 2 or not names:
            return 6.0
        x, y = 0.0, self.h - self.size
        for i, name in enumerate(self.names):
            need = text_width(name, self.font, self.size) + self.size * 3
            if x and x + need > self.w:
                x, y = 0.0, y - self.size * 1.7
            _set_fill(self.c, self.color(i))
            self.c.roundRect(x, y - self.size * 0.08, self.size * 0.85, self.size * 0.85, 1.6, stroke=0, fill=1)
            draw_text(self.c, x + self.size * 1.35, y, name, self.font, self.size, self.theme.text)
            x += need
        return self.h - y + self.size * 1.1

    def scale(self, stacked=False):
        if stacked:
            highs = [sum(max(v[i], 0) for v in self.values) for i in range(len(self.spec["labels"]))]
            lows = [sum(min(v[i], 0) for v in self.values) for i in range(len(self.spec["labels"]))]
        else:
            highs = lows = [v for values in self.values for v in values]
        low, high = min(0.0, *lows), max(0.0, *highs)
        if self.spec["kind"] == "line" and min(lows) > 0 and min(lows) > 0.6 * max(highs):
            low = min(lows) - (max(highs) - min(lows)) * 0.35
        return ticks(low, high, max(3, min(5, int(self.h // 38))))

    def frame(self, tick_values, left, bottom, top):
        """Horizontal grid lines with axis labels."""
        c, low, high = self.c, tick_values[0], tick_values[-1]
        height = top - bottom
        for value in tick_values:
            y = bottom + (value - low) / (high - low) * height
            zero = abs(value) < 1e-12
            _set_stroke(c, mix(self.theme.border, self.theme.muted, 0.45) if zero else self.theme.border)
            c.setLineWidth(0.9 if zero else 0.45)
            c.line(left, y, self.w, y)
            draw_text(c, left - 6, y - self.size * 0.34, self.fmt(value, True), self.font, self.size * 0.95, self.theme.muted, "right")
        return lambda v: bottom + (v - low) / (high - low) * height

    def axis_width(self, tick_values) -> float:
        return max(text_width(self.fmt(v, True), self.font, self.size * 0.95) for v in tick_values) + 8

    def category_labels(self, centers, step, y):
        labels = self.spec["labels"]
        widest = max(text_width(t, self.font, self.size) for t in labels)
        skip = 1
        if widest > step * 0.96:
            skip = 1 if widest * 0.62 <= step and len(labels) <= 8 else max(1, math.ceil(widest * 1.12 / step))
            if len(labels) <= 8:
                skip = 1
        for i, (x, label) in enumerate(zip(centers, labels)):
            if i % skip:
                continue
            room = step * skip * 0.97
            if text_width(label, self.font, self.size) <= room:
                draw_text(self.c, x, y - self.size, label, self.font, self.size, self.theme.muted, "center")
                continue
            words, lines = label.split(), [""]
            for word in words:
                trial = f"{lines[-1]} {word}".strip()
                if text_width(trial, self.font, self.size) <= room or not lines[-1]:
                    lines[-1] = trial
                else:
                    lines.append(word)
            for j, line in enumerate(lines[:2]):
                text = _clip(line + ("\u2026" if j == 1 and len(lines) > 2 else ""), self.font, self.size, room)
                draw_text(self.c, x, y - self.size * (1 + j * 1.2), text, self.font, self.size, self.theme.muted, "center")

    def bars(self):
        spec, c = self.spec, self.c
        stacked = spec["stacked"] and len(self.values) > 1
        used = self.legend()
        values = self.scale(stacked)
        below = spec["show_values"] and not stacked and any(v < 0 for s in self.values for v in s)
        left, bottom, top = self.axis_width(values), self.size * (4.4 if below else 3.0), self.h - used - self.size * 0.8
        to_y = self.frame(values, left, bottom, top)
        n, m = len(spec["labels"]), 1 if stacked else len(self.values)
        step = (self.w - left) / n
        group = min(step * 0.68, 64 * m)
        bar = group / m
        centers = [left + step * (i + 0.5) for i in range(n)]
        for i, cx in enumerate(centers):
            up = down = 0.0
            for s, series in enumerate(self.values):
                value = series[i]
                if stacked:
                    base = up if value >= 0 else down
                    y0, y1 = to_y(base), to_y(base + value)
                    up, down = (up + value, down) if value >= 0 else (up, down + value)
                    x, width = cx - group / 2, group
                else:
                    y0, y1 = to_y(0), to_y(value)
                    x, width = cx - group / 2 + s * bar + bar * 0.05, bar * 0.9
                single = len(self.values) == 1
                _set_fill(c, self.color(s if not single or not spec["colors"] else i))
                height = y1 - y0
                if abs(height) > 0.2:
                    radius = 0 if stacked else min(self.ctx.t.bar_radius, width / 3, abs(height) / 2)
                    if radius:
                        path = c.beginPath()
                        sign = 1 if height > 0 else -1
                        path.moveTo(x, y0)
                        path.lineTo(x, y1 - sign * radius)
                        path.curveTo(x, y1, x, y1, x + radius, y1)
                        path.lineTo(x + width - radius, y1)
                        path.curveTo(x + width, y1, x + width, y1, x + width, y1 - sign * radius)
                        path.lineTo(x + width, y0)
                        path.close()
                        c.drawPath(path, stroke=0, fill=1)
                    else:
                        c.rect(x, min(y0, y1), width, abs(height), stroke=0, fill=1)
                label = self.fmt(value, abs(value) >= 1e5)
                if spec["show_values"] and not stacked and text_width(label, self.bold, self.size * 0.92) <= max(bar * 1.08, 12):
                    y = y1 + 3 if value >= 0 else y1 - self.size - 1
                    draw_text(c, x + width / 2, y, label, self.bold, self.size * 0.92, self.theme.text, "center")
        self.category_labels(centers, step, self.size * 3.0 - 3)

    def hbars(self):
        spec, c = self.spec, self.c
        stacked = spec["stacked"] and len(self.values) > 1
        used = self.legend()
        n, m = len(spec["labels"]), 1 if stacked else len(self.values)
        self.size = max(3.0, min(self.size, (self.h - used) / n / (m if m > 1 else 1) * 0.82))  # many rows: smaller type
        left = min(max(text_width(t, self.font, self.size * 1.05) for t in spec["labels"]) + 10, self.w * 0.38)
        totals = [sum(max(v[i], 0) for v in self.values) for i in range(n)] if stacked else [v for s in self.values for v in s]
        high, low = max(0.0, *totals), min(0.0, *(v for s in self.values for v in s))
        tail = max(text_width(self.fmt(v, abs(v) >= 1e6), self.bold, self.size) for v in totals) + 8 if spec["show_values"] else 4
        span = (high - low) or 1.0
        zero = left + (self.w - left - tail) * (-low / span)
        unit = (self.w - left - tail) / span
        step = (self.h - used) / n
        thick = min(step * 0.72 / m, 20.0)
        for i, label in enumerate(spec["labels"]):
            middle = self.h - used - step * (i + 0.5)
            draw_text(c, left - 9, middle - self.size * 0.36, _clip(label, self.font, self.size * 1.05, left - 9), self.font, self.size * 1.05, self.theme.text, "right")
            edge = zero
            for s, series in enumerate(self.values):
                width = series[i] * unit
                y = middle - thick / 2 if stacked else middle + thick * m / 2 - thick * (s + 1)
                _set_fill(c, self.color(s if len(self.values) > 1 or not spec["colors"] else i))
                x = edge if stacked else zero + min(width, 0)
                if abs(width) > 0.2:
                    c.roundRect(x, y + thick * 0.06, abs(width), thick * 0.88, 0 if stacked else min(self.ctx.t.bar_radius, thick / 3, abs(width) / 2), stroke=0, fill=1)
                edge += width if stacked else 0
                if spec["show_values"] and not stacked:
                    draw_text(c, zero + max(width, 0) + 5, y + thick / 2 - self.size * 0.36, self.fmt(series[i], abs(series[i]) >= 1e6), self.bold, self.size, self.theme.text)
            if stacked and spec["show_values"]:
                draw_text(c, edge + 5, middle - self.size * 0.36, self.fmt(totals[i], totals[i] >= 1e6), self.bold, self.size, self.theme.text)
        _set_stroke(c, self.theme.border)
        c.setLineWidth(0.8)
        c.line(zero, 0, zero, self.h - used)

    def lines(self):
        spec, c = self.spec, self.c
        used = self.legend()
        values = self.scale()
        left, bottom, top = self.axis_width(values), self.size * 3.0, self.h - used - self.size
        to_y = self.frame(values, left, bottom, top)
        n = len(spec["labels"])
        pad = min(18.0, (self.w - left) / (2 * n))
        step = (self.w - left - 2 * pad) / max(n - 1, 1)
        xs = [left + pad + step * i for i in range(n)] if n > 1 else [(left + self.w) / 2]
        for s, series in enumerate(self.values):
            color = self.color(s)
            pts = [(x, to_y(v)) for x, v in zip(xs, series)]

            def trace(path):
                path.moveTo(*pts[0])
                for k in range(1, len(pts)):
                    (x0, y0), (x1, y1) = pts[k - 1], pts[k]
                    if spec["smooth"]:
                        def slope(j):
                            if j in (0, len(pts) - 1):
                                return 0.0
                            a, b = pts[j][1] - pts[j - 1][1], pts[j + 1][1] - pts[j][1]
                            return 0.0 if a * b <= 0 else 2 * a * b / (a + b)
                        third = (x1 - x0) / 3
                        path.curveTo(x0 + third, y0 + slope(k - 1) / 3, x1 - third, y1 - slope(k) / 3, x1, y1)
                    else:
                        path.lineTo(x1, y1)

            if spec["area"] and n > 1:
                path = c.beginPath()
                trace(path)
                base = to_y(max(values[0], min(0.0, values[-1])))
                path.lineTo(pts[-1][0], base)
                path.lineTo(pts[0][0], base)
                path.close()
                c.saveState()
                _set_fill(c, color)
                c.setFillAlpha(0.16)
                c.drawPath(path, stroke=0, fill=1)
                c.restoreState()
            if n > 1:
                _set_stroke(c, color)
                c.setLineWidth(1.9)
                c.setLineJoin(1)
                c.setLineCap(1)
                path = c.beginPath()
                trace(path)
                c.drawPath(path, stroke=1, fill=0)
            if (spec["markers"] and n <= 24) or n == 1:
                for x, y in pts:
                    _set_fill(c, self.theme.background)
                    _set_stroke(c, color)
                    c.setLineWidth(1.5)
                    c.circle(x, y, 2.6, stroke=1, fill=1)
            if spec["show_values"] and len(self.values) == 1:
                last = None
                for (x, y), v in zip(pts, series):
                    text = self.fmt(v, abs(v) >= 1e5)
                    half = text_width(text, self.bold, self.size * 0.92) / 2
                    if last is None or x - half > last + 3:
                        draw_text(c, min(max(x, left + half), self.w - half), y + 6, text, self.bold, self.size * 0.92, self.theme.text, "center")
                        last = x + half
        self.category_labels(xs, step if n > 1 else self.w - left, bottom - 3)

    def pie(self, donut=False):
        spec, c = self.spec, self.c
        values, labels = self.values[0], spec["labels"]
        total = sum(values)
        size = self.size * 1.08
        side = min(self.h, self.w * 0.46)
        radius = side / 2 - 2
        cx, cy = radius + 4, self.h / 2
        angle = 90.0
        for i, value in enumerate(values):
            sweep = 360 * value / total
            if sweep <= 0:
                continue
            _set_fill(c, self.color(i))
            _set_stroke(c, self.theme.background)
            c.setLineWidth(1.6)
            if sweep >= 359.99:
                c.circle(cx, cy, radius, stroke=0, fill=1)
            else:
                path = c.beginPath()
                path.moveTo(cx, cy)
                path.arcTo(cx - radius, cy - radius, cx + radius, cy + radius, angle, -sweep)
                path.close()
                c.drawPath(path, stroke=1, fill=1)
            angle -= sweep
        if donut:
            _set_fill(c, self.theme.background if not self.ctx.t.chart_panel else self.theme.surface)
            c.circle(cx, cy, radius * 0.60, stroke=0, fill=1)
            text = spec["center"] or self.fmt(total, True)
            name = font_name(self.ctx.heading, True)
            point = min(radius * 0.36, radius * 0.36 * radius * 1.0 / max(text_width(text, name, radius * 0.36), 1))
            draw_text(c, cx, cy - point * 0.35, text, name, point, self.theme.text, "center")
        x = 2 * radius + 28
        room = self.w - x
        row = min(size * 2.0, self.h / max(len(values), 1))
        size = min(size, row * 0.72)
        y = cy + row * len(values) / 2 - row / 2
        for i, (label, value) in enumerate(zip(labels, values)):
            _set_fill(c, self.color(i))
            c.roundRect(x, y - size * 0.42, size * 0.9, size * 0.9, 1.8, stroke=0, fill=1)
            share = f"{100 * value / total:.0f}%" if 100 * value / total >= 1 or value == 0 else "<1%"
            tail = f"{self.fmt(value, value >= 1e5)}" if spec["show_values"] and (spec["prefix"] or spec["suffix"] or abs(total - 100) > 0.01) else ""
            right = self.w
            draw_text(c, right, y - size * 0.3, share, self.bold, size, self.theme.text, "right")
            right -= size * 3.0
            if tail and room > 170:
                draw_text(c, right, y - size * 0.3, tail, self.font, size, self.theme.muted, "right")
                right -= text_width(tail, self.font, size) + 8
            draw_text(c, x + size * 1.5, y - size * 0.3, _clip(label, self.font, size, right - x - size * 1.5), self.font, size, self.theme.text)
            y -= row

    def comparison(self):
        spec, c = self.spec, self.c
        labels, (left, right) = spec["labels"], self.values
        size = self.size * 1.05
        middle = min(max(text_width(t, self.font, size) for t in labels) + 18, self.w * 0.34)
        value_width = max(text_width(self.fmt(v, abs(v) >= 1e5), self.bold, size) for v in left + right) + 8
        room = (self.w - middle) / 2 - value_width
        top = max(max(abs(v) for v in left + right), 1e-9)
        head = size * 2.2
        x0, x1 = (self.w - middle) / 2, (self.w + middle) / 2
        for i, (name, x, align) in enumerate(((self.names[0], x0, "right"), (self.names[1], x1, "left"))):
            draw_text(c, x, self.h - size, name, self.bold, size, self.color(i) if not self.theme.dark else self.theme.text, align)
        step = (self.h - head) / len(labels)
        thick = min(step * 0.62, 18.0)
        for i, label in enumerate(labels):
            y = self.h - head - step * (i + 0.5)
            draw_text(c, self.w / 2, y - size * 0.35, _clip(label, self.font, size, middle - 8), self.font, size, self.theme.text, "center")
            for s, (value, sign, edge) in enumerate(((left[i], -1, x0), (right[i], 1, x1))):
                width = room * abs(value) / top
                _set_fill(c, self.color(s))
                if width > 0.2:
                    c.roundRect(edge - width if sign < 0 else edge, y - thick / 2, width, thick, min(self.ctx.t.bar_radius, thick / 3, width / 2), stroke=0, fill=1)
                draw_text(c, edge + sign * (width + 5), y - size * 0.35, self.fmt(value, abs(value) >= 1e5), self.bold, size, self.theme.text, "right" if sign < 0 else "left")


def draw_chart(canvas, ctx, spec: dict, width: float, height: float) -> None:
    plot = _Plot(canvas, ctx, spec, width, height)
    kind = spec["kind"]
    if kind == "bar":
        plot.hbars() if spec["horizontal"] else plot.bars()
    elif kind == "line":
        plot.lines()
    elif kind in ("pie", "donut"):
        plot.pie(kind == "donut")
    else:
        plot.comparison()
