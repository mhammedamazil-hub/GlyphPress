"""Annotations with appearance streams, links, and form filling."""

from __future__ import annotations

from pypdf.generic import (ArrayObject, DictionaryObject, FloatObject, NameObject, NumberObject, TextStringObject)

from ..errors import ElementNotFoundError, SpecError, suggest
from ..inspector.model import field_info
from ..utils import apply, mul, quad_bbox, rgb01
from .stamp import make_stream, number, place_form


def _floats(values) -> ArrayObject:
    return ArrayObject(FloatObject(round(float(v), 3)) for v in values)


def add_annotation(pdf, index: int, entries: dict):
    """Attach an annotation dictionary to a page and return its reference."""
    page = pdf._pages[index]
    annot = DictionaryObject({NameObject("/Type"): NameObject("/Annot"), NameObject("/F"): NumberObject(4), NameObject("/P"): page.indirect_reference})
    for key, value in entries.items():
        annot[NameObject(key)] = value
    reference = pdf.writer._add_object(annot)
    current = page.get("/Annots")
    current = current.get_object() if current is not None else []
    page[NameObject("/Annots")] = ArrayObject([*current, reference])
    pdf._touch(index)
    return reference


def markup(pdf, index: int, kind: str, boxes: list, color: str, note: str | None, author: str | None) -> None:
    """Highlight, underline or strike through visual boxes."""
    geometry = pdf._geometry(index)
    quads, code = [], b""
    rgb = b" ".join(number(v) for v in rgb01(color))
    for x0, y0, x1, y1 in boxes:
        corners = [apply(geometry.inverse, *p) for p in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
        quads += [v for p in corners for v in p]
        tl, tr, bl, br = corners
        if kind == "Highlight":
            points = (tl, tr, br, bl)
            code += b" ".join(number(v) for v in points[0]) + b" m "
            code += b" ".join(b" ".join(number(v) for v in p) + b" l" for p in points[1:]) + b" h f\n"
        else:
            t = 0.88 if kind == "Underline" else 0.55
            a = [tl[i] + (bl[i] - tl[i]) * t for i in (0, 1)]
            b = [tr[i] + (br[i] - tr[i]) * t for i in (0, 1)]
            weight = max(0.6, (y1 - y0) * 0.055)
            code += number(weight) + b" w " + b" ".join(number(v) for v in a) + b" m " + b" ".join(number(v) for v in b) + b" l S\n"
    rects = [geometry.user_rect(b) for b in boxes]
    box = (min(r[0] for r in rects) - 1, min(r[1] for r in rects) - 1, max(r[2] for r in rects) + 1, max(r[3] for r in rects) + 1)
    resources = DictionaryObject({NameObject("/ExtGState"): DictionaryObject({NameObject("/G0"): DictionaryObject({
        NameObject("/BM"): NameObject("/Multiply" if kind == "Highlight" else "/Normal"), NameObject("/ca"): FloatObject(1), NameObject("/CA"): FloatObject(1)})})})
    look = make_stream(pdf.writer, b"/G0 gs " + rgb + b" rg " + rgb + b" RG\n" + code, {
        "/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"), "/BBox": _floats(box), "/Resources": resources,
        "/Group": DictionaryObject({NameObject("/S"): NameObject("/Transparency")})})
    entries = {
        "/Subtype": NameObject("/" + kind), "/Rect": _floats(box), "/QuadPoints": _floats(quads), "/C": _floats(rgb01(color)),
        "/AP": DictionaryObject({NameObject("/N"): look}),
    }
    if note:
        entries["/Contents"] = TextStringObject(note)
    if author:
        entries["/T"] = TextStringObject(author)
    add_annotation(pdf, index, entries)


def link(pdf, index: int, box, url: str | None, target: int | None) -> None:
    rect = pdf._geometry(index).user_rect(box)
    entries = {"/Subtype": NameObject("/Link"), "/Rect": _floats(rect), "/Border": ArrayObject([NumberObject(0)] * 3)}
    if url:
        entries["/A"] = DictionaryObject({NameObject("/S"): NameObject("/URI"), NameObject("/URI"): TextStringObject(url)})
    else:
        entries["/Dest"] = ArrayObject([pdf._pages[target].indirect_reference, NameObject("/Fit")])
    add_annotation(pdf, index, entries)


def note(pdf, index: int, x: float, y: float, text: str, author: str | None, color: str) -> None:
    rect = pdf._geometry(index).user_rect((x, y, x + 20, y + 20))
    rgb = b" ".join(number(v) for v in rgb01(color))
    look = make_stream(pdf.writer, rgb + b" rg 0.3 G 0.8 w 1 1 18 18 re B 0.3 G 5 13 m 15 13 l 5 10 m 15 10 l 5 7 m 12 7 l S", {
        "/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"), "/BBox": _floats((0, 0, 20, 20)), "/Resources": DictionaryObject()})
    entries = {"/Subtype": NameObject("/Text"), "/Rect": _floats(rect), "/Contents": TextStringObject(text), "/Name": NameObject("/Note"),
               "/C": _floats(rgb01(color)), "/AP": DictionaryObject({NameObject("/N"): look})}
    if author:
        entries["/T"] = TextStringObject(author)
    add_annotation(pdf, index, entries)


# ------------------------------------------------------------------ forms


def widgets(pdf) -> list[tuple]:
    """[(page index, widget dictionary, field info)]"""
    out = []
    for index, page in enumerate(pdf._pages):
        annots = page.get("/Annots")
        for raw in annots.get_object() if annots is not None else []:
            node = raw.get_object()
            if isinstance(node, DictionaryObject) and node.get("/Subtype") == "/Widget":
                out.append((index, node, field_info(node)))
    return out


def fill(pdf, values: dict) -> list[str]:
    """Write form values and refresh their appearance."""
    found = widgets(pdf)
    names = {info["name"]: info for _, _, info in found}
    if not names:
        raise SpecError("This PDF has no form fields to fill.")
    text_values: dict = {}
    for name, value in values.items():
        if name not in names:
            raise ElementNotFoundError(f"There is no form field '{name}'.{suggest(name, names)}")
        info = names[name]
        kind = info["field_type"]
        if kind == "checkbox":
            on = info["options"][0] if info["options"] else "Yes"
            text = str(value).lower()
            truthy = value is True or text in ("true", "yes", "on", "1", "x", on.lower())
            if not truthy and not (value in (False, None) or text in ("false", "no", "off", "0", "")):
                raise SpecError(f"Field '{name}' is a checkbox. Use true or false, not {value!r}.")
            _set_button(found, name, "/" + on if truthy else "/Off")
        elif kind == "radio":
            options = sorted({o for _, _, i in found if i["name"] == name for o in i["options"]})
            if str(value) not in options:
                raise SpecError(f"Field '{name}' has no option {value!r}.{suggest(value, options)}")
            _set_button(found, name, "/" + str(value))
        elif kind == "choice":
            if info.get("options") and str(value) not in info["options"]:
                raise SpecError(f"Field '{name}' has no option {value!r}.{suggest(value, info['options'])}")
            text_values[name] = str(value)
        elif kind == "text":
            text_values[name] = "" if value is None else str(value)
        else:
            raise SpecError(f"Field '{name}' is a {kind} field and cannot be filled.")
    if text_values:
        short = {name.rsplit(".", 1)[-1]: v for name, v in text_values.items()}
        for index in {i for i, _, info in found if info["name"] in text_values}:
            pdf.writer.update_page_form_field_values(pdf._pages[index], {**short, **text_values}, auto_regenerate=False)
    for index in {i for i, _, info in found if info["name"] in values}:
        pdf._touch(index)
    return list(values)


def _set_button(found, name: str, state: str) -> None:
    for _, node, info in found:
        if info["name"] != name:
            continue
        own = "/" + info["options"][0] if info["options"] else "/Yes"
        node[NameObject("/AS")] = NameObject(state if state in (own, "/Off") else "/Off")
        holder = node
        while "/FT" not in holder and holder.get("/Parent") is not None:
            holder = holder["/Parent"].get_object()
        holder[NameObject("/V")] = NameObject(state)


def flatten(pdf) -> int:
    """Paint every field into its page and remove the form."""
    count = 0
    for index, page in enumerate(pdf._pages):
        annots = page.get("/Annots")
        if annots is None:
            continue
        keep = []
        for raw in list(annots.get_object()):
            node = raw.get_object()
            if node.get("/Subtype") != "/Widget":
                keep.append(raw)
                continue
            count += 1
            look = node.get("/AP")
            look = look.get_object().raw_get("/N") if look is not None and "/N" in look.get_object() else None
            if look is not None and "/BBox" not in look.get_object():
                state = node.get("/AS", "/Off")
                look = look.get_object().raw_get(state) if state in look.get_object() else None
            if look is None or int(node.get("/F", 0) or 0) & 2:
                continue
            form = look.get_object()
            rect = [float(v) for v in node["/Rect"].get_object()]
            rect = [min(rect[0], rect[2]), min(rect[1], rect[3]), max(rect[0], rect[2]), max(rect[1], rect[3])]
            own = tuple(float(v) for v in form["/Matrix"].get_object()) if form.get("/Matrix") is not None else (1, 0, 0, 1, 0, 0)
            box = quad_bbox(own, *(float(v) for v in form["/BBox"].get_object()))
            w, h = box[2] - box[0], box[3] - box[1]
            if w <= 0 or h <= 0:
                continue
            sx, sy = (rect[2] - rect[0]) / w, (rect[3] - rect[1]) / h
            form[NameObject("/Subtype")] = NameObject("/Form")
            place_form(pdf, index, look, (sx, 0, 0, sy, rect[0] - box[0] * sx, rect[1] - box[1] * sy), visual=False)
        page[NameObject("/Annots")] = ArrayObject(keep)
        pdf._touch(index)
    root = pdf.writer.root_object
    if "/AcroForm" in root:
        del root["/AcroForm"]
    pdf._orphans = True
    return count


__all__ = ["add_annotation", "fill", "flatten", "link", "markup", "mul", "note", "widgets"]
