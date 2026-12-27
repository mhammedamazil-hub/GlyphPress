"""The page model: elements with stable ids, built from painted records."""

from __future__ import annotations

from collections import Counter

from pypdf.generic import ArrayObject, DictionaryObject

from ..utils import area, intersect, quad_bbox, rounded
from .interpreter import Interpreter, Record
from .structure import Block, build_blocks, build_lines, find_tables, reading_order



def _int(value, default=0) -> int:
    """Damaged files store odd things where numbers belong."""
    try:
        return int(value.get_object() if hasattr(value, "get_object") else value)
    except (TypeError, ValueError):
        return default


class Element:
    """One thing on a page. ``records`` link it to its drawing operators."""

    __slots__ = ("bbox", "block", "data", "id", "order", "page_index", "records", "type")

    def __init__(self, kind, bbox, data, records=(), block=None, order=0):
        self.type, self.bbox, self.data = kind, tuple(bbox), data
        self.records, self.block, self.order = list(records), block, order
        self.id, self.page_index = "", 0

    @property
    def text(self) -> str:
        return self.data.get("text", "")

    def __repr__(self) -> str:
        label = f" {self.text[:40]!r}" if self.text else ""
        return f"<Element {self.id} {rounded(self.bbox, 0)}{label}>"


class IdBook:
    """Hands out ids such as ``text_001`` that survive re-inspection.

    The first page uses bare ids; page n uses ``p{n}_text_001``, where n is the
    position the page had when the file was opened (added pages count on from
    there). An element keeps its id while its type, position and content stay
    the same, even when pages move.
    """

    def __init__(self):
        self.pages: dict[int, dict] = {}

    def page(self, uid: int) -> dict:
        return self.pages.setdefault(uid, {"number": uid + 1, "known": {}, "counts": Counter()})

    def assign(self, uid: int, index: int, elements: list[Element]) -> None:
        book = self.page(uid)
        prefix = "" if book["number"] == 1 else f"p{book['number']}_"
        used: set[str] = set()
        for element in elements:
            key = self._key(element)
            pool = book["known"].setdefault(key, [])
            found = next((i for i in pool if i not in used), None)
            if found is None:
                book["counts"][element.type] += 1
                found = f"{prefix}{element.type}_{book['counts'][element.type]:03d}"
                pool.append(found)
            used.add(found)
            element.id, element.page_index = found, index

    @staticmethod
    def _key(e: Element) -> tuple:
        label = e.data.get("text") or e.data.get("name") or e.data.get("url") or e.data.get("shape") or ""
        return (e.type, *(round(v / 2) for v in e.bbox), str(label)[:80])


class PageModel:
    """Everything known about one page without rendering it."""

    def __init__(self, page, owner, uid: int, index: int, ids: IdBook, fonts: dict, page_numbers: dict):
        self.index, self.uid = index, uid
        run = Interpreter(page, owner, fonts).run()
        self.run, self.geometry = run, run.geometry
        self.width, self.height = run.geometry.width, run.geometry.height
        self.records: list[Record] = run.records
        self.page_box = (0.0, 0.0, self.width, self.height)
        self.lines = build_lines(self.records)
        blocks = build_blocks(self.lines)
        self.elements: list[Element] = []
        for block in reading_order(blocks):
            self.elements.append(self._text(block))
        for record in self.records:
            if record.kind == "image":
                self.elements.append(self._image(record))
            elif record.kind == "vector":
                self.elements.append(self._vector(record))
        self._annotations(page, page_numbers)
        ids.assign(uid, index, self.elements)
        self.by_id = {e.id: e for e in self.elements}
        self.tables = find_tables(blocks)
        self._block_ids = {id(e.block): e.id for e in self.elements if e.block is not None}
        self._describe()

    # ------------------------------------------------------------ elements

    def _text(self, block: Block) -> Element:
        main = block.main
        records = {id(r): r for line in block.lines for _, r in line.glyphs}.values()
        data = {
            "text": block.text, "font": main.font.name, "font_size": round(main.size, 1), "color": main.color,
            "bold": main.font.bold, "italic": main.font.italic, "rotation": main.angle % 360, "visible": main.visible,
        }
        if main.font.vertical:
            data["vertical"] = True
        return Element("text", block.bbox, data, records, block, min(line.order for line in block.lines))

    def _image(self, record: Record) -> Element:
        info = record.data or {}
        obj = info.get("object")
        data = {"name": record.name or "inline", "rotation": record.angle % 360}
        if obj is not None:
            space = obj.get("/ColorSpace")
            space = space.get_object() if space is not None else None
            filters = obj.get("/Filter")
            filters = filters.get_object() if filters is not None else []
            data.update({
                "width": _int(obj.get("/Width")), "height": _int(obj.get("/Height")),
                "bits": _int(obj.get("/BitsPerComponent"), 1), "has_alpha": "/SMask" in obj,
                "color_space": str(space[0] if isinstance(space, ArrayObject) and space else space or "none").lstrip("/"),
                "encoding": [str(f).lstrip("/") for f in (filters if isinstance(filters, ArrayObject) else [filters])], "object": info.get("id", 0),
            })
        else:
            data.update({"width": info.get("width", 0), "height": info.get("height", 0)})
        shown = record.bbox[2] - record.bbox[0]
        if shown > 0 and data["width"] and record.angle % 180 == 0:
            data["dpi"] = round(data["width"] / shown * 72)
        return Element("image", self._visible(record), data, [record], None, record.order)

    @staticmethod
    def _visible(record: Record) -> tuple:
        """The part of an object its clip path leaves visible."""
        return (intersect(record.bbox, record.clip) if record.clip else None) or record.bbox

    def _vector(self, record: Record) -> Element:
        data = {"shape": record.shape, "fill": record.fill, "stroke": record.stroke, "line_width": record.weight}
        if record.alpha < 1:
            data["opacity"] = round(record.alpha, 3)
        return Element("vector", self._visible(record), {k: v for k, v in data.items() if v is not None}, [record], None, record.order)

    def _annotations(self, page, page_numbers) -> None:
        annots = page.get("/Annots")
        annots = annots.get_object() if annots is not None else []
        for raw in annots if isinstance(annots, ArrayObject) else []:
            try:
                annot = raw.get_object()
                rect = [float(v.get_object()) for v in annot["/Rect"].get_object()]
                bbox = quad_bbox(self.geometry.matrix, *rect)
                subtype = str(annot.get("/Subtype", "/Unknown"))[1:]
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                continue
            if subtype == "Link":
                element = Element("link", bbox, _link_target(annot, page_numbers))
            elif subtype == "Widget":
                element = Element("field", bbox, field_info(annot))
            elif subtype == "Popup":
                continue
            else:
                data = {"subtype": subtype, "contents": str(annot.get("/Contents", "") or "")}
                if annot.get("/T"):
                    data["author"] = str(annot["/T"])
                element = Element("annotation", bbox, data)
            element.data["_raw"] = raw
            self.elements.append(element)

    # ------------------------------------------------------------ analysis

    def of(self, *kinds) -> list[Element]:
        return [e for e in self.elements if e.type in kinds]

    def is_background(self, element: Element) -> bool:
        """Page-sized paint that sits behind everything else."""
        if element.type not in ("vector", "image"):
            return False
        inside = intersect(element.bbox, self.page_box)
        return inside is not None and area(inside) > 0.82 * area(self.page_box) and "fill" in {**element.data, **({"fill": 1} if element.type == "image" else {})}

    def _describe(self) -> None:
        visible = [e for e in self.of("text") if e.data["visible"]]
        hidden = [e for e in self.of("text") if not e.data["visible"]]
        self.visible_chars = sum(len(e.text.replace(" ", "")) for e in visible)
        self.hidden_chars = sum(len(e.text.replace(" ", "")) for e in hidden)
        unmapped = sum(1 for r in self.records if r.kind == "text" for g in r.glyphs if not g.text)
        total = sum(len(r.glyphs) for r in self.records if r.kind == "text")
        self.unmapped = unmapped / total if total else 0.0
        page_area = area(self.page_box) or 1.0
        images = [e for e in self.of("image")]
        cover = max((area(intersect(e.bbox, self.page_box) or (0, 0, 0, 0)) / page_area for e in images), default=0.0)
        self.image_cover = round(min(1.0, cover), 2)
        if self.image_cover >= 0.7 and self.visible_chars < 40:
            self.kind = "scanned_with_text_layer" if self.hidden_chars else "scanned"
        elif self.visible_chars or total:
            self.kind = "text"
        elif images:
            self.kind = "image_only"
        elif self.of("vector"):
            self.kind = "graphics_only"
        elif self.elements:
            self.kind = "annotations_only"
        else:
            self.kind = "empty"
        sizes: Counter = Counter()
        for e in visible:
            sizes[e.data["font_size"]] += len(e.text)
        self.body_size = sizes.most_common(1)[0][0] if sizes else None
        self.roles: dict[str, str] = {}
        for e in visible:
            self.roles[e.id] = self._role(e)

    def _role(self, e: Element) -> str:
        size, body, text = e.data["font_size"], self.body_size or 10, e.text.strip()
        middle = (e.bbox[1] + e.bbox[3]) / 2
        edge = middle < 0.075 * self.height or middle > 0.925 * self.height
        if edge and len(text) <= 14 and any(ch.isdigit() for ch in text) and len(text.split()) <= 4:
            return "page_number"
        if edge and size <= body * 1.05 and len(text) < 160:
            return "header" if middle < self.height / 2 else "footer"
        if size >= body * 1.6 and len(text) < 200:
            return "title"
        if (size >= body * 1.16 or (e.data["bold"] and size >= body * 0.98)) and len(text) < 140 and "\n" not in text[:-1].strip()[60:]:
            return "heading"
        if size <= body * 0.88:
            return "small_text"
        return "body"

    def headings(self) -> list[Element]:
        in_table = {self._block_ids.get(id(b)) for t in self.tables for b in t["blocks"]}
        return [e for e in self.of("text") if self.roles.get(e.id) in ("title", "heading") and e.id not in in_table and any(ch.isalnum() for ch in e.text)]

    def table_elements(self) -> list[dict]:
        return [{"rows": t["rows"], "bbox": t["bbox"], "ids": [self._block_ids[id(b)] for b in t["blocks"] if id(b) in self._block_ids]} for t in self.tables]


def _link_target(annot, page_numbers) -> dict:
    action = annot.get("/A")
    action = action.get_object() if action is not None else None
    if isinstance(action, DictionaryObject) and action.get("/URI") is not None:
        return {"url": str(action["/URI"])}
    dest = annot.get("/Dest")
    if dest is None and isinstance(action, DictionaryObject):
        dest = action.get("/D")
    dest = dest.get_object() if dest is not None else None
    if isinstance(dest, ArrayObject) and dest:
        ref = dest[0] if not hasattr(dest, "raw_get") else dest.raw_get(0)
        target = page_numbers.get(getattr(ref, "idnum", None))
        if target is None and hasattr(dest[0], "indirect_reference") and dest[0].indirect_reference is not None:
            target = page_numbers.get(dest[0].indirect_reference.idnum)
        return {"target_page_index": target} if target is not None else {"target": "unknown"}
    if dest is not None:
        return {"target": str(dest)}
    return {"target": str(action.get("/S", "unknown")).lstrip("/") if isinstance(action, DictionaryObject) else "unknown"}


def field_info(annot) -> dict:
    """Name, type and value of a form field widget."""
    names, node, merged = [], annot, {}
    for _ in range(20):
        if node.get("/T") is not None:
            names.append(str(node["/T"]))
        for key in ("/FT", "/V", "/Ff", "/Opt", "/TU"):
            if key not in merged and node.get(key) is not None:
                merged[key] = node[key].get_object() if hasattr(node[key], "get_object") else node[key]
        parent = node.get("/Parent")
        if parent is None:
            break
        node = parent.get_object()
    flags = _int(merged.get("/Ff"))
    raw_type = str(merged.get("/FT", ""))
    kind = {"/Tx": "text", "/Ch": "choice", "/Sig": "signature"}.get(raw_type, "unknown")
    if raw_type == "/Btn":
        kind = "button" if flags & (1 << 16) else "radio" if flags & (1 << 15) else "checkbox"
    data = {"name": ".".join(reversed(names)), "field_type": kind, "value": None if merged.get("/V") is None else str(merged["/V"]).lstrip("/")}
    if kind == "choice" and "/Opt" in merged:
        data["options"] = [str(o[-1]) if isinstance(o, (list, ArrayObject)) else str(o) for o in (x.get_object() for x in merged["/Opt"])]
    if kind in ("checkbox", "radio"):
        states = annot.get("/AP", {}).get("/N", {}) if annot.get("/AP") is not None else {}
        states = states.get_object() if hasattr(states, "get_object") else states
        data["options"] = [str(k)[1:] for k in states if str(k) != "/Off"] if isinstance(states, DictionaryObject) else []
    if merged.get("/TU"):
        data["tooltip"] = str(merged["/TU"])
    if flags & 1:
        data["read_only"] = True
    if flags & 2:
        data["required"] = True
    return data
