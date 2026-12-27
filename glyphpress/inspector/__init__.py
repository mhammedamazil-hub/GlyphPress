"""Structural inspection: describe a PDF without rendering any page.

The report separates three kinds of information:

* ``elements`` hold **facts** read from the file (text, boxes, fonts, colours).
* ``inferred`` holds conclusions drawn from geometry (headings, tables, roles).
* ``unavailable`` says what this file does not contain or cannot reveal.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..errors import SpecError, suggest
from ..layout import find_issues, size_name
from ..utils import rounded
from .model import Element, IdBook, PageModel

LEGEND = {
    "coordinates": "points (1/72 inch), origin at the top-left of the visible page, bbox = [left, top, right, bottom]",
    "page_index": "0-based number to use in API calls and edit actions",
    "elements": "facts read from the file",
    "inferred": "conclusions from geometry and font sizes; may be wrong",
    "unavailable": "information the file does not provide",
}


class Structure(dict):
    """An inspection report: a dict that prints as readable JSON."""

    def __str__(self) -> str:
        return json.dumps(self, ensure_ascii=False, indent=2)

    def dumps(self, indent=None) -> str:
        """JSON text; without indent this is the most compact form."""
        return json.dumps(self, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))

    def save(self, path) -> str:
        Path(path).write_text(str(self), "utf-8")
        return str(path)

    def find(self, text: str) -> list[dict]:
        """Elements whose text contains ``text`` (case-insensitive)."""
        needle = text.lower()
        return [e for p in self["pages"] for e in p["elements"] if needle in str(e.get("text", "")).lower()]


def _public(element: Element) -> dict:
    return {k: v for k, v in element.data.items() if not k.startswith("_") and v not in (None, "")}


def _short(text: str, limit: int | None) -> dict:
    if limit and len(text) > limit:
        return {"text": text[:limit].rstrip() + "\u2026", "text_length": len(text)}
    return {"text": text}


def compact_page(model: PageModel, limit: int | None = 400) -> dict:
    """Only what a small model needs to place or edit things."""
    page = {"page": model.index + 1, "page_index": model.index, "width": round(model.width), "height": round(model.height)}
    if model.kind != "text":
        page["kind"] = model.kind
    tables = model.table_elements()
    used = {i for t in tables for i in t["ids"]}
    elements = []
    placed = set()
    for e in model.elements:
        box = [round(v) for v in e.bbox]
        if e.type == "text":
            if e.id in used:
                index = next(i for i, t in enumerate(tables) if e.id in t["ids"])
                if index not in placed:
                    placed.add(index)
                    table = tables[index]
                    elements.append({"id": table["ids"][0], "type": "table", "bbox": [round(v) for v in table["bbox"]], "rows": table["rows"][:30], **({"row_count": len(table["rows"])} if len(table["rows"]) > 30 else {})})
                continue
            entry = {"id": e.id, "type": "text", **_short(e.text, limit), "bbox": box, "font_size": e.data["font_size"]}
            role = model.roles.get(e.id)
            if role and role != "body":
                entry["role"] = role
            if not e.data["visible"]:
                entry["visible"] = False
            elements.append(entry)
        elif e.type == "image":
            elements.append({"id": e.id, "type": "image", "bbox": box, "width": e.data["width"], "height": e.data["height"], **({"background": True} if model.is_background(e) else {})})
        elif e.type == "link":
            elements.append({"id": e.id, "type": "link", "bbox": box, **_public(e)})
        elif e.type == "field":
            elements.append({"id": e.id, "type": "field", "bbox": box, "name": e.data["name"], "field_type": e.data["field_type"], "value": e.data["value"]})
        elif e.type == "annotation":
            elements.append({"id": e.id, "type": "annotation", "bbox": box, "subtype": e.data["subtype"], "contents": e.data["contents"][:200]})
    page["elements"] = elements
    vectors = len(model.of("vector"))
    if vectors:
        page["vector_count"] = vectors
    problems = [i for i in find_issues(model) if i["issue"] not in ("text_on_image",)]
    if problems:
        page["issues"] = [{"issue": i["issue"], "elements": i["elements"]} for i in problems[:10]]
    return page


def _color_names(model, e) -> dict:
    return {k: e.data[k] for k in ("font", "color") if e.data.get(k)} | {k: True for k in ("bold", "italic") if e.data.get(k)}


def detailed_page(model: PageModel, full: bool, text=True, images=True, fonts=True, positions=True, vectors=True, max_vectors=250) -> dict:
    g = model.geometry
    page = {
        "page": model.index + 1, "page_index": model.index, "width": round(model.width, 2), "height": round(model.height, 2),
        "rotation": g.rotation, "elements": [],
    }
    if full:
        page["boxes"] = {"media": rounded(g.media, 2), "crop": rounded(g.crop, 2)}
    skipped = 0
    for e in model.elements:
        entry = {"id": e.id, "type": e.type}
        if e.type == "text":
            if not text:
                continue
            entry["text"] = e.text
            if fonts:
                entry.update({"font_size": e.data["font_size"], **_color_names(model, e)})
            if e.data["rotation"]:
                entry["rotation"] = e.data["rotation"]
            if not e.data["visible"]:
                entry["visible"] = False
            if positions:
                entry["bbox"] = rounded(e.bbox)
                lines = []
                for line in e.block.lines:
                    row = {"text": line.text, "bbox": rounded(line.bbox)}
                    if full:
                        if fonts:
                            row.update({"font": line.font.name, "font_size": round(line.size, 2), "color": line.color})
                        row["words"] = [{"text": w[0], "bbox": rounded(w[1])} for w in line.words]
                    lines.append(row)
                if full or len(lines) > 1:
                    entry["lines"] = lines
            if full:
                tags = {r.tag for r in e.records if r.tag}
                if tags:
                    entry["tags"] = sorted(tags)
        elif e.type == "image":
            if not images:
                continue
            data = _public(e)
            if not full:
                data = {k: data[k] for k in ("width", "height", "dpi", "has_alpha", "rotation") if data.get(k)}
            entry.update(data)
            if positions:
                entry["bbox"] = rounded(e.bbox)
        elif e.type == "vector":
            if not vectors:
                continue
            if len(page["elements"]) > 4000 or (not full and skipped + sum(x["type"] == "vector" for x in page["elements"]) >= max_vectors):
                skipped += 1
                continue
            entry.update(_public(e))
            if positions:
                entry["bbox"] = rounded(e.bbox)
        else:
            entry.update(_public(e))
            if positions:
                entry["bbox"] = rounded(e.bbox)
        page["elements"].append(entry)
    if skipped:
        page["vectors_not_listed"] = skipped
    inferred = {"kind": model.kind}
    if model.body_size:
        inferred["body_font_size"] = model.body_size
    heads = model.headings()
    if heads and text:
        inferred["headings"] = [{"id": e.id, "text": e.text.replace("\n", " ")[:160]} for e in heads]
    roles = {role: [i for i, r in model.roles.items() if r == role] for role in ("header", "footer", "page_number")}
    inferred.update({k: v for k, v in roles.items() if v and text})
    if model.tables and text:
        inferred["tables"] = [{"bbox": rounded(t["bbox"]), "rows": t["rows"], "elements": t["ids"]} for t in model.table_elements()]
    name = size_name(model.width, model.height)
    inferred["paper"] = name or "unusual size"
    page["inferred"] = inferred
    page["issues"] = find_issues(model)
    if name is None:
        page["issues"].append({"issue": "unusual_page_size", "elements": [], "bbox": rounded(model.page_box)})
    page["unavailable"] = page_gaps(model)
    return page


def page_gaps(model: PageModel) -> list[str]:
    gaps = []
    if model.kind == "scanned":
        gaps.append(f"text: the page is a scanned image. Use pdf.ocr_page({model.index}) to read it.")
    elif model.kind in ("image_only", "graphics_only"):
        gaps.append("text: the page has no extractable text; any visible words are part of an image or drawn as shapes.")
    elif model.kind == "empty":
        gaps.append("content: the page draws nothing.")
    if model.unmapped > 0.02:
        gaps.append(f"text: {model.unmapped:.0%} of the characters use a font without a Unicode map and cannot be decoded.")
    for font in {id(r.font): r.font for r in model.records if r.kind == "text" and r.font.guessed}.values():
        gaps.append(f"text in font {font.name}: the file has no character map for it. The text was guessed from character codes and may be wrong.")
    gaps += [w for w in model.run.warnings]
    return gaps


def font_report(models: list[PageModel]) -> list[dict]:
    fonts: dict[tuple, dict] = {}
    for model in models:
        for record in model.records:
            if record.kind != "text":
                continue
            f = record.font
            entry = fonts.setdefault((f.name, f.subtype), {"name": f.name, "type": f.subtype, "embedded": f.embedded, "subset": f.subset or bool(f.name.count("+")), "bold": f.bold, "italic": f.italic, "sizes": set(), "pages": set()})
            entry["sizes"].add(round(record.size, 1))
            entry["pages"].add(model.index)
    return [{**f, "sizes": sorted(f["sizes"])[:20], "pages": sorted(f["pages"])} for f in fonts.values()]


def check_detail(detail: str) -> str:
    key = str(detail).lower()
    if key not in ("compact", "standard", "full"):
        raise SpecError(f"Unknown detail '{detail}'.{suggest(key, ('compact', 'standard', 'full'))}")
    return key


__all__ = ["LEGEND", "Element", "IdBook", "PageModel", "Structure", "check_detail", "compact_page", "detailed_page", "font_report"]
