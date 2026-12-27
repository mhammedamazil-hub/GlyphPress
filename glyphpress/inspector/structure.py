"""Turns painted glyphs into words, lines, text blocks and tables."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

from ..utils import union


_RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")
_FORMS = re.compile("[\ufb1d-\ufdff\ufe70-\ufeff]")


def _logical(words: list) -> list:
    """Reorder a right-to-left line from visual to reading order."""
    marks = [bool(_RTL.search("".join(g.text for g, _ in w))) for w in words]
    if not any(marks):
        return words
    words = [w[::-1] if rtl else w for w, rtl in zip(words, marks)]
    if sum(len(w) for w, r in zip(words, marks) if r) * 2 < sum(len(w) for w in words):
        return words  # a left-to-right line with a few foreign words
    out: list = []
    run: list = []
    for word, rtl in zip(reversed(words), reversed(marks)):
        if rtl:
            out, run = out + run[::-1] + [word], []
        else:
            run.append(word)
    return out + run[::-1]


class Line:
    """Words on one baseline that belong together."""

    __slots__ = ("angle", "baseline", "bbox", "color", "font", "glyphs", "order", "size", "text", "visible", "words", "x0", "x1")

    def __init__(self, glyphs, words, angle):
        # glyphs: [(glyph, record)] in reading order; words: [[(glyph, record)]]
        self.glyphs, self.angle = glyphs, angle
        words = _logical(words)
        self.words = [("".join(g.text for g, _ in w), union(g.bbox for g, _ in w), w) for w in words]
        if any(_FORMS.search(w[0]) for w in self.words):  # Arabic presentation forms
            self.words = [(unicodedata.normalize("NFKC", t), box, w) for t, box, w in self.words]
        self.text = " ".join(w[0] for w in self.words)
        self.bbox = union(w[1] for w in self.words)
        weights: Counter = Counter()
        for g, r in glyphs:
            weights[id(r.font), round(r.size, 2), r.color] += len(g.text) or 1
        main = weights.most_common(1)[0][0]
        record = next(r for _, r in glyphs if (id(r.font), round(r.size, 2), r.color) == main)
        self.font, self.size, self.color = record.font, record.size, record.color
        self.visible = any(r.visible for _, r in glyphs)
        self.order = min(r.order for _, r in glyphs)
        self.baseline = self.x0 = self.x1 = 0.0


def build_lines(records) -> list[Line]:
    """Group text records by angle and baseline, then split at wide gaps."""
    by_angle: dict[int, list] = {}
    for record in records:
        if record.kind == "text":
            by_angle.setdefault(round(record.angle) % 360, []).append(record)
    lines: list[Line] = []
    for angle, group in by_angle.items():
        rad = math.radians(angle)
        cos, sin = math.cos(rad), math.sin(rad)
        # Local axes: u runs along the text, v runs downwards across it.
        along = lambda p: p[0] * cos - p[1] * sin  # noqa: E731
        across = lambda p: p[0] * sin + p[1] * cos  # noqa: E731
        items = []
        for record in group:
            chunk: list = []
            for glyph in record.glyphs:
                chunk.append((along(glyph.origin), along(glyph.end), glyph, record))
            items.append((across(record.glyphs[0].origin), record.size, chunk, record.visible))
        items.sort(key=lambda t: (-t[1], t[0]))
        rows: list[list] = []  # [baseline, size, entries, visible]
        index: dict[int, list] = {}
        for base, size, chunk, visible in items:
            found = None
            for key in range(int(base // 6) - 3, int(base // 6) + 4):
                for row in index.get(key, ()):
                    limit = 0.20 * row[1] if size > 0.85 * row[1] else 0.48 * row[1]
                    if row[3] == visible and abs(row[0] - base) <= limit and _near(row[2], chunk, row[1], size > 0.85 * row[1]):
                        if found is None or abs(row[0] - base) < abs(found[0] - base):
                            found = row
            if found is None:
                found = [base, size, [], visible]
                rows.append(found)
                index.setdefault(int(base // 6), []).append(found)
            found[2].extend(chunk)
        for base, size, entries, _ in rows:
            entries.sort(key=lambda t: t[0])
            for segment in _segments(entries, size):
                line = Line([(g, r) for _, _, g, r in segment["glyphs"]], segment["words"], angle)
                line.baseline = base
                line.x0, line.x1 = segment["glyphs"][0][0], max(t[1] for t in segment["glyphs"])
                lines.append(line)
    return lines


def _near(entries, chunk, size, same_size) -> bool:
    """Can ``chunk`` join the row? Text painted over the row is a separate line,
    and a smaller run (a superscript) has to sit right beside the row."""
    small = chunk[0][3].size
    if small < 0.4 * size:
        return False
    low, high = min(t[0] for t in chunk), max(t[1] for t in chunk)
    under = [t for t in entries if t[1] > low and t[0] < high and t[2].text.strip()]
    if under:
        ink = [t for t in chunk if t[2].text.strip()]
        for t in under:
            for new in ink:
                if min(t[1], new[1]) - max(t[0], new[0]) > 0.3 * small and not (t[2].text == new[2].text and abs(t[0] - new[0]) < 0.12 * small):
                    return False
    return same_size or any(t[0] - small * 0.35 <= high and t[1] + small * 0.35 >= low for t in entries)


def _segments(entries, size) -> list[dict]:
    out: list[dict] = []
    words: list = []
    word: list = []
    glyphs: list = []
    last = None

    def end_word():
        nonlocal word
        if word:
            words.append(word)
            word = []

    def end_segment():
        nonlocal words, glyphs
        end_word()
        if words:
            out.append({"words": words, "glyphs": glyphs})
        words, glyphs = [], []

    for entry in entries:
        u0, u1, glyph, record = entry
        if not glyph.text or glyph.text.isspace():
            if last is not None and u0 - last[1] < size * 1.6:
                end_word()
            continue
        if last is not None:
            gap = u0 - last[1]
            local = max(record.size, 0.1)
            if last[2].text == glyph.text and abs(u0 - last[0]) < 0.12 * local:
                continue  # the same glyph drawn twice to fake bold
            if gap > 1.75 * max(local, size * 0.8):
                end_segment()
            elif gap > 0.19 * local or gap < -1.5 * local:
                end_word()
        word.append((glyph, record))
        glyphs.append(entry)
        last = entry
    end_segment()
    return out


class Block:
    """A paragraph-like group of lines."""

    __slots__ = ("bbox", "lines")

    def __init__(self, line: Line):
        self.lines, self.bbox = [line], line.bbox

    def add(self, line: Line) -> None:
        self.lines.append(line)
        self.bbox = union((self.bbox, line.bbox))

    @property
    def text(self) -> str:
        out = ""
        for line in self.lines:
            if out.endswith("-") and len(out) > 2 and out[-2].isalpha() and line.text[:1].islower():
                out += line.text
            else:
                out += ("\n" if out else "") + line.text
        return out

    @property
    def main(self) -> Line:
        return max(self.lines, key=lambda x: len(x.text))


def build_blocks(lines: list[Line]) -> list[Block]:
    blocks: list[Block] = []
    open_blocks: list[Block] = []
    for line in sorted(lines, key=lambda x: (x.angle, x.baseline, x.x0)):
        best, best_gap = None, 1e9
        for block in open_blocks[-40:]:
            last = block.lines[-1]
            if last.angle != line.angle or last.visible != line.visible:
                continue
            size = max(last.size, 0.1)
            gap = line.baseline - last.baseline
            if not 0.6 * size < gap < 1.78 * size or not 0.9 < line.size / size < 1.11:
                continue
            if last.font.bold != line.font.bold and last.font.name != line.font.name and last.color != line.color:
                continue
            left = min(x.x0 for x in block.lines)
            right = max(x.x1 for x in block.lines)
            overlap = min(right, line.x1) - max(left, line.x0)
            if overlap < 0.35 * min(right - left, line.x1 - line.x0):
                continue
            indent = line.x0 - left
            if indent > 0.9 * size and len(block.lines) >= 2 and abs(block.lines[-1].x0 - left) < 1 and abs((line.x0 + line.x1) - (left + right)) > size:
                continue
            if _is_bullet(line.text) or abs(indent) > 6 * size and abs((line.x0 + line.x1) - (left + right)) > 2 * size and abs(line.x1 - right) > size:
                continue
            if gap < best_gap:
                best, best_gap = block, gap
        if best is not None:
            best.add(line)
        else:
            block = Block(line)
            blocks.append(block)
            open_blocks.append(block)
    return blocks


def _is_bullet(text: str) -> bool:
    head = text.split(" ", 1)[0]
    return len(text) > 2 and (head in "\u2022\u2013\u2014\u25aa\u25cf\u25cb\u2192\u00b7-*" or (head[:-1].isdigit() and head[-1:] in ".)" and len(head) <= 4))


def reading_order(items: list, box=lambda i: i.bbox) -> list:
    """Recursive XY-cut: rows first, columns inside each row."""
    if len(items) < 2:
        return list(items)
    for axis in (1, 0):
        spans = sorted(((box(i)[axis], box(i)[axis + 2], i) for i in items), key=lambda t: t[:2])
        groups, reach = [[spans[0][2]]], spans[0][1]
        minimum = 0.5 if axis == 1 else 7.0
        for low, high, item in spans[1:]:
            if low > reach + minimum:
                groups.append([])
            groups[-1].append(item)
            reach = max(reach, high)
        if axis == 1 and len(groups) > 1 and _has_columns(items, box):
            continue
        if len(groups) > 1:
            return [i for g in groups for i in reading_order(g, box)]
    return sorted(items, key=lambda i: (round(box(i)[1]), box(i)[0]))


def _has_columns(items, box) -> bool:
    """True when a vertical gap runs through the whole group of tall items."""
    if len(items) < 4:
        return False
    spans = sorted((box(i)[0], box(i)[2]) for i in items)
    reach, cut = spans[0][1], None
    for low, high in spans[1:]:
        if low > reach + 9:
            cut = (reach + low) / 2
        reach = max(reach, high)
    if cut is None:
        return False
    sides = [[box(i) for i in items if (box(i)[0] < cut) == left] for left in (True, False)]
    tall = [sum(b[3] - b[1] for b in s) for s in sides]
    wide = [max(b[2] for b in s) - min(b[0] for b in s) for s in sides]
    return min(tall) > 60 and min(wide) > 90 and any(b[3] - b[1] > 24 for s in sides for b in s)


# ---------------------------------------------------------------- tables


def find_tables(blocks: list[Block]) -> list[dict]:
    """Infer tables from text that lines up in rows and columns."""
    cells = [b for b in blocks if b.lines[0].angle == 0 and b.lines[0].visible and len(b.lines) <= 6 and len(b.text) < 220]
    cells.sort(key=lambda b: (b.bbox[1] + b.bbox[3]))
    rows: list[list[Block]] = []
    for cell in cells:
        middle, height = (cell.bbox[1] + cell.bbox[3]) / 2, cell.lines[0].size
        if rows:
            ref = rows[-1]
            center = sum((c.bbox[1] + c.bbox[3]) / 2 for c in ref) / len(ref)
            if abs(center - middle) < 0.55 * height and all(cell.bbox[0] > c.bbox[2] - 1 or cell.bbox[2] < c.bbox[0] + 1 for c in ref):
                ref.append(cell)
                continue
        rows.append([cell])
    tables, run = [], []

    def flush():
        if len(run) >= 3 or (len(run) == 2 and min(len(r) for r in run) >= 3):
            columns = _columns(run)
            if len(columns) >= 2 and sum(len(r) for r in run) >= 0.55 * len(run) * len(columns):
                grid = []
                for row in run:
                    out = [""] * len(columns)
                    for c in row:
                        spot = max(range(len(columns)), key=lambda k: min(columns[k][1], c.bbox[2]) - max(columns[k][0], c.bbox[0]))
                        out[spot] = (out[spot] + " " + c.text.replace("\n", " ")).strip()
                    grid.append(out)
                members = [c for row in run for c in row]
                tables.append({"rows": grid, "bbox": union(c.bbox for c in members), "blocks": members})
        run.clear()

    for row in rows:
        row.sort(key=lambda c: c.bbox[0])
        if len(row) < 2:
            flush()
            continue
        if run:
            gap = min(c.bbox[1] for c in row) - max(c.bbox[3] for c in run[-1])
            size = row[0].lines[0].size
            if gap > 2.6 * size or not _compatible(run, row):
                flush()
        run.append(row)
    flush()
    return tables


def _columns(run) -> list:
    spans: list[list] = []
    for low, high in sorted((c.bbox[0], c.bbox[2]) for row in run for c in row):
        if spans and low < spans[-1][1] - 0.5:
            spans[-1][1] = max(spans[-1][1], high)
        else:
            spans.append([low, high])
    return spans


def _compatible(run, row) -> bool:
    columns = _columns(run)
    hits = sum(any(min(c[1], cell.bbox[2]) - max(c[0], cell.bbox[0]) > 0 for c in columns) for cell in row)
    return hits >= max(2, len(row) - 1) and len(_columns([*run, row])) >= 2
