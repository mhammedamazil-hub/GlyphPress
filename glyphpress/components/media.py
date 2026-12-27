"""Images, vector graphics, icons, shapes, cards and columns."""

from __future__ import annotations

import io

from reportlab.lib.utils import ImageReader

from ..assets import SVG, draw_icon, icon_name
from ..renderer.flow import Box, Columns, Drawn
from ..typography import _set_fill, _set_stroke
from ..typography.fonts import draw_text, fit_size, font_name
from ..utils import is_plain_jpeg, is_svg, length, open_image, read_bytes


class Picture:
    """A raster or SVG image that can draw itself into a box."""

    def __init__(self, source):
        data = source.encode("utf-8") if isinstance(source, str) and source.lstrip().startswith("<") else read_bytes(source, "Image")
        self.svg = SVG(data) if is_svg(source, data) else None
        if self.svg:
            self.width, self.height = self.svg.width, self.svg.height
            return
        if is_plain_jpeg(data):
            self.reader = ImageReader(io.BytesIO(data))
            w, h = self.reader.getSize()
        else:
            image = open_image(data)
            w, h = image.size
            self.reader = ImageReader(image)
        self.pixels = (w, h)
        self.width, self.height = w * 0.75, h * 0.75

    def draw(self, c, x, y, w, h, fit="contain", radius=0.0, opacity=1.0):
        """Draw inside the box; returns the rectangle the image occupies."""
        c.saveState()
        if opacity < 1:
            c.setFillAlpha(opacity)
        iw, ih, ix, iy = w, h, x, y
        if fit != "stretch":
            pick = min if fit == "contain" else max
            scale = pick(w / self.width, h / self.height)
            iw, ih = self.width * scale, self.height * scale
            ix, iy = x + (w - iw) / 2, y + (h - ih) / 2
        box = (x, y, w, h) if fit != "contain" else (ix, iy, iw, ih)
        if radius or fit == "cover":
            path = c.beginPath()
            if radius:
                path.roundRect(*box, min(radius, box[2] / 2, box[3] / 2))
            else:
                path.rect(*box)
            c.clipPath(path, stroke=0, fill=0)
        if self.svg:
            self.svg.draw(c, ix, iy, iw, ih, opacity)
        else:
            c.drawImage(self.reader, ix, iy, iw, ih, mask="auto")
        c.restoreState()
        return box


def _box_size(ctx, b, picture) -> tuple:
    limit = (ctx.page_height - ctx.margins[2] - ctx.margins[3]) * 0.78
    ratio = picture.height / picture.width
    width = length(b["width"], ctx.width) if b.get("width") is not None else None
    height = length(b["height"], limit) if b.get("height") is not None else None
    if width is None and height is None:
        width = ctx.width if ctx.t.images_full or picture.width > ctx.width * 0.8 else picture.width
        height = width * ratio
    elif width is None:
        width = height / ratio
    elif height is None:
        height = width * ratio
    if width > ctx.width:
        width, height = ctx.width, height * ctx.width / width if b.get("fit", "contain") == "contain" else height
    if height > limit:
        width, height = width * limit / height if b.get("fit", "contain") == "contain" else width, limit
    return width, height


def _picture_flow(ctx, b, picture) -> list:
    width, height = _box_size(ctx, b, picture)
    radius = float(b.get("radius", ctx.t.image_radius))

    def draw(c, w, h):
        box = picture.draw(c, 0, 0, w, h, b.get("fit", "contain"), radius)
        if b.get("border"):
            _set_stroke(c, ctx.theme.border)
            c.setLineWidth(0.8)
            c.roundRect(*box, radius, stroke=1, fill=0)

    ctx.after_heading = 0
    drawing = Drawn(height, draw, width=width, align=b.get("align", "center"))
    return ctx.t.figure(ctx, drawing, None, b.get("caption"), chart=False)


def image(ctx, b) -> list:
    return _picture_flow(ctx, b, Picture(b["file"]))


def svg(ctx, b) -> list:
    return _picture_flow(ctx, b, Picture(b["markup"]))


def icon(ctx, b) -> list:
    name, size = icon_name(b["name"]), float(b.get("size", 22))
    color = ctx.theme.color(b.get("color"), ctx.theme.accent)
    ctx.after_heading = 0
    if b.get("text") is None:
        return [Drawn(size, lambda c, w, h: draw_icon(c, name, 0, 0, size, color), width=size, align=b.get("align", "left"), after=ctx.size * 0.8)]
    mark = Drawn(size, lambda c, w, h: draw_icon(c, name, 0, 0, size, color), width=size)
    return [Columns([[mark], [ctx.para(b["text"])]], [size, max(ctx.width - size - 10, 40)], 10, after=ctx.size * 0.8 * ctx.sp, valign="middle")]


def shape(ctx, b) -> list:
    kind = b["kind"]
    width = min(length(b["width"], ctx.width) if b.get("width") is not None else (ctx.width if kind in ("rectangle", "line") else 80), ctx.width)
    height = length(b["height"], 400) if b.get("height") is not None else (2 if kind == "line" else 60 if kind == "rectangle" else width)
    fill = ctx.theme.color(b["fill"]) if b.get("fill") else (None if b.get("stroke") or kind == "line" else ctx.theme.primary)
    stroke = ctx.theme.color(b["stroke"]) if b.get("stroke") else (ctx.theme.primary if kind == "line" else None)
    weight = float(b.get("stroke_width", 1.2))

    def draw(c, w, h):
        if fill:
            _set_fill(c, fill)
        if stroke:
            _set_stroke(c, stroke)
            c.setLineWidth(weight)
        paint = dict(stroke=1 if stroke else 0, fill=1 if fill else 0)
        inset = weight / 2 if stroke else 0
        if kind == "line":
            c.line(0, h / 2, w, h / 2)
        elif kind == "rectangle":
            c.roundRect(inset, inset, w - 2 * inset, h - 2 * inset, min(float(b.get("radius", 0)), w / 2, h / 2), **paint)
        elif kind == "triangle":
            path = c.beginPath()
            path.moveTo(inset, inset)
            path.lineTo(w - inset, inset)
            path.lineTo(w / 2, h - inset)
            path.close()
            c.drawPath(path, **paint)
        elif kind == "circle":
            r = min(w, h) / 2 - inset
            c.circle(w / 2, h / 2, r, **paint)
        else:
            c.ellipse(inset, inset, w - inset, h - inset, **paint)
        if b.get("text"):
            name = font_name(ctx.label, True)
            size = fit_size(b["text"], name, min(ctx.size * 1.2, h * 0.5), w * 0.86)
            draw_text(c, w / 2, h / 2 - size * 0.35, b["text"], name, size, ctx.theme.on(fill) if fill else ctx.theme.text, "center")

    ctx.after_heading = 0
    return [Drawn(height, draw, width=width, align=b.get("align", "left"), before=2, after=ctx.size * 1.1 * ctx.sp)]


def divider(ctx, b) -> list:
    style, weight = b.get("style", "line"), float(b.get("thickness", 0.8))
    color = ctx.theme.color(b.get("color"), ctx.theme.border)

    def draw(c, w, h):
        _set_stroke(c, color)
        _set_fill(c, ctx.theme.color(b.get("color"), ctx.theme.accent))
        c.setLineWidth(weight)
        y = h / 2
        if style == "ornament":
            for dx in (-14, 0, 14):
                c.saveState()
                c.translate(w / 2 + dx, y)
                c.rotate(45)
                c.rect(-2, -2, 4, 4, stroke=0, fill=1)
                c.restoreState()
            c.line(0, y, w / 2 - 28, y)
            c.line(w / 2 + 28, y, w, y)
            return
        if style == "dashed":
            c.setDash(5, 3)
        elif style == "dotted":
            c.setDash([0.1, 3.5])
            c.setLineCap(1)
            c.setLineWidth(max(weight, 1.3))
        c.line(0, y, w, y)
        if style == "double":
            c.line(0, y - 2.6, w, y - 2.6)

    return [Drawn(8, draw, before=ctx.size * 0.4 * ctx.sp, after=ctx.size * 0.9 * ctx.sp)]


def card(ctx, b) -> list:
    pad = ctx.t.card_pad * ctx.k
    inner = ctx.width - 2 * pad
    children: list = []
    if b.get("title"):
        title = ctx.para(b["title"], ctx.heading, ctx.size * 1.2, bold=True, leading=1.3, after=ctx.size * 0.45)
        if b.get("icon"):
            name, size = icon_name(b["icon"]), ctx.size * 1.7
            tone = ctx.theme.color(b.get("color"), ctx.theme.accent)
            mark = Drawn(size, lambda c, w, h: draw_icon(c, name, 0, 0, size, tone), width=size)
            children.append(Columns([[mark], [title]], [size, max(inner - size - 8, 30)], 8, after=ctx.size * 0.5, valign="middle"))
        else:
            children.append(title)
    if b.get("text") is not None:
        children.append(ctx.para(b["text"], None, ctx.size * 0.96, leading=1.5, after=ctx.size * 0.4))
    if b.get("blocks"):
        children += ctx.build(b["blocks"], inner)
    ctx.after_heading = 0
    paint = ctx.t.card_paint(ctx, ctx.theme.color(b.get("color"), ctx.theme.accent))
    return [Box(children, (pad, pad, pad * 0.9, pad * 0.9), paint, before=ctx.size * 1.2, after=ctx.size * 1.3 * ctx.sp)]


def columns(ctx, b) -> list:
    count, gap = len(b["columns"]), float(b.get("gap", 18))
    weights = b.get("widths") or [1] * count
    if len(weights) != count or any(not isinstance(w, (int, float)) or w <= 0 for w in weights):
        from ..errors import SpecError

        raise SpecError(f"columns: 'widths' must be {count} positive numbers such as [2, 1].")
    room = ctx.width - gap * (count - 1)
    built = [ctx.build(blocks, room * w / sum(weights)) for blocks, w in zip(b["columns"], weights)]
    ctx.after_heading = 0
    return [Columns(built, weights, gap, after=ctx.size * 1.1 * ctx.sp)]
