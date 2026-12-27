"""Add new content to existing pages without touching the old content.

New graphics are drawn with ReportLab in *visual* page space, turned into a
form XObject and painted by a few extra operators. The original content stream
is kept byte for byte, only wrapped in ``q ... Q`` so its state cannot leak.
"""

from __future__ import annotations

import io

from pypdf import PdfReader
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject, StreamObject)
from reportlab.pdfgen.canvas import Canvas

from ..utils import mul


def make_stream(writer, data: bytes, entries: dict | None = None):
    """Create a compressed stream object and return its reference."""
    stream = DecodedStreamObject()
    stream.set_data(data)
    stream = stream.flate_encode()
    for key, value in (entries or {}).items():
        stream[NameObject(key)] = value
    return writer._add_object(stream)


def number(value: float) -> bytes:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return (text if text not in ("-0", "") else "0").encode()


def matrix_bytes(m) -> bytes:
    return b" ".join(number(v) for v in m) + b" cm"


def own_resources(pdf, holder, category: str = "/XObject") -> DictionaryObject:
    """Private copy of a resource category, so shared dictionaries stay intact.

    ``holder`` is a page or a form XObject.
    """
    key = (id(holder), category)
    resources = holder.get("/Resources")
    resources = resources.get_object() if resources is not None else DictionaryObject()
    if key in pdf._owned and pdf._owned[key] is resources.get(category):
        return pdf._owned[key]
    if (id(holder), "") not in pdf._owned or pdf._owned[id(holder), ""] is not resources:
        private = DictionaryObject()
        for name in resources:
            private[NameObject(name)] = resources.raw_get(name)
        holder[NameObject("/Resources")] = private
        pdf._owned[id(holder), ""] = resources = private
    current = resources.get(category)
    current = current.get_object() if current is not None else DictionaryObject()
    copy = DictionaryObject()
    for name in current:
        copy[NameObject(name)] = current.raw_get(name)
    resources[NameObject(category)] = copy
    pdf._owned[key] = copy
    return copy


def add_xobject(pdf, holder, reference) -> str:
    """Register an XObject under a fresh name and return the name."""
    table = own_resources(pdf, holder)
    pdf._counter += 1
    while f"/GP{pdf._counter}" in table:
        pdf._counter += 1
    name = f"/GP{pdf._counter}"
    table[NameObject(name)] = reference
    return name


def _contents(page) -> list:
    raw = page.raw_get("/Contents") if "/Contents" in page else None
    if raw is None:
        return []
    value = raw.get_object()
    if isinstance(value, ArrayObject):
        return list(value)
    return [raw] if isinstance(value, StreamObject) else []


def set_contents(pdf, page, references: list) -> None:
    page[NameObject("/Contents")] = ArrayObject(references)


def isolate(pdf, index: int) -> None:
    """Wrap the original content once so later stamps start from a clean state."""
    page, uid = pdf._pages[index], pdf._uid(index)
    if uid in pdf._isolated:
        return
    parts = _contents(page)
    if parts:
        if pdf._brackets is None:  # one pair of tiny streams serves all pages
            pdf._brackets = (make_stream(pdf.writer, b"q\n"), make_stream(pdf.writer, b"\nQ\n"))
        set_contents(pdf, page, [pdf._brackets[0], *parts, pdf._brackets[1]])
    pdf._isolated.add(uid)


def paint(pdf, index: int, code: bytes, below: bool = False) -> None:
    """Append (or prepend) operators to a page."""
    isolate(pdf, index)
    page = pdf._pages[index]
    reference = make_stream(pdf.writer, b"q\n" + code + b"\nQ\n")
    parts = _contents(page)
    set_contents(pdf, page, [reference, *parts] if below else [*parts, reference])
    pdf._touch(index)


def place_form(pdf, index: int, form, matrix, below: bool = False, visual: bool = True) -> str:
    """Paint a form XObject. ``matrix`` maps form space to bottom-left visual space."""
    page = pdf._pages[index]
    name = add_xobject(pdf, page, form)
    if visual:
        matrix = mul(matrix, pdf._geometry(index).stamp)
    paint(pdf, index, matrix_bytes(matrix) + b"\n" + name.encode() + b" Do", below)
    return name


def form_from_page(pdf, page, box, matrix=None):
    """Turn a page object (of another reader or writer) into a form XObject."""
    contents = page.get("/Contents")
    contents = contents.get_object() if contents is not None else None
    if isinstance(contents, ArrayObject):
        data = b"\n".join(part.get_object().get_data() for part in contents)
    else:
        data = contents.get_data() if contents is not None else b""
    resources = page.get("/Resources")
    resources = resources.get_object().clone(pdf.writer) if resources is not None else DictionaryObject()
    entries = {
        "/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"),
        "/BBox": ArrayObject(FloatObject(round(v, 4)) for v in box), "/Resources": resources,
    }
    if matrix is not None:
        entries["/Matrix"] = ArrayObject(FloatObject(round(v, 6)) for v in matrix)
    group = page.get("/Group")
    if group is not None:
        entries["/Group"] = group.get_object().clone(pdf.writer)
    return make_stream(pdf.writer, data, entries)


def page_as_form(pdf, source, index: int):
    """Import a page of ``source`` (a PDF) as a form in visual bottom-left space."""
    source._sync()
    geometry = source._geometry(index)
    to_visual = mul(geometry.matrix, (1, 0, 0, -1, 0, geometry.height))
    return form_from_page(pdf, source._pages[index], geometry.crop, to_visual)


def draw_forms(pdf, sizes: list[tuple], draw) -> list:
    """Run ``draw(canvas, i, width, height)`` per size and return form references."""
    from ..typography import binary_streams

    buffer = io.BytesIO()
    with binary_streams():
        canvas = Canvas(buffer, pagesize=sizes[0], pageCompression=0, initialFontName="Helvetica")
        for i, (w, h) in enumerate(sizes):
            canvas.setPageSize((w, h))
            canvas.saveState()
            draw(canvas, i, w, h)
            canvas.restoreState()
            canvas.showPage()
        canvas.save()
    reader = PdfReader(buffer)
    forms = [form_from_page(pdf, page, (0, 0, *size)) for page, size in zip(reader.pages, sizes)]
    pdf.writer.reset_translation(reader)
    return forms


def stamp(pdf, indexes: list[int], draw, below: bool = False) -> None:
    """Draw on several pages at once; fonts and images are shared between them."""
    sizes = [(pdf._geometry(i).width, pdf._geometry(i).height) for i in indexes]
    for index, form in zip(indexes, draw_forms(pdf, sizes, lambda c, n, w, h: draw(c, indexes[n], w, h))):
        place_form(pdf, index, form, (1, 0, 0, 1, 0, 0), below)


__all__ = ["add_xobject", "draw_forms", "form_from_page", "isolate", "make_stream", "number", "own_resources", "page_as_form", "paint",
           "place_form", "stamp", "NumberObject"]
