"""Semantic placement: turn 'top_right' or 'below text_001' into coordinates.

All coordinates are points from the top-left corner of the visible page.
Lengths may be numbers or strings such as '20mm', '1in' and '50%'.
"""

from __future__ import annotations

from ..errors import SpecError, suggest
from ..utils import length

POSITIONS = ("top_left", "top_center", "top_right", "center_left", "center", "center_right", "bottom_left", "bottom_center", "bottom_right")
_ALIASES = {"top": "top_center", "bottom": "bottom_center", "left": "center_left", "right": "center_right", "middle": "center",
            "top_middle": "top_center", "bottom_middle": "bottom_center", "center_center": "center", "middle_center": "center",
            "middle_left": "center_left", "middle_right": "center_right"}
ANCHORS = ("below", "above", "left_of", "right_of", "inside")


def position_name(value) -> str:
    key = str(value).lower().strip().replace("-", "_").replace(" ", "_")
    key = _ALIASES.get(key, key)
    if key not in POSITIONS:
        raise SpecError(f"Unknown position '{value}'.{suggest(key, POSITIONS)}")
    return key


def _pair(margin, page_w, page_h) -> tuple:
    if isinstance(margin, (list, tuple)):
        if len(margin) != 2:
            raise SpecError("margin must be one length or [horizontal, vertical].")
        return length(margin[0], page_w, "margin"), length(margin[1], page_h, "margin")
    side = length(margin, min(page_w, page_h), "margin")
    return min(side, page_w * 0.12), min(side, page_h * 0.12)  # tiny pages get smaller margins


def resolve(page_w: float, page_h: float, width: float, height: float, *, position=None, x=None, y=None, margin=36,
            anchor=None, relation=None, align="left", spacing=12, default="top_left") -> tuple:
    """Return the (x, y) of the top-left corner of a width x height box."""
    if anchor is not None:
        gap = length(spacing, page_h, "spacing")
        left, top, right, bottom = anchor
        align = str(align or "left").lower()
        if relation in ("below", "above"):
            spots = {"left": left, "center": (left + right - width) / 2, "right": right - width}
            if align not in spots:
                raise SpecError(f"align is '{align}'.{suggest(align, spots)}")
            return spots[align], bottom + gap if relation == "below" else top - gap - height
        spots = {"top": top, "left": top, "center": (top + bottom - height) / 2, "middle": (top + bottom - height) / 2, "bottom": bottom - height}
        if relation == "inside":
            sideways = {"left": left, "center": (left + right - width) / 2, "right": right - width}
            return sideways.get(align, (left + right - width) / 2), (top + bottom - height) / 2
        if align not in spots:
            raise SpecError(f"align is '{align}'.{suggest(align, spots)}")
        return (left - gap - width if relation == "left_of" else right + gap), spots[align]
    if x is not None or y is not None:
        if position is not None:
            raise SpecError("Use either position= or x= and y=, not both.")
        mx, my = _pair(margin, page_w, page_h)  # the missing coordinate falls back to the margin
        return length(x, page_w, "x") if x is not None else mx, length(y, page_h, "y") if y is not None else my
    name = position_name(position or default)
    mx, my = _pair(margin, page_w, page_h)
    vertical, _, horizontal = name.partition("_")
    if name == "center":
        vertical = horizontal = "center"
    px = {"left": mx, "center": (page_w - width) / 2, "right": page_w - mx - width}[horizontal]
    py = {"top": my, "center": (page_h - height) / 2, "bottom": page_h - my - height}[vertical]
    return px, py


def region_name(page_w: float, page_h: float, bbox) -> str:
    """Name the ninth of the page that holds the centre of ``bbox``."""
    cx, cy = (bbox[0] + bbox[2]) / 2 / page_w, (bbox[1] + bbox[3]) / 2 / page_h
    vertical = "top" if cy < 1 / 3 else "bottom" if cy > 2 / 3 else "center"
    horizontal = "left" if cx < 1 / 3 else "right" if cx > 2 / 3 else "center"
    return "center" if vertical == horizontal == "center" else f"{vertical}_{horizontal}"
