"""Reusable layout primitives built on ReportLab flowables."""

from __future__ import annotations

from typing import Callable, Sequence

from reportlab.platypus import Flowable, Frame
from reportlab.platypus.flowables import Spacer

_FUZZ = 0.01


class Drawn(Flowable):
    """A fixed-height drawing. ``draw_fn(canvas, width, height)`` uses a bottom-left origin."""

    atomic = True

    def __init__(self, height, draw_fn: Callable, width=None, before=0.0, after=0.0, align="left"):
        super().__init__()
        self._height, self._width, self.draw_fn = height, width, draw_fn
        self.spaceBefore, self.spaceAfter, self._align = before, after, align

    def wrap(self, aw, ah):
        self._aw = aw
        self.width = min(self._width or aw, aw)
        self.height = self._height(self.width) if callable(self._height) else self._height
        return self.width, self.height

    def drawOn(self, canvas, x, y, _sW=0):
        if self._align == "center":
            x += (self._aw - self.width) / 2
        elif self._align == "right":
            x += self._aw - self.width
        super().drawOn(canvas, x, y, 0)

    def draw(self):
        self.canv.saveState()
        self.draw_fn(self.canv, self.width, self.height)
        self.canv.restoreState()


class Marker(Flowable):
    """Zero-size flowable that carries bookmark and contents information."""

    _ZEROSIZE = True

    def __init__(self, entry=None, on_draw=None):
        super().__init__()
        self.entry, self.on_draw = entry, on_draw

    def wrap(self, aw, ah):
        return 0, 0

    def draw(self):
        if self.on_draw:
            self.on_draw(self.canv, self)


def place(children: Sequence, width: float, height: float):
    """Stack children in a column. Returns (placed [(flowable, y, h)], rest, used height)."""
    placed, y, gap = [], 0.0, 0.0
    queue = list(children)
    while queue:
        child = queue.pop(0)
        before = max(child.getSpaceBefore() - gap, 0) if placed else 0
        room = height - y - before
        _, h = child.wrap(width, max(room, 0))
        if h > room + _FUZZ:
            parts = child.split(width, room) if room > 12 else []
            if len(parts) > 1:
                _, h = parts[0].wrap(width, room)
                placed.append((parts[0], y + before, h))
                return placed, [*parts[1:], *queue], y + before + h
            return placed, [child, *queue], y
        placed.append((child, y + before, h))
        y += before + h
        gap = child.getSpaceAfter()
        y += gap
    return placed, [], y - gap if placed else 0.0


class Box(Flowable):
    """Children with padding and a painted background. Splits across pages."""

    def __init__(self, children, pad=(0, 0, 0, 0), paint=None, before=0.0, after=0.0, splittable=True, width=None, align="left", first=True, last=True):
        super().__init__()
        self.children, self.pad, self.paint = list(children), pad, paint
        self.spaceBefore, self.spaceAfter = before, after
        self.splittable, self.atomic = splittable, not splittable
        self._w, self._align, self.first, self.last = width, align, first, last

    def _inner(self, aw):
        self._aw = aw
        self.width = min(self._w or aw, aw)
        return self.width - self.pad[0] - self.pad[1]

    def wrap(self, aw, ah):
        inner = self._inner(aw)
        self._placed, _, used = place(self.children, inner, 1e6)
        self.height = used + self.pad[2] + self.pad[3]
        return self.width, self.height

    def split(self, aw, ah):
        frame = getattr(self, "_frame", None)
        if not self.splittable and not getattr(frame, "_atTop", False):
            return []  # move to the next page first; split only if that is still too small
        inner = self._inner(aw)
        placed, rest, _ = place(self.children, inner, ah - self.pad[2] - self.pad[3])
        if not placed or not rest:
            return []
        done = [p[0] for p in placed]
        common = dict(pad=self.pad, paint=self.paint, width=self._w, align=self._align)
        return [
            Box(done, before=self.spaceBefore, first=self.first, last=False, **common),
            Box(rest, after=self.spaceAfter, first=False, last=self.last, **common),
        ]

    def drawOn(self, canvas, x, y, _sW=0):
        if self._align == "center":
            x += (self._aw - self.width) / 2
        elif self._align == "right":
            x += self._aw - self.width
        super().drawOn(canvas, x, y, 0)

    def draw(self):
        c = self.canv
        if self.paint:
            c.saveState()
            self.paint(c, self.width, self.height, self.first, self.last)
            c.restoreState()
        top = self.height - self.pad[2]
        for child, y, h in self._placed:
            child._frame = getattr(self, "_frame", None)
            child.drawOn(c, self.pad[0], top - y - h)


class Columns(Flowable):
    """Side-by-side columns of flowables."""

    def __init__(self, columns, weights=None, gap=18.0, before=0.0, after=0.0, valign="top"):
        super().__init__()
        self.columns = [list(c) for c in columns]
        self.weights = list(weights or [1] * len(self.columns))
        self.gap, self.valign = gap, valign
        self.spaceBefore, self.spaceAfter = before, after

    def _widths(self, aw):
        room = aw - self.gap * (len(self.columns) - 1)
        total = sum(self.weights)
        return [room * w / total for w in self.weights]

    def wrap(self, aw, ah):
        self.width, self._cols = aw, []
        for column, width in zip(self.columns, self._widths(aw)):
            placed, _, used = place(column, width, 1e6)
            self._cols.append((placed, width, used))
        self.height = max((c[2] for c in self._cols), default=0)
        return aw, self.height

    def split(self, aw, ah):
        heads, tails = [], []
        for column, width in zip(self.columns, self._widths(aw)):
            placed, rest, _ = place(column, width, ah)
            if column and not placed:
                return []
            heads.append([p[0] for p in placed])
            tails.append(rest)
        if not any(tails):
            return []
        return [
            Columns(heads, self.weights, self.gap, self.spaceBefore, 0),
            Columns(tails, self.weights, self.gap, 0, self.spaceAfter),
        ]

    def draw(self):
        x = 0.0
        for placed, width, used in self._cols:
            shift = (self.height - used) / 2 if self.valign == "middle" else 0
            for child, y, h in placed:
                child.drawOn(self.canv, x, self.height - shift - y - h)
            x += width + self.gap


class NoteFrame(Frame):
    """A frame whose bottom edge rises as footnotes are added."""

    def _reset(self):
        super()._reset()
        self._y1p = self._y1 + self._bottomPadding
        self.notes = []


class FootnoteAnchor(Flowable):
    """Reserves room for a footnote at the bottom of the current frame."""

    _ZEROSIZE = True

    def __init__(self, paragraph):
        super().__init__()
        self.paragraph = paragraph

    def wrap(self, aw, ah):
        frame = getattr(self, "_frame", None)
        _, h = self.paragraph.wrap(aw, 1e5)
        self._need = h + 2 + (0 if getattr(frame, "notes", None) else 10)
        self._aw = aw
        if not isinstance(frame, NoteFrame):
            return 0, h
        if self._need > ah and not frame._atTop:
            return aw, self._need
        return 0, 0

    def draw(self):
        frame = getattr(self, "_frame", None)
        if isinstance(frame, NoteFrame):
            frame.notes.append((self.paragraph, self._aw))
            frame._y1p += self._need
        else:
            self.paragraph.drawOn(self.canv, 0, 0)


def draw_notes(canvas, frame, color) -> None:
    """Draw the footnotes collected by a frame at its bottom edge."""
    notes = getattr(frame, "notes", None)
    if not notes:
        return
    from ..typography import _set_stroke

    y = frame._y1 + frame._bottomPadding
    for paragraph, width in reversed(notes):
        _, h = paragraph.wrap(width, 1e5)
        paragraph.drawOn(canvas, frame._x1 + frame._leftPadding, y)
        y += h + 2
    canvas.saveState()
    _set_stroke(canvas, color)
    canvas.setLineWidth(0.5)
    canvas.line(frame._x1 + frame._leftPadding, y + 3, frame._x1 + frame._leftPadding + 90, y + 3)
    canvas.restoreState()
    frame.notes = []


def spacer(height: float) -> Spacer:
    return Spacer(1, height)


def min_height(flowable, width: float, limit: float) -> float:
    """Smallest height that shows a useful part of ``flowable``."""
    if getattr(flowable, "atomic", False):
        _, h = flowable.wrap(width, limit)
        return min(h, limit)
    if hasattr(flowable, "repeatRows"):  # small tables stay whole, long ones may break after two rows
        flowable.wrap(width, limit)
        whole = sum(flowable._rowHeights)
        return whole if whole < 0.45 * limit else min(sum(flowable._rowHeights[: flowable.repeatRows + 2]), limit)
    return 44.0
