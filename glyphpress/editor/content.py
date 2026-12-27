"""Operator-level edits of existing content: remove, replace, move, redact.

Inspection records point at the exact operators that painted an object, so an
edit changes those operators and leaves the rest of the stream alone.
"""

from __future__ import annotations

import io
import math

from pypdf.generic import ArrayObject, ByteStringObject, ContentStream, DictionaryObject, FloatObject, NameObject, NullObject, StreamObject

from ..errors import EditError, UnsupportedError
from ..inspector.interpreter import _bytes
from ..utils import area, intersect, invert, mul
from .stamp import add_xobject, make_stream, set_contents

Edits = dict  # {stream path: {operator index: [replacement operators]}}


def add_edit(edits: Edits, path, op: int, operations: list) -> None:
    edits.setdefault(path, {})[op] = operations


def apply_edits(pdf, index: int, edits: Edits) -> None:
    """Rewrite the changed streams, cloning nested forms along the way."""
    if not edits:
        return
    model, page = pdf.model(index), pdf._pages[index]
    streams = model.run.streams
    if model.run.incomplete:
        raise UnsupportedError(f"The content of page {index} is damaged and could not be read completely, so rewriting it could lose parts of the page. You can still add new content to it.")
    for path in list(edits):
        for cut in range(len(path)):
            edits.setdefault(path[:cut], {})

    def resources_of(path):
        holder, resources = page, page.get("/Resources")
        for _, name in path:
            table = resources.get_object()["/XObject"].get_object()
            holder = table[name].get_object()
            own = holder.get("/Resources")
            resources = own if own is not None else resources
        return holder, resources

    clones: dict = {}
    used = {p: {str(o[0]) for o, op in ops if op == b"Do"} for p, ops in streams.items() if p not in edits}
    for path in sorted(edits, key=len, reverse=True):
        changes, operations = edits[path], []
        for i, operation in enumerate(streams[path]):
            operations.extend(changes[i] if i in changes else [operation])
        writer = ContentStream(None, pdf.writer)
        writer.operations = operations
        data = writer.get_data()
        used[path] = {str(o[0]) for o, op in operations if op == b"Do"}
        if not path:
            set_contents(pdf, page, [make_stream(pdf.writer, data)])
            for name, reference in clones.get(path, ()):
                _bind(pdf, page, name, reference)
            _prune(pdf, page, set().union(*used.values()))
            pdf._isolated.discard(pdf._uid(index))
            break
        holder, resources = resources_of(path)
        entries = {k: holder.raw_get(k) for k in holder if k not in ("/Length", "/Filter", "/DecodeParms", "/Resources")}
        private = DictionaryObject()
        source = resources.get_object() if resources is not None else {}
        for key in source:
            private[NameObject(key)] = source.raw_get(key)
        entries["/Resources"] = private
        reference = make_stream(pdf.writer, data, entries)
        form = reference.get_object()
        for name, child in clones.get(path, ()):
            _bind(pdf, form, name, child)
        _prune(pdf, form, set().union(*(names for p, names in used.items() if p[: len(path)] == path)))
        parent, (op, _) = path[:-1], path[-1]
        pdf._counter += 1
        name = f"/GPF{pdf._counter}"
        clones.setdefault(parent, []).append((name, reference))
        edits[parent].setdefault(op, [([NameObject(name)], b"Do")])
    pdf._orphans = True
    pdf._touch(index)


def _bind(pdf, holder, name: str, reference) -> None:
    from .stamp import own_resources

    own_resources(pdf, holder)[NameObject(name)] = reference


def _prune(pdf, holder, used: set) -> None:
    """Forget XObjects nothing paints any more, so removed images really go."""
    from .stamp import own_resources

    if holder.get("/Resources") is None or "/XObject" not in holder["/Resources"].get_object():
        return
    table = own_resources(pdf, holder)
    for name in [n for n in table if str(n) not in used]:
        del table[name]


# ------------------------------------------------------------------- text


def rewrite_text(record, original, drop: set, insert: dict | None = None) -> list:
    """Replacement operators for one text operator.

    ``drop`` holds glyph positions to delete; the gap keeps its width so nothing
    else moves. ``insert`` maps a glyph position to (bytes, width) shown there.
    """
    insert = insert or {}
    operands, operator = original
    pieces = [_bytes(operands[-1])] if operator != b"TJ" else [v if isinstance(v, (int, float)) else _bytes(v) for v in (x.get_object() for x in operands[0])]
    out: list = []

    def push_number(value):
        if out and isinstance(out[-1], float):
            out[-1] += value
        else:
            out.append(float(value))

    def push_bytes(value):
        if out and isinstance(out[-1], bytes):
            out[-1] += value
        else:
            out.append(value)

    unit = record.fs * record.hs
    glyphs = iter(enumerate(record.glyphs))
    for piece in pieces:
        if isinstance(piece, (int, float)):
            push_number(float(piece))
            continue
        offset = 0
        while offset < len(piece):
            position, glyph = next(glyphs)
            if position in insert:
                push_bytes(insert[position][0])
            if position in drop:
                push_number(-glyph.width * 1000 / unit)
            else:
                push_bytes(piece[glyph.start : glyph.last])
            offset = glyph.last
            if position in insert and insert[position][1]:
                push_number(insert[position][1] * 1000 / unit)
    array = ArrayObject(FloatObject(round(v, 3)) if isinstance(v, float) else ByteStringObject(v) for v in out if v != 0.0)
    result = []
    if operator == b'"':
        result += [([operands[0]], b"Tw"), ([operands[1]], b"Tc")]
    if operator in (b"'", b'"'):
        result.append(([], b"T*"))
    return [*result, ([array], b"TJ")]


def drop_glyphs(pdf, index: int, wanted, edits: Edits) -> int:
    """Queue the removal of glyphs selected by ``wanted(glyph, record)``."""
    model, count = pdf.model(index), 0
    for record in model.records:
        if record.kind != "text":
            continue
        drop = {i for i, g in enumerate(record.glyphs) if wanted(g, record)}
        if drop:
            count += len(drop)
            add_edit(edits, record.path, record.op, rewrite_text(record, model.run.streams[record.path][record.op], drop))
    return count


def erase_record(record, edits: Edits) -> None:
    """Queue the removal of an image or a painted path."""
    if record.kind == "vector" and record.shape != "gradient":
        add_edit(edits, record.path, record.op, [([], b"n")])  # keep a possible clip
    else:
        add_edit(edits, record.path, record.op, [])


# ----------------------------------------------------------------- images


def _encoded(obj) -> tuple[str | None, bytes]:
    """(image codec, codec data) with outer Flate and ASCII filters removed."""
    import base64
    import zlib

    filters = obj.get("/Filter")
    filters = filters.get_object() if filters is not None else []
    names = [str(f) for f in filters] if isinstance(filters, ArrayObject) else [str(filters)]
    data = bytes(obj._data)
    if not names or names[-1] not in ("/DCTDecode", "/JPXDecode"):
        return None, data
    for name in names[:-1]:
        if name == "/ASCII85Decode":
            data = base64.a85decode(data.strip().removeprefix(b"<~").removesuffix(b"~>"))
        elif name == "/FlateDecode":
            data = zlib.decompress(data)
        elif name == "/ASCIIHexDecode":
            data = bytes.fromhex(data.decode("ascii").strip().rstrip(">"))
        else:
            return None, data
    return names[-1], data


def image_picture(obj):
    """Decode an image XObject to a PIL image."""
    from PIL import Image

    codec, data = _encoded(obj)
    if codec == "/DCTDecode" and "/SMask" not in obj:
        image = Image.open(io.BytesIO(data))
        image.load()
        return image
    decode = getattr(obj, "decode_as_image", None)
    if decode is None:
        raise UnsupportedError("This image encoding cannot be decoded.")
    image = decode()
    if image is None:
        raise UnsupportedError("This image encoding cannot be decoded.")
    return image


def image_file(obj) -> tuple[bytes, str]:
    """Return (file bytes, extension); JPEG data is passed through unchanged."""
    codec, data = _encoded(obj)
    if codec and "/SMask" not in obj:
        return data, "jpg" if codec == "/DCTDecode" else "jp2"
    image = image_picture(obj)
    if image.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
        image = image.convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue(), "png"


def unit_target(x, y, width, height, rotation=0.0) -> tuple:
    """Matrix from the image unit square to a visual box (y grows down)."""
    base = (width, 0, 0, -height, x, y + height)
    if rotation:
        a = math.radians(-rotation)
        cx, cy = x + width / 2, y + height / 2
        turn = mul(mul((1, 0, 0, 1, -cx, -cy), (math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 0, 0)), (1, 0, 0, 1, cx, cy))
        base = mul(base, turn)
    return base


def transform_image(pdf, index: int, record, target=None, crop=None, form=None) -> None:
    """Move, resize, rotate, crop or swap one placed image."""
    original = pdf.model(index).run.streams[record.path][record.op]
    before: list = [([], b"q")]
    if target is not None:
        try:
            change = mul(target, invert(record.matrix))
        except ValueError:
            raise EditError("This image has no size, so it cannot be moved.") from None
        before.append(([FloatObject(round(v, 6)) for v in change], b"cm"))
    if crop is not None:
        left, top, right, bottom = crop
        before += [([FloatObject(round(v, 5)) for v in (left, bottom, 1 - left - right, 1 - top - bottom)], b"re"), ([], b"W"), ([], b"n")]
    inner = [original]
    if form is not None:
        inner = [([NameObject(form[0])], b"Do")]
    edits: Edits = {}
    add_edit(edits, record.path, record.op, [*before, *inner, ([], b"Q")])
    if form is not None:
        _attach(pdf, index, record.path, form, edits)
    apply_edits(pdf, index, edits)


def _attach(pdf, index, path, form, edits) -> None:
    """Make ``form`` = (name, reference) visible to the stream at ``path``."""
    if not path:
        _bind(pdf, pdf._pages[index], *form)
        return
    # The stream is a nested form: bind the name in a private copy of its resources.
    page = pdf._pages[index]
    resources = page.get("/Resources")
    holder = page
    for _, name in path:
        holder = resources.get_object()["/XObject"].get_object()[name].get_object()
        own = holder.get("/Resources")
        resources = own if own is not None else resources
    if holder.get("/Resources") is None:
        holder[NameObject("/Resources")] = resources
    _bind(pdf, holder, *form)


def blank_pixels(pdf, record, boxes, color=(0, 0, 0)):
    """Copy of an image with the parts under ``boxes`` painted over."""
    from PIL import ImageDraw

    image = image_picture(record.data["object"])
    if image.mode not in ("RGB", "RGBA", "L"):
        image = image.convert("RGB")
    inverse = invert(record.matrix)
    draw = ImageDraw.Draw(image)
    ink = color if image.mode == "RGB" else (*color, 255) if image.mode == "RGBA" else 0
    for box in boxes:
        corners = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
        points = []
        for x, y in corners:
            u, v = inverse[0] * x + inverse[2] * y + inverse[4], inverse[1] * x + inverse[3] * y + inverse[5]
            points.append((u * image.width, (1 - v) * image.height))
        draw.polygon(points, fill=ink)
    return image


# -------------------------------------------------------------- redaction


def redact_boxes(pdf, index: int, boxes: list, fill="#000000", whole_images: bool = False) -> dict:
    """Delete everything under ``boxes`` from the page content.

    Text glyphs whose centre lies in a box are removed, images are removed or
    have their covered pixels overwritten, fully covered paths are erased and
    touching annotations are deleted.
    """
    model, edits = pdf.model(index), {}
    if model.run.incomplete or model.run.unlocated:
        raise UnsupportedError(f"Page {index} contains content that could not be read or located, so a redaction could leave hidden text behind. Nothing was changed. Export the page as an image instead (pdf.render_page) and use that.")
    report = {"glyphs": 0, "images": 0, "vectors": 0, "annotations": 0}
    swaps = []

    def covered(glyph, _record):
        x, y = (glyph.bbox[0] + glyph.bbox[2]) / 2, (glyph.bbox[1] + glyph.bbox[3]) / 2
        return any(b[0] - 0.5 <= x <= b[2] + 0.5 and b[1] - 0.5 <= y <= b[3] + 0.5 for b in boxes)

    report["glyphs"] = drop_glyphs(pdf, index, covered, edits)
    for record in model.records:
        hits = [h for b in boxes if (h := intersect(b, record.bbox))]
        if not hits or record.kind == "text":
            continue
        if record.kind == "vector":
            if any(b[0] <= record.bbox[0] + 0.5 and b[1] <= record.bbox[1] + 0.5 and b[2] >= record.bbox[2] - 0.5 and b[3] >= record.bbox[3] - 0.5 for b in boxes):
                erase_record(record, edits)
                report["vectors"] += 1
            continue
        report["images"] += 1
        full = max(area(h) for h in hits) > 0.98 * area(record.bbox)
        if not full and not whole_images and record.data and record.data.get("object") is not None:
            try:
                swaps.append((record, blank_pixels(pdf, record, boxes)))
                continue
            except Exception:  # undecodable image: remove it completely
                pass
        erase_record(record, edits)
    for record, image in swaps:
        form = picture_form(pdf, image, 1000, 1000)
        pdf._counter += 1
        name = f"/GPI{pdf._counter}"
        add_edit(edits, record.path, record.op, [([], b"q"), ([FloatObject(0.001), 0, 0, FloatObject(0.001), 0, 0], b"cm"), ([NameObject(name)], b"Do"), ([], b"Q")])
        _attach(pdf, index, record.path, (name, form), edits)
    from pypdf.generic import NumberObject

    for changes in edits.values():
        for operations in changes.values():
            for i, (operands, operator) in enumerate(operations):
                operations[i] = ([NumberObject(v) if type(v) is int else v for v in operands], operator)
    apply_edits(pdf, index, edits)
    report["annotations"] = drop_annotations(pdf, index, lambda e: any(intersect(b, e.bbox) for b in boxes), model)
    return report


def drop_annotations(pdf, index: int, wanted, model=None) -> int:
    """Delete annotations, links and form fields selected by ``wanted(element)``."""
    page = pdf._pages[index]
    model = model or pdf.model(index)
    doomed = [e for e in model.of("annotation", "link", "field") if wanted(e)]
    if not doomed:
        return 0
    gone = {id(e.data["_raw"].get_object()) for e in doomed}
    annots = page["/Annots"].get_object()
    page[NameObject("/Annots")] = ArrayObject(a for a in annots if id(a.get_object()) not in gone)
    for e in doomed:
        if e.type == "field":
            node = e.data["_raw"].get_object()
            for holder in (node, node.get("/Parent")):
                holder = holder.get_object() if holder is not None else None
                if isinstance(holder, DictionaryObject) and "/V" in holder:
                    holder[NameObject("/V")] = NullObject()
            _forget_field(pdf, node)
    pdf._orphans = True
    pdf._touch(index)
    return len(doomed)


def _forget_field(pdf, node) -> None:
    form = pdf.writer.root_object.get("/AcroForm")
    form = form.get_object() if form is not None else None
    if not isinstance(form, DictionaryObject) or "/Fields" not in form:
        return
    fields = form["/Fields"].get_object()
    form[NameObject("/Fields")] = ArrayObject(f for f in fields if f.get_object() is not node)


def picture_form(pdf, source, width: float, height: float, fit: str = "stretch"):
    """A form XObject of the given size showing an image or SVG."""
    from ..components.media import Picture
    from .stamp import draw_forms

    picture = source if isinstance(source, Picture) else Picture(source)
    return draw_forms(pdf, [(width, height)], lambda c, i, w, h: picture.draw(c, 0, 0, w, h, fit))[0]


__all__ = ["StreamObject", "add_edit", "add_xobject", "apply_edits", "blank_pixels", "drop_annotations", "drop_glyphs", "erase_record", "image_file",
           "image_picture", "picture_form", "redact_boxes", "rewrite_text", "transform_image", "unit_target"]
