"""Layout analysis from real page geometry: whitespace, overlaps, clipping."""

from __future__ import annotations

from ..positioning import region_name
from ..utils import area, intersect, length, rounded

KNOWN_SIZES = {
    "A0": (2383.94, 3370.39), "A1": (1683.78, 2383.94), "A2": (1190.55, 1683.78), "A3": (841.89, 1190.55), "A4": (595.28, 841.89),
    "A5": (419.53, 595.28), "A6": (297.64, 419.53), "B4": (708.66, 1000.63), "B5": (498.9, 708.66), "Letter": (612, 792), "Legal": (612, 1008),
    "Tabloid": (792, 1224), "Executive": (522, 756), "Slide 16:9": (540, 960), "Slide 16:9 small": (405, 720), "Slide 4:3": (540, 720),
}


def size_name(width: float, height: float) -> str | None:
    low, high = sorted((width, height))
    return next((n for n, (a, b) in KNOWN_SIZES.items() if abs(a - low) < 3 and abs(b - high) < 3), None)


def _largest_rectangle(free, rows, cols) -> tuple:
    """Largest all-free rectangle: (cells, row0, col0, row1, col1)."""
    best = (0, 0, 0, 0, 0)
    heights = [0] * (cols + 1)
    for r in range(rows):
        row = free[r]
        for c in range(cols):
            heights[c] = heights[c] + 1 if row[c] else 0
        stack: list[int] = []
        for c in range(cols + 1):
            while stack and heights[stack[-1]] >= heights[c]:
                top = heights[stack.pop()]
                left = stack[-1] + 1 if stack else 0
                size = top * (c - left)
                if size > best[0]:
                    best = (size, r - top + 1, left, r + 1, c)
            stack.append(c)
    return best


def obstacles(model) -> list[tuple]:
    """Boxes that new content should not cover."""
    boxes = []
    for e in model.elements:
        if e.type == "text":
            if e.block is not None and e.data["visible"]:
                boxes += [line.bbox for line in e.block.lines]
        elif e.type in ("image", "field"):
            if not model.is_background(e):
                boxes.append(e.bbox)
        elif e.type == "vector" and not model.is_background(e):
            box, fill = e.bbox, e.data.get("fill")
            wide, tall = box[2] - box[0], box[3] - box[1]
            if fill and fill != "#ffffff" or min(wide, tall) < 4:
                boxes.append(box)
            elif e.data.get("stroke"):  # an outline only blocks its edges
                x0, y0, x1, y1 = box
                boxes += [(x0, y0, x1, y0 + 2), (x0, y1 - 2, x1, y1), (x0, y0, x0 + 2, y1), (x1 - 2, y0, x1, y1)]
    return boxes


def empty_spaces(model, min_width=60, min_height=40, margin=24, limit=5, padding=6) -> list[dict]:
    """Largest free rectangles on the page, biggest first."""
    width, height = model.width, model.height
    mx, my = length(margin, width, "margin"), length(margin, height, "margin")
    need_w, need_h = length(min_width, width, "min_width"), length(min_height, height, "min_height")
    pad = length(padding, None, "padding")
    x0, y0, x1, y1 = mx, my, width - mx, height - my
    if x1 - x0 < need_w or y1 - y0 < need_h:
        return []
    cell = max(3.0, max(x1 - x0, y1 - y0) / 220)
    cols, rows = int((x1 - x0) / cell), int((y1 - y0) / cell)
    free = [[True] * cols for _ in range(rows)]

    def block(box, grow=0.0):
        c0, c1 = int((box[0] - grow - x0) // cell), int(-(-(box[2] + grow - x0) // cell))
        r0, r1 = int((box[1] - grow - y0) // cell), int(-(-(box[3] + grow - y0) // cell))
        c0, c1 = max(0, c0), min(cols, c1)
        if c1 > c0:
            for r in range(max(0, r0), min(rows, r1)):
                free[r][c0:c1] = [False] * (c1 - c0)

    for box in obstacles(model):
        block(box, pad)
    out = []
    for _ in range(max(1, int(limit)) * 3):
        size, r0, c0, r1, c1 = _largest_rectangle(free, rows, cols)
        if not size:
            break
        box = (x0 + c0 * cell, y0 + r0 * cell, x0 + c1 * cell, y0 + r1 * cell)
        block(box)
        w, h = box[2] - box[0], box[3] - box[1]
        if w < need_w or h < need_h:
            if size * cell * cell < need_w * need_h:
                break
            continue
        out.append({"x": round(box[0], 1), "y": round(box[1], 1), "width": round(w, 1), "height": round(h, 1), "bbox": rounded(box),
                    "region": region_name(width, height, box), "page_share": round(w * h / (width * height), 3)})
        if len(out) >= limit:
            break
    return out


def find_issues(model) -> list[dict]:
    """Geometric problems. Every entry names the elements involved."""
    issues = []
    page = model.page_box
    text = [e for e in model.of("text") if e.data["visible"]]
    for e in text:
        lines = e.block.lines
        size = e.data["font_size"]
        if any(line.bbox[0] < -1.5 or line.bbox[2] > page[2] + 1.5 or line.bbox[1] < -0.35 * size or line.bbox[3] > page[3] + 0.35 * size for line in lines):
            gone = intersect(e.bbox, page) is None
            issues.append({"issue": "outside_page" if gone else "text_cut_by_page_edge", "elements": [e.id], "bbox": rounded(e.bbox)})
        for record in e.records:
            if record.clip and record.visible:
                x0, y0, x1, y1 = record.clip
                b = record.bbox
                slack = max(1.5, 0.3 * record.size)
                if b[0] < x0 - 1.5 or b[2] > x1 + 1.5 or b[1] < y0 - slack or b[3] > y1 + slack:
                    issues.append({"issue": "text_may_be_clipped", "elements": [e.id], "bbox": rounded(b), "clip": rounded(record.clip)})
                    break
    for e in model.of("image", "vector"):
        inside = intersect(e.bbox, page)
        thin = min(e.bbox[2] - e.bbox[0], e.bbox[3] - e.bbox[1]) < 0.5
        if inside is None and not thin:
            issues.append({"issue": "outside_page", "elements": [e.id], "bbox": rounded(e.bbox)})
        elif e.type == "image" and inside is not None and area(inside) < 0.9 * area(e.bbox) and not model.is_background(e):
            issues.append({"issue": "image_cut_by_page_edge", "elements": [e.id], "bbox": rounded(e.bbox)})
    issues += overlaps(model)
    return issues


def overlaps(model) -> list[dict]:
    """Overlapping pairs that look unintended, using paint order."""
    out = []
    # Decorative marks such as a large quotation mark have mostly empty boxes.
    text = [e for e in model.of("text") if e.data["visible"] and e.data["rotation"] == 0 and any(ch.isalnum() for ch in e.text)]
    images = [e for e in model.of("image") if not model.is_background(e)]
    ordered = sorted(text, key=lambda e: e.bbox[1])
    for i, a in enumerate(ordered):
        for b in ordered[i + 1 : i + 60]:
            if b.bbox[1] > a.bbox[3]:
                break
            shared = 0.0
            for la in a.block.lines:
                for lb in b.block.lines:
                    # Compare the area between baseline and x-height, not the full font box.
                    core_a, core_b = ((x.bbox[0], x.bbox[1] + 0.22 * x.size, x.bbox[2], x.bbox[3] - 0.24 * x.size) for x in (la, lb))
                    hit = intersect(core_a, core_b)
                    if hit and hit[2] - hit[0] > 0.3 * min(la.size, lb.size):
                        shared += area(hit)
            if shared > 0.04 * min(area(a.bbox), area(b.bbox)):
                out.append({"issue": "text_overlaps_text", "elements": [a.id, b.id], "bbox": rounded(intersect(a.bbox, b.bbox) or a.bbox)})
    for image in images:
        for e in text:
            hit = intersect(image.bbox, e.bbox)
            if hit and area(hit) > 0.15 * area(e.bbox):
                hidden = image.order > e.order and not image.data.get("has_alpha")
                out.append({"issue": "image_covers_text" if hidden else "text_on_image", "elements": [image.id, e.id], "bbox": rounded(hit)})
    for i, a in enumerate(images):
        for b in images[i + 1 :]:
            hit = intersect(a.bbox, b.bbox)
            if hit and area(hit) > 0.1 * min(area(a.bbox), area(b.bbox)):
                out.append({"issue": "image_overlaps_image", "elements": [a.id, b.id], "bbox": rounded(hit)})
    return out[:60]


def collides(model, box, ignore=()) -> list[str]:
    """Ids of text, images and fields that a box would cover."""
    found = []
    for e in model.of("text", "image", "field"):
        if e.id in ignore or model.is_background(e) or (e.type == "text" and not e.data["visible"]):
            continue
        parts = [line.bbox for line in e.block.lines] if e.block is not None else [e.bbox]
        if any((hit := intersect(box, p)) and hit[2] - hit[0] > 1 and hit[3] - hit[1] > 1 for p in parts):
            found.append(e.id)
    return found
