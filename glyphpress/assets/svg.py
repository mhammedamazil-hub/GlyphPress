"""SVG to PDF vector conversion.

A compact, dependency-free converter for the static SVG subset used by logos,
icons and illustrations: basic shapes, paths (including arcs), groups, ``use``,
transforms, CSS classes, gradients, clip paths, opacity, dashes and text.
Filters, masks, patterns, scripts and animation are ignored.
"""

from __future__ import annotations

import base64
import io
import math
import re
import xml.etree.ElementTree as ET

from ..errors import SpecError
from ..utils import IDENTITY, apply, hex_color, mul, rgb01

_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_CMD = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")
_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_INHERITED = {
    "fill": "#000000", "stroke": "none", "stroke-width": "1", "fill-opacity": "1", "stroke-opacity": "1",
    "stroke-linecap": "butt", "stroke-linejoin": "miter", "stroke-dasharray": "none", "fill-rule": "nonzero",
    "font-size": "16", "font-family": "sans-serif", "font-weight": "normal", "font-style": "normal",
    "text-anchor": "start", "color": "#000000", "visibility": "visible",
}


def _tag(node) -> str:
    return node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""


def _floats(text) -> list[float]:
    return [float(v) for v in _NUM.findall(text or "")]


def _len(value, default=0.0, total=0.0) -> float:
    if value is None:
        return default
    found = _NUM.search(str(value))
    if not found:
        return default
    number, text = float(found.group()), str(value)
    if text.strip().endswith("%"):
        return number / 100 * total
    for unit, factor in (("mm", 96 / 25.4), ("cm", 96 / 2.54), ("in", 96), ("pt", 96 / 72), ("em", 16)):
        if text.strip().endswith(unit):
            return number * factor
    return number


def parse_transform(text: str | None):
    matrix = IDENTITY
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = _floats(args)
        if name == "matrix" and len(v) == 6:
            step = tuple(v)
        elif name == "translate" and v:
            step = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and v:
            step = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate" and v:
            a = math.radians(v[0])
            step = (math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0, 0)
            if len(v) >= 3:
                step = mul(mul((1, 0, 0, 1, -v[1], -v[2]), step), (1, 0, 0, 1, v[1], v[2]))
        elif name == "skewX" and v:
            step = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY" and v:
            step = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        else:
            continue
        matrix = mul(step, matrix)
    return matrix


def _arc(x1, y1, rx, ry, phi, large, sweep, x2, y2):
    """Endpoint arc to cubic Bezier segments (SVG 1.1 appendix F.6)."""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [(x1, y1, x2, y2, x2, y2)]
    rx, ry, phi = abs(rx), abs(ry), math.radians(phi)
    cos, sin = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    xp, yp = cos * dx + sin * dy, -sin * dx + cos * dy
    scale = xp**2 / rx**2 + yp**2 / ry**2
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    num = rx**2 * ry**2 - rx**2 * yp**2 - ry**2 * xp**2
    root = math.sqrt(max(0.0, num / (rx**2 * yp**2 + ry**2 * xp**2)))
    if large == sweep:
        root = -root
    cxp, cyp = root * rx * yp / ry, -root * ry * xp / rx
    cx, cy = cos * cxp - sin * cyp + (x1 + x2) / 2, sin * cxp + cos * cyp + (y1 + y2) / 2
    a1 = math.atan2((yp - cyp) / ry, (xp - cxp) / rx)
    a2 = math.atan2((-yp - cyp) / ry, (-xp - cxp) / rx)
    delta = a2 - a1
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi
    count = max(1, math.ceil(abs(delta) / (math.pi / 2) - 1e-9))
    step = delta / count
    k = 4 / 3 * math.tan(step / 4)
    out = []
    for i in range(count):
        t1, t2 = a1 + i * step, a1 + (i + 1) * step
        pts = [
            (math.cos(t1) - k * math.sin(t1), math.sin(t1) + k * math.cos(t1)),
            (math.cos(t2) + k * math.sin(t2), math.sin(t2) - k * math.cos(t2)),
            (math.cos(t2), math.sin(t2)),
        ]
        flat = []
        for px, py in pts:
            ex, ey = rx * px, ry * py
            flat += [cos * ex - sin * ey + cx, sin * ex + cos * ey + cy]
        out.append(tuple(flat))
    return out


def path_segments(d: str) -> list[tuple]:
    """Parse path data into absolute ('M'|'L'|'C'|'Z', coords...) segments."""
    tokens = [(c, n) for c, n in _CMD.findall(d or "")]
    # Arc flags may be written without separators: re-split them.
    out: list[tuple] = []
    x = y = sx = sy = 0.0
    prev, control = "", (0.0, 0.0)
    i, command = 0, ""
    text = d or ""
    if re.search(r"[Aa]", text):
        def fix(match):
            body = match.group(2)
            parts, pos = [], 0
            pattern = [_NUM] * 3 + [re.compile(r"[01]")] * 2 + [_NUM] * 2
            index = 0
            while True:
                found = pattern[index % 7].search(body, pos)
                if not found:
                    break
                parts.append(found.group())
                pos = found.end()
                index += 1
            return match.group(1) + " ".join(parts) + " "

        text = re.sub(r"([Aa])([^MmLlHhVvCcSsQqTtAaZz]*)", fix, text)
        tokens = [(c, n) for c, n in _CMD.findall(text)]
    while i < len(tokens):
        if tokens[i][0]:
            command = tokens[i][0]
            i += 1
        elif not command:
            break
        upper = command.upper()
        need = _ARITY[upper]
        values = []
        while len(values) < need and i < len(tokens) and tokens[i][1]:
            values.append(float(tokens[i][1]))
            i += 1
        if len(values) < need:
            break
        rel = command.islower()
        if upper == "Z":
            out.append(("Z",))
            x, y = sx, sy
            command = ""
            prev = "Z"
            continue
        if upper == "H":
            x = values[0] + (x if rel else 0)
            out.append(("L", x, y))
        elif upper == "V":
            y = values[0] + (y if rel else 0)
            out.append(("L", x, y))
        elif upper == "A":
            ex, ey = values[5] + (x if rel else 0), values[6] + (y if rel else 0)
            for seg in _arc(x, y, values[0], values[1], values[2], bool(values[3]), bool(values[4]), ex, ey):
                out.append(("C", *seg))
            x, y = ex, ey
        else:
            pts = [v + ((x, y)[k % 2] if rel else 0) for k, v in enumerate(values)]
            if upper == "M":
                out.append(("M", *pts))
                sx, sy = pts
                command = "l" if rel else "L"
            elif upper == "L":
                out.append(("L", *pts))
            elif upper == "C":
                out.append(("C", *pts))
                control = (pts[2], pts[3])
            elif upper == "S":
                c1 = (2 * x - control[0], 2 * y - control[1]) if prev in "CS" and prev else (x, y)
                out.append(("C", *c1, *pts))
                control = (pts[0], pts[1])
            else:
                if upper == "Q":
                    q = (pts[0], pts[1])
                else:
                    q = (2 * x - control[0], 2 * y - control[1]) if prev in "QT" and prev else (x, y)
                ex, ey = pts[-2:]
                out.append(("C", x + 2 / 3 * (q[0] - x), y + 2 / 3 * (q[1] - y), ex + 2 / 3 * (q[0] - ex), ey + 2 / 3 * (q[1] - ey), ex, ey))
                control = q
            x, y = pts[-2:]
        prev = upper
    return out


def add_segments(path, segments, m=IDENTITY) -> None:
    for seg in segments:
        kind, coords = seg[0], seg[1:]
        pts = [v for k in range(0, len(coords), 2) for v in apply(m, coords[k], coords[k + 1])]
        if kind == "M":
            path.moveTo(*pts)
        elif kind == "L":
            path.lineTo(*pts)
        elif kind == "C":
            path.curveTo(*pts)
        else:
            path.close()


class _Renderer:
    def __init__(self, root, canvas):
        self.c, self.root = canvas, root
        self.ids = {n.get("id"): n for n in root.iter() if n.get("id")}
        self.css: dict[str, dict] = {}
        for node in root.iter():
            if _tag(node) == "style":
                text = re.sub(r"/\*.*?\*/", "", node.text or "", flags=re.S)
                for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", text):
                    for selector in selectors.split(","):
                        self.css.setdefault(selector.strip(), {}).update(self._declarations(body))

    @staticmethod
    def _declarations(text) -> dict:
        return {k.strip(): v.replace("!important", "").strip() for k, _, v in (p.partition(":") for p in (text or "").split(";")) if v}

    def style(self, node, parent: dict) -> dict:
        own = dict(node.attrib)
        for key in [_tag(node), *("." + c for c in (node.get("class") or "").split()), "#" + (node.get("id") or "")]:
            own.update(self.css.get(key, {}))
        own.update(self._declarations(node.get("style")))
        st = {k: (parent[k] if own.get(k, "inherit") == "inherit" else own[k]) for k in _INHERITED}
        st["opacity"] = parent["opacity"] * float(_len(own.get("opacity"), 1.0, 1.0))
        st["display"] = own.get("display", "")
        st["clip-path"] = own.get("clip-path", "none")
        return st

    def segments(self, node) -> list | None:
        kind, get = _tag(node), node.get
        if kind == "path":
            return path_segments(get("d"))
        if kind == "rect":
            x, y, w, h = (_len(get(k)) for k in ("x", "y", "width", "height"))
            rx = _len(get("rx"), _len(get("ry")))
            ry = min(_len(get("ry"), rx), h / 2)
            rx = min(rx, w / 2)
            if w <= 0 or h <= 0:
                return []
            if not rx or not ry:
                return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]
            return path_segments(
                f"M{x + rx} {y}H{x + w - rx}A{rx} {ry} 0 0 1 {x + w} {y + ry}V{y + h - ry}A{rx} {ry} 0 0 1 {x + w - rx} {y + h}"
                f"H{x + rx}A{rx} {ry} 0 0 1 {x} {y + h - ry}V{y + ry}A{rx} {ry} 0 0 1 {x + rx} {y}Z")
        if kind in ("circle", "ellipse"):
            cx, cy = _len(get("cx")), _len(get("cy"))
            rx = _len(get("r")) if kind == "circle" else _len(get("rx"))
            ry = rx if kind == "circle" else _len(get("ry"))
            return path_segments(f"M{cx - rx} {cy}A{rx} {ry} 0 1 1 {cx + rx} {cy}A{rx} {ry} 0 1 1 {cx - rx} {cy}Z") if rx and ry else []
        if kind == "line":
            return [("M", _len(get("x1")), _len(get("y1"))), ("L", _len(get("x2")), _len(get("y2")))]
        if kind in ("polyline", "polygon"):
            v = _floats(get("points"))
            pts = list(zip(v[::2], v[1::2]))
            if not pts:
                return []
            segs = [("M", *pts[0]), *(("L", *p) for p in pts[1:])]
            return [*segs, ("Z",)] if kind == "polygon" else segs
        return None

    def color(self, value, st):
        if value in (None, "none", "transparent"):
            return None
        if value == "currentColor":
            value = st["color"]
        try:
            return rgb01(hex_color(value))
        except SpecError:
            return (0, 0, 0)

    def gradient(self, node, segments):
        """Paint a gradient into the current clip."""
        kind, source, stops = _tag(node), node, []
        while source is not None and not stops:
            for stop in source:
                if _tag(stop) == "stop":
                    decl = {**stop.attrib, **self._declarations(stop.get("style"))}
                    offset = _len(decl.get("offset"), 0, 1.0)
                    stops.append((min(1, max(0, offset)), self.color(decl.get("stop-color", "#000"), {"color": "#000"}) or (0, 0, 0)))
            ref = source.get("href") or source.get("{http://www.w3.org/1999/xlink}href")
            source = self.ids.get((ref or "#")[1:])
        if not stops:
            return
        from reportlab.lib.colors import Color

        coords = [v for s in segments for v in s[1:]]
        x0, x1, y0, y1 = min(coords[::2]), max(coords[::2]), min(coords[1::2]), max(coords[1::2])
        box = node.get("gradientUnits") != "userSpaceOnUse"
        m = parse_transform(node.get("gradientTransform"))
        if box:
            m = mul(m, (max(x1 - x0, 1e-6), 0, 0, max(y1 - y0, 1e-6), x0, y0))
        colors, positions = [Color(*c) for _, c in stops], [o for o, _ in stops]
        if len(colors) == 1:
            colors, positions = colors * 2, [0, 1]
        self.c.transform(*m)
        total = 1.0
        if kind == "linearGradient":
            g = [_len(node.get(k), d, total) for k, d in (("x1", 0), ("y1", 0), ("x2", total), ("y2", 0))]
            self.c.linearGradient(*g, colors, positions, extend=True)
        else:
            g = [_len(node.get(k), 0.5, total) for k in ("cx", "cy", "r")]
            self.c.radialGradient(*g, colors, positions, extend=True)

    def paint(self, segments, st):
        if not segments or st["visibility"] == "hidden":
            return
        c = self.c
        even = 0 if st["fill-rule"] == "evenodd" else 1
        ref = re.match(r"url\(['\"]?#([^)'\"]+)", st["fill"] or "")
        fill = None if ref else self.color(st["fill"], st)
        stroke = None if (st["stroke"] or "").startswith("url") else self.color(st["stroke"], st)
        width = _len(st["stroke-width"], 1)
        c.saveState()
        c.setFillAlpha(st["opacity"] * float(st["fill-opacity"]))
        c.setStrokeAlpha(st["opacity"] * float(st["stroke-opacity"]))
        if ref and ref.group(1) in self.ids:
            c.saveState()
            clip = c.beginPath()
            add_segments(clip, segments)
            c.clipPath(clip, stroke=0, fill=0, fillMode=even)
            self.gradient(self.ids[ref.group(1)], segments)
            c.restoreState()
        if stroke and width > 0:
            c.setStrokeColorRGB(*stroke)
            c.setLineWidth(width)
            c.setLineCap({"round": 1, "square": 2}.get(st["stroke-linecap"], 0))
            c.setLineJoin({"round": 1, "bevel": 2}.get(st["stroke-linejoin"], 0))
            dash = _floats(st["stroke-dasharray"])
            if dash and sum(dash) > 0:
                c.setDash(dash)
        if fill:
            c.setFillColorRGB(*fill)
        if fill or (stroke and width > 0):
            path = c.beginPath()
            add_segments(path, segments)
            c.drawPath(path, stroke=1 if stroke and width > 0 else 0, fill=1 if fill else 0, fillMode=even)
        c.restoreState()

    def text(self, node, st):
        from ..typography.fonts import draw_text, font_name, text_width

        family = st["font-family"].lower()
        base = "JetBrains Mono" if "mono" in family or "courier" in family else "Source Serif 4" if re.search(r"(?<!sans-)serif|times|georgia", family) else "Inter"
        x, y = _len(node.get("x")), _len(node.get("y"))
        parts = [(node.text, st, None)]
        for child in node:
            if _tag(child) == "tspan":
                parts.append((child.text, self.style(child, st), child))
            parts.append((child.tail, st, None))
        prepared = []
        for text, style, child in parts:
            content = re.sub(r"\s+", " ", text or "")
            if not content.strip():
                continue
            weight = style["font-weight"]
            bold = weight in ("bold", "bolder") or (weight.isdigit() and int(weight) >= 600)
            name = font_name(base, bold, style["font-style"] in ("italic", "oblique"))
            prepared.append((content.strip() if len(parts) == 1 else content, style, child, name, _len(style["font-size"], 16)))
        total = sum(text_width(t, n, s) for t, _, _, n, s in prepared)
        x -= {"middle": total / 2, "end": total}.get(st["text-anchor"], 0)
        for content, style, child, name, size in prepared:
            if child is not None:
                x, y = _len(child.get("x"), x) + _len(child.get("dx")), _len(child.get("y"), y) + _len(child.get("dy"))
            color = self.color(style["fill"], style)
            if color is None:
                continue
            self.c.saveState()
            self.c.setFillAlpha(style["opacity"] * float(style["fill-opacity"]))
            self.c.transform(1, 0, 0, -1, x, y)
            x += draw_text(self.c, 0, 0, content, name, size, color)
            self.c.restoreState()

    def walk(self, node, parent, depth=0):
        kind = _tag(node)
        if depth > 60 or kind in ("defs", "symbol", "style", "title", "desc", "metadata", "linearGradient", "radialGradient", "clipPath", "mask", "filter", "pattern", "script", "marker"):
            return
        st = self.style(node, parent)
        if st["display"] == "none":
            return
        self.c.saveState()
        matrix = parse_transform(node.get("transform"))
        if matrix != IDENTITY:
            self.c.transform(*matrix)
        clip = re.match(r"url\(['\"]?#([^)'\"]+)", st["clip-path"])
        if clip and clip.group(1) in self.ids:
            path, found = self.c.beginPath(), False
            for child in self.ids[clip.group(1)]:
                segs = self.segments(child)
                if segs:
                    add_segments(path, segs, parse_transform(child.get("transform")))
                    found = True
            if found:
                self.c.clipPath(path, stroke=0, fill=0)
        if kind in ("svg", "g", "a", "switch"):
            for child in node:
                self.walk(child, st, depth + 1)
        elif kind == "use":
            target = self.ids.get((node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") or "#")[1:])
            if target is not None:
                self.c.translate(_len(node.get("x")), _len(node.get("y")))
                if _tag(target) == "symbol":
                    for child in target:
                        self.walk(child, st, depth + 1)
                else:
                    self.walk(target, st, depth + 1)
        elif kind == "text":
            self.text(node, st)
        elif kind == "image":
            href = node.get("href") or node.get("{http://www.w3.org/1999/xlink}href") or ""
            if href.startswith("data:image") and "base64," in href:
                from reportlab.lib.utils import ImageReader

                w, h = _len(node.get("width")), _len(node.get("height"))
                self.c.transform(1, 0, 0, -1, _len(node.get("x")), _len(node.get("y")) + h)
                self.c.drawImage(ImageReader(io.BytesIO(base64.b64decode(href.split("base64,", 1)[1]))), 0, 0, w, h, mask="auto", preserveAspectRatio=True)
        else:
            segs = self.segments(node)
            if segs is not None:
                self.paint(segs, st)
        self.c.restoreState()


class SVG:
    """A parsed SVG drawing with a natural size in points."""

    def __init__(self, data: bytes | str):
        raw = data.encode("utf-8") if isinstance(data, str) else data
        if b"<!ENTITY" in raw:
            raise SpecError("SVG files with entity declarations are not supported.")
        try:
            self.root = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise SpecError(f"The SVG file is not valid XML: {exc}.") from None
        if _tag(self.root) != "svg":
            raise SpecError("The file does not contain an <svg> root element.")
        box = _floats(self.root.get("viewBox"))
        self.view = tuple(box) if len(box) == 4 and box[2] > 0 and box[3] > 0 else None
        w = _len(self.root.get("width"), 0, 0)
        h = _len(self.root.get("height"), 0, 0)
        if not self.view:
            self.view = (0, 0, w or 300, h or 150)
        if not w and not h:
            w, h = self.view[2], self.view[3]
        w = w or h * self.view[2] / self.view[3]
        h = h or w * self.view[3] / self.view[2]
        self.width, self.height = w * 0.75, h * 0.75

    def draw(self, canvas, x: float, y: float, width: float, height: float, opacity: float = 1.0) -> None:
        """Draw into the box with its bottom-left corner at (x, y)."""
        vx, vy, vw, vh = self.view
        canvas.saveState()
        canvas.transform(width / vw, 0, 0, -height / vh, x, y + height)
        canvas.translate(-vx, -vy)
        clip = canvas.beginPath()
        clip.rect(vx, vy, vw, vh)
        canvas.clipPath(clip, stroke=0, fill=0)
        base = {**_INHERITED, "opacity": opacity}
        renderer = _Renderer(self.root, canvas)
        style = renderer.style(self.root, base)
        for child in self.root:
            renderer.walk(child, style)
        canvas.restoreState()
