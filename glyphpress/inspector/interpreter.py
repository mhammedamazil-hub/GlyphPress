"""Content stream interpreter.

Walks the drawing operators of a page and records what they put where. No page
is rendered: positions come from the matrices and font metrics in the file.

Coordinates are *visual*: points, origin at the top-left corner of the visible
(cropped and rotated) page, y growing downwards. Every record remembers the
operators it came from, so the editor can change exactly those operators.
"""

from __future__ import annotations

import math

from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, StreamObject

from ..utils import IDENTITY, apply, intersect, invert, mul, quad_bbox
from .pdffont import PDFFont

MAX_DEPTH = 14


class Geometry:
    """Page boxes, rotation and the user space <-> visual space matrices."""

    def __init__(self, page):
        media = _box(page.get("/MediaBox"), (0, 0, 612, 792))
        crop = _box(page.get("/CropBox"), media)
        crop = intersect(crop, media) or media
        self.media, self.crop = media, crop
        try:
            self.rotation = int(page.get("/Rotate", 0) or 0) % 360
        except (TypeError, ValueError):
            self.rotation = 0
        self.rotation = self.rotation // 90 * 90
        x0, y0, x1, y1 = crop
        w, h = x1 - x0, y1 - y0
        self.width, self.height = (h, w) if self.rotation in (90, 270) else (w, h)
        self.matrix = {
            0: (1, 0, 0, -1, -x0, y1), 90: (0, 1, 1, 0, -y0, -x0),
            180: (-1, 0, 0, 1, x1, -y0), 270: (0, -1, -1, 0, y1, x1),
        }[self.rotation]
        self.inverse = invert(self.matrix)
        #: maps a drawing made in visual size with a bottom-left origin to user space
        self.stamp = mul((1, 0, 0, -1, 0, self.height), self.inverse)

    def user_rect(self, bbox) -> tuple:
        return quad_bbox(self.inverse, *bbox)


def _box(value, default) -> tuple:
    try:
        v = [float(x.get_object()) for x in value.get_object()]
        x0, y0, x1, y1 = min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])
        return (x0, y0, x1, y1) if x1 - x0 > 0 and y1 - y0 > 0 else default
    except (AttributeError, TypeError, ValueError, IndexError):
        return default


class Glyph:
    __slots__ = ("bbox", "end", "item", "last", "origin", "start", "text", "width")

    def __init__(self, text, bbox, origin, end, item, start, last, width):
        self.text, self.bbox, self.origin, self.end = text, bbox, origin, end
        self.item, self.start, self.last, self.width = item, start, last, width


class Record:
    """One painted object. ``path`` locates its stream, ``op`` its operator."""

    __slots__ = ("alpha", "angle", "bbox", "clip", "color", "data", "fill", "font", "fs", "glyphs", "hs", "kind", "matrix", "name", "op",
                 "op_start", "order", "path", "shape", "size", "stroke", "tag", "visible", "weight")

    def __init__(self, kind, bbox, path, op, order, clip, alpha, tag):
        self.kind, self.bbox, self.path, self.op, self.op_start = kind, bbox, path, op, op
        self.order, self.clip, self.alpha, self.tag = order, clip, alpha, tag
        self.glyphs, self.font, self.size, self.color, self.angle, self.visible = [], None, 0.0, None, 0.0, True
        self.fs = self.hs = 1.0  # raw font size and horizontal scale
        self.fill = self.stroke = self.weight = self.shape = self.matrix = self.name = self.data = None


class _State:
    __slots__ = ("alpha_f", "alpha_s", "char", "clip", "cs_f", "cs_s", "ctm", "fill", "font", "font_size", "leading", "mode", "rise",
                 "scale", "stroke", "weight", "word")

    def __init__(self, ctm):
        self.ctm, self.clip = ctm, None
        self.fill = self.stroke = "#000000"
        self.cs_f = self.cs_s = None
        self.alpha_f = self.alpha_s = 1.0
        self.weight = 1.0
        self.font, self.font_size = None, 1.0
        self.char = self.word = self.leading = self.rise = 0.0
        self.scale, self.mode = 1.0, 0

    def copy(self) -> "_State":
        new = object.__new__(_State)
        for name in _State.__slots__:
            setattr(new, name, getattr(self, name))
        return new


def _hex(r, g, b) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(float(v) * 255))) for v in (r, g, b))


def color_hex(values) -> str:
    v = [float(x) for x in values]
    if len(v) == 1:
        return _hex(v[0], v[0], v[0])
    if len(v) == 3:
        return _hex(*v)
    if len(v) == 4:
        c, m, y, k = v
        return _hex((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return "#000000"


class Interpreter:
    """Runs one page and fills ``records``, ``streams`` and ``warnings``."""

    def __init__(self, page, owner, fonts: dict | None = None):
        self.page, self.owner = page, owner
        self.geometry = Geometry(page)
        self.fonts = fonts if fonts is not None else {}
        self.records: list[Record] = []
        self.streams: dict[tuple, list] = {}
        self.warnings: list[str] = []
        self.incomplete: set[tuple] = set()  # streams that could not be read to the end
        self.unlocated = False  # something was painted at a place we could not determine
        self.used_fonts: dict[str, PDFFont] = {}
        self.order = 0

    def run(self) -> "Interpreter":
        contents = self.page.get("/Contents")
        contents = contents.get_object() if contents is not None else None
        operations = self._parse(contents, "page content", ())
        self.streams[()] = operations
        resources = self.page.get("/Resources")
        resources = resources.get_object() if resources is not None else DictionaryObject()
        self._run(operations, resources, _State(self.geometry.matrix), (), 0)
        return self

    def _parse(self, stream, label, path) -> list:
        if stream is None:
            return []
        try:
            return list(ContentStream(stream, self.owner).operations)
        except Exception as exc:  # damaged stream: report instead of failing
            self.incomplete.add(path)
            self.warnings.append(f"The {label} is damaged and could not be read completely ({type(exc).__name__}). Elements may be missing here, and existing content on this page cannot be edited.")
        operations: list = []
        for part in stream if isinstance(stream, ArrayObject) else ():
            try:  # keep what the undamaged parts contain
                operations += ContentStream(part.get_object(), self.owner).operations
            except Exception:  # already reported above
                continue
        return operations

    def _font(self, resources, name) -> PDFFont | None:
        try:
            raw = resources["/Font"].get_object().raw_get(name)
            key = getattr(raw, "idnum", None) or id(raw)
            if key not in self.fonts:
                self.fonts[key] = PDFFont(raw.get_object())
            font = self.fonts[key]
            self.used_fonts[str(name)] = font
            return font
        except Exception as exc:
            message = f"Font {name} is missing or damaged ({type(exc).__name__}); its text cannot be decoded."
            if message not in self.warnings:
                self.warnings.append(message)
            return None

    # ---------------------------------------------------------- main loop

    def _run(self, operations, resources, state, path, depth) -> None:
        stack: list[_State] = []
        tags: list = []
        tm = tlm = IDENTITY
        points: list = []
        shapes: list = []
        start_op, current, clip_next = None, (0.0, 0.0), False
        records = self.records

        def tag():
            return next((t for t in reversed(tags) if t), None)

        def add_point(x, y):
            points.append(apply(state.ctm, x, y))

        def show(op, pieces):
            """Record the glyphs of one text operator and move the text matrix."""
            nonlocal tm
            font, size, scale = state.font, state.font_size, state.scale
            if font is None:
                self.unlocated = True
                return
            base = mul(tm, state.ctm)
            tx, rise = 0.0, state.rise
            low, high = font.descent * size + rise, font.ascent * size + rise
            a, b, c, d, e, f = base
            record = Record("text", None, path, op, self.order, state.clip, state.alpha_f, tag())
            glyphs = record.glyphs
            for item, piece in enumerate(pieces):
                if isinstance(piece, (int, float)):
                    tx -= float(piece) / 1000 * size * (1.0 if font.vertical else scale)
                    continue
                offset = 0
                for code, n, text, width in font.decode(piece):
                    if font.vertical:  # glyphs hang below the text position and advance downwards
                        fall = -size + state.char + (state.word if n == 1 and code == 32 else 0.0)
                        half = width * size * scale / 2
                        glyphs.append(Glyph(text, quad_bbox(base, -half, tx - size, half, tx), apply(base, 0, tx), apply(base, 0, tx + fall), item, offset, offset + n, fall))
                        offset += n
                        tx += fall
                        continue
                    advance = (width * size + state.char + (state.word if n == 1 and code == 32 else 0.0)) * scale
                    wide = width * size * scale
                    x0, x1 = tx, tx + wide
                    xs = (a * x0 + c * low, a * x1 + c * low, a * x0 + c * high, a * x1 + c * high)
                    ys = (b * x0 + d * low, b * x1 + d * low, b * x0 + d * high, b * x1 + d * high)
                    bbox = (min(xs) + e, min(ys) + f, max(xs) + e, max(ys) + f)
                    glyphs.append(Glyph(text, bbox, (a * x0 + c * rise + e, b * x0 + d * rise + f), (a * x1 + c * rise + e, b * x1 + d * rise + f), item, offset, offset + n, advance))
                    offset += n
                    tx += advance
            tm = mul((1, 0, 0, 1, 0, tx) if font.vertical else (1, 0, 0, 1, tx, 0), tm)
            if not glyphs:
                return
            self.order += 1
            record.font, record.size = font, abs(size) * math.hypot(c, d) * font.em
            record.fs, record.hs = size or 1.0, 1.0 if font.vertical else scale or 1.0
            record.matrix = base
            sign = 1 if size >= 0 else -1
            record.angle = round(-math.degrees(math.atan2(b * sign, a * sign)), 1) + 0.0
            if font.vertical:
                record.angle = (record.angle + 270) % 360  # the line runs downwards
            record.color = state.stroke if state.mode == 1 else state.fill
            record.visible = state.mode not in (3, 7) and state.alpha_f > 0.01
            record.bbox = (min(g.bbox[0] for g in glyphs), min(g.bbox[1] for g in glyphs), max(g.bbox[2] for g in glyphs), max(g.bbox[3] for g in glyphs))
            records.append(record)

        for index, (operands, operator) in enumerate(operations):
            try:
                if operator == b"q":
                    stack.append(state.copy())
                elif operator == b"Q":
                    if stack:
                        state = stack.pop()
                elif operator == b"cm":
                    state.ctm = mul(tuple(float(v) for v in operands), state.ctm)
                # ------------------------------------------------ text
                elif operator == b"BT":
                    tm = tlm = IDENTITY
                elif operator == b"Tf":
                    state.font, state.font_size = self._font(resources, operands[0]), float(operands[1])
                elif operator == b"Td":
                    tlm = mul((1, 0, 0, 1, float(operands[0]), float(operands[1])), tlm)
                    tm = tlm
                elif operator == b"TD":
                    state.leading = -float(operands[1])
                    tlm = mul((1, 0, 0, 1, float(operands[0]), float(operands[1])), tlm)
                    tm = tlm
                elif operator == b"Tm":
                    tm = tlm = tuple(float(v) for v in operands)
                elif operator == b"T*":
                    tlm = mul((1, 0, 0, 1, 0, -state.leading), tlm)
                    tm = tlm
                elif operator == b"Tj":
                    show(index, [_bytes(operands[0])])
                elif operator == b"TJ":
                    show(index, [v if isinstance(v, (int, float)) else _bytes(v) for v in (x.get_object() for x in operands[0])])
                elif operator in (b"'", b'"'):
                    if operator == b'"':
                        state.word, state.char = float(operands[0]), float(operands[1])
                    tlm = mul((1, 0, 0, 1, 0, -state.leading), tlm)
                    tm = tlm
                    show(index, [_bytes(operands[-1])])
                elif operator == b"Tc":
                    state.char = float(operands[0])
                elif operator == b"Tw":
                    state.word = float(operands[0])
                elif operator == b"Tz":
                    state.scale = float(operands[0]) / 100
                elif operator == b"TL":
                    state.leading = float(operands[0])
                elif operator == b"Ts":
                    state.rise = float(operands[0])
                elif operator == b"Tr":
                    state.mode = int(operands[0])
                # ----------------------------------------------- paths
                elif operator == b"m":
                    if start_op is None:
                        start_op = index
                    current = (float(operands[0]), float(operands[1]))
                    add_point(*current)
                    shapes.append("m")
                elif operator == b"l":
                    current = (float(operands[0]), float(operands[1]))
                    add_point(*current)
                    shapes.append("l")
                elif operator in (b"c", b"v", b"y"):
                    v = [float(x) for x in operands]
                    pts = [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
                    p0 = current
                    p1, p2, p3 = pts if operator == b"c" else ((p0, *pts) if operator == b"v" else (pts[0], pts[1], pts[1]))
                    for x, y in _curve_extent(p0, p1, p2, p3):
                        add_point(x, y)
                    current = p3
                    shapes.append("c")
                elif operator == b"re":
                    if start_op is None:
                        start_op = index
                    x, y, w, h = (float(v) for v in operands)
                    for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
                        add_point(px, py)
                    current = (x, y)
                    shapes.append("r")
                elif operator == b"h":
                    shapes.append("h")
                elif operator in (b"W", b"W*"):
                    clip_next = True
                elif operator in _PAINT:
                    if points:
                        xs, ys = [p[0] for p in points], [p[1] for p in points]
                        box = (min(xs), min(ys), max(xs), max(ys))
                        fills, strokes = _PAINT[operator]
                        if fills or strokes:
                            weight = state.weight * math.sqrt(abs(state.ctm[0] * state.ctm[3] - state.ctm[1] * state.ctm[2]))
                            half = weight / 2 if strokes else 0
                            grown = (box[0] - half, box[1] - half, box[2] + half, box[3] + half)
                            record = Record("vector", grown, path, index, self.order, state.clip, state.alpha_f if fills else state.alpha_s, tag())
                            record.op_start = start_op if start_op is not None else index
                            record.fill = state.fill if fills else None
                            record.stroke = state.stroke if strokes else None
                            record.weight = round(weight, 2) if strokes else None
                            record.shape = _shape(shapes, points)
                            records.append(record)
                            self.order += 1
                        if clip_next:
                            state.clip = (intersect(state.clip, box) or (0, 0, 0, 0)) if state.clip else box
                    points, shapes, start_op, clip_next = [], [], None, False
                # ---------------------------------------------- colour
                elif operator in (b"g", b"rg", b"k"):
                    state.fill, state.cs_f = color_hex(operands), None
                elif operator in (b"G", b"RG", b"K"):
                    state.stroke, state.cs_s = color_hex(operands), None
                elif operator == b"cs":
                    state.cs_f, state.fill = self._space(resources, operands[0]), "#000000"
                elif operator == b"CS":
                    state.cs_s, state.stroke = self._space(resources, operands[0]), "#000000"
                elif operator in (b"sc", b"scn"):
                    state.fill = self._color(state.cs_f, operands)
                elif operator in (b"SC", b"SCN"):
                    state.stroke = self._color(state.cs_s, operands)
                elif operator == b"w":
                    state.weight = float(operands[0])
                elif operator == b"gs":
                    self._ext_state(resources, operands[0], state)
                # --------------------------------------------- objects
                elif operator == b"Do":
                    self._xobject(resources, operands[0], state, path, index, depth, tag())
                elif operator == b"INLINE IMAGE":
                    settings = operands.get("settings", {}) if isinstance(operands, dict) else {}
                    record = self._image(None, state, path, index, tag())
                    record.data = {"inline": True, "width": int(settings.get("/W", settings.get("/Width", 0)) or 0), "height": int(settings.get("/H", settings.get("/Height", 0)) or 0)}
                elif operator == b"sh":
                    page_box = (0, 0, self.geometry.width, self.geometry.height)
                    record = Record("vector", state.clip or page_box, path, index, self.order, state.clip, state.alpha_f, tag())
                    record.shape, record.fill = "gradient", "gradient"
                    records.append(record)
                    self.order += 1
                elif operator in (b"BMC", b"BDC"):
                    tags.append(str(operands[0])[1:])
                elif operator == b"EMC":
                    if tags:
                        tags.pop()
            except (IndexError, TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
                if operator in (b"Tj", b"TJ", b"'", b'"', b"Do", b"Tm", b"cm"):
                    self.unlocated = True
                message = f"Skipped a malformed '{operator.decode('latin-1')}' operator ({type(exc).__name__})."
                if message not in self.warnings and len(self.warnings) < 20:
                    self.warnings.append(message)

    # ------------------------------------------------------------ helpers

    def _ext_state(self, resources, name, state) -> None:
        settings = resources["/ExtGState"].get_object()[name].get_object()
        if "/ca" in settings:
            state.alpha_f = float(settings["/ca"])
        if "/CA" in settings:
            state.alpha_s = float(settings["/CA"])
        if "/LW" in settings:
            state.weight = float(settings["/LW"])

    def _space(self, resources, name):
        if str(name) in ("/DeviceGray", "/DeviceRGB", "/DeviceCMYK", "/Pattern"):
            return str(name)
        try:
            return resources["/ColorSpace"].get_object()[name].get_object()
        except (KeyError, TypeError, AttributeError):
            return str(name)

    def _color(self, space, operands) -> str:
        values = [float(v) for v in operands if isinstance(v, (int, float))]
        if not values:
            return "pattern"
        if isinstance(space, ArrayObject) and space and str(space[0]) in ("/Separation", "/DeviceN"):
            try:
                function = space[3].get_object()
                if int(function["/FunctionType"]) == 2 and len(values) == 1:
                    c0 = [float(v) for v in function.get("/C0", [0])]
                    c1 = [float(v) for v in function.get("/C1", [1])]
                    power = values[0] ** float(function["/N"])
                    return color_hex([p + power * (q - p) for p, q in zip(c0, c1)])
            except (KeyError, TypeError, ValueError, IndexError, AttributeError):
                pass
            return color_hex([1 - min(1.0, max(values))])
        if isinstance(space, ArrayObject) and space and str(space[0]) == "/Lab" and len(values) == 3:
            return color_hex([values[0] / 100])
        return color_hex(values)

    def _image(self, obj, state, path, op, tag) -> Record:
        record = Record("image", quad_bbox(state.ctm, 0, 0, 1, 1), path, op, self.order, state.clip, state.alpha_f, tag)
        record.matrix = state.ctm
        record.angle = round(-math.degrees(math.atan2(state.ctm[1], state.ctm[0])), 1) + 0.0
        self.records.append(record)
        self.order += 1
        return record

    def _xobject(self, resources, name, state, path, op, depth, tag) -> None:
        raw = resources["/XObject"].get_object().raw_get(name)
        obj = raw.get_object()
        subtype = obj.get("/Subtype")
        if subtype == "/Image":
            record = self._image(obj, state, path, op, tag)
            record.name, record.data = str(name), {"object": obj, "id": getattr(raw, "idnum", 0)}
        elif subtype == "/Form" and depth < MAX_DEPTH:
            inner = state.copy()
            matrix = obj.get("/Matrix")
            if matrix is not None:
                inner.ctm = mul(tuple(float(v) for v in matrix.get_object()), inner.ctm)
            box = _box(obj.get("/BBox"), None)
            if box:
                area = quad_bbox(inner.ctm, *box)
                inner.clip = (intersect(inner.clip, area) or (0, 0, 0, 0)) if inner.clip else area
            own = obj.get("/Resources")
            own = own.get_object() if own is not None else resources
            key = (*path, (op, str(name)))
            operations = self._parse(obj, f"form {name}", key)
            self.streams[key] = operations
            self._run(operations, own, inner, key, depth + 1)


_PAINT = {
    b"f": (True, False), b"F": (True, False), b"f*": (True, False), b"S": (False, True), b"s": (False, True), b"B": (True, True),
    b"B*": (True, True), b"b": (True, True), b"b*": (True, True), b"n": (False, False),
}


def _bytes(value) -> bytes:
    original = getattr(value, "original_bytes", None)
    if original is not None:
        return original
    if isinstance(value, bytes):
        return bytes(value)
    return str(value).encode("latin-1", "replace")


def _curve_extent(p0, p1, p2, p3):
    """End point plus the extreme points of a cubic Bezier."""
    out = [p3]
    for axis in (0, 1):
        a = -p0[axis] + 3 * p1[axis] - 3 * p2[axis] + p3[axis]
        b = 2 * (p0[axis] - 2 * p1[axis] + p2[axis])
        c = p1[axis] - p0[axis]
        if abs(a) < 1e-9:
            roots = [-c / b] if abs(b) > 1e-9 else []
        else:
            disc = b * b - 4 * a * c
            roots = [(-b + s * math.sqrt(disc)) / (2 * a) for s in (1, -1)] if disc >= 0 else []
        for t in roots:
            if 0 < t < 1:
                u = 1 - t
                out.append(tuple(u**3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t**3 * p3[k] for k in (0, 1)))
    return out


def _shape(shapes, points) -> str:
    kinds = [s for s in shapes if s != "h"]
    if kinds == ["r"]:
        return "rectangle"
    if "c" in kinds:
        return "ellipse" if kinds.count("c") == 4 and "l" not in kinds else "path"
    if kinds == ["m", "l"]:
        return "line"
    if kinds.count("m") == 1 and "r" not in kinds and len(points) in (4, 5):
        xs, ys = {round(p[0], 1) for p in points}, {round(p[1], 1) for p in points}
        if len(xs) == 2 and len(ys) == 2:
            return "rectangle"
    return "polygon" if kinds.count("m") == 1 and "r" not in kinds else "path"


__all__ = ["Geometry", "Glyph", "Interpreter", "Record", "StreamObject"]
