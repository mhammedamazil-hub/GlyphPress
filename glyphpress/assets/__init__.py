"""Bundled fonts, icons and the SVG converter.

The icons are original line drawings on a 24 x 24 grid (y grows downwards).
"""

from __future__ import annotations

from ..errors import SpecError, suggest
from ..utils import rgb01
from .svg import SVG, add_segments, path_segments

_CIRCLE = "M3 12A9 9 0 1 1 21 12A9 9 0 1 1 3 12Z"
ICONS = {
    "check": "M5 12.5L10 17.5L19 7",
    "check-circle": _CIRCLE + "M8 12.3L11 15.3L16 9.3",
    "cross": "M6 6L18 18M18 6L6 18",
    "cross-circle": _CIRCLE + "M9 9L15 15M15 9L9 15",
    "info": _CIRCLE + "M12 11V16.5M12 7.6V7.7",
    "warning": "M12 4L21 20H3ZM12 10V14.5M12 17.2V17.3",
    "danger": "M8 3H16L21 8V16L16 21H8L3 16V8ZM12 7.5V13M12 16.2V16.3",
    "tip": "M9 18H15M10 21H14M9 18C9 15 6 13.5 6 9.5A6 6 0 0 1 18 9.5C18 13.5 15 15 15 18",
    "note": "M6 3H15L19 7V21H6ZM15 3V7H19M9 12H16M9 16H14",
    "arrow-up": "M12 20V4M5 11L12 4L19 11",
    "arrow-down": "M12 4V20M5 13L12 20L19 13",
    "arrow-right": "M4 12H20M13 5L20 12L13 19",
    "arrow-left": "M20 12H4M11 5L4 12L11 19",
    "trend-up": "M3 17L9.5 10.5L13.5 14.5L21 7M15 7H21V13",
    "trend-down": "M3 7L9.5 13.5L13.5 9.5L21 17M15 17H21V11",
    "star": "M12 3L14.7 9L21 9.6L16.2 13.9L17.6 20.4L12 17L6.4 20.4L7.8 13.9L3 9.6L9.3 9Z",
    "heart": "M12 20.5C5 15.5 3 12 3 8.8A4.6 4.6 0 0 1 12 7A4.6 4.6 0 0 1 21 8.8C21 12 19 15.5 12 20.5Z",
    "mail": "M3 5H21V19H3ZM3 6L12 13L21 6",
    "phone": "M7 3H17V21H7ZM10.5 18H13.5",
    "globe": _CIRCLE + "M3 12H21M12 3C8 7 8 17 12 21M12 3C16 7 16 17 12 21",
    "pin": "M12 21C7 15.5 5 12.5 5 9.8A7 7 0 0 1 19 9.8C19 12.5 17 15.5 12 21ZM9.5 9.8A2.5 2.5 0 1 1 14.5 9.8A2.5 2.5 0 1 1 9.5 9.8Z",
    "calendar": "M4 5H20V20H4ZM4 10H20M8 3V7M16 3V7",
    "clock": _CIRCLE + "M12 7V12L15.5 14",
    "user": "M8 8A4 4 0 1 1 16 8A4 4 0 1 1 8 8ZM4 21C4 16.5 7.5 14.5 12 14.5S20 16.5 20 21",
    "users": "M6 8.5A3.5 3.5 0 1 1 13 8.5A3.5 3.5 0 1 1 6 8.5ZM3 20C3 16 6 14.5 9.5 14.5S16 16 16 20M15.5 5.2A3.5 3.5 0 0 1 15.5 11.8M18 14.9C20 15.7 21 17.5 21 20",
    "chart": "M4 4V20H20M8 16V12M12 16V8M16 16V10",
    "pie": "M12 3A9 9 0 1 0 21 12H12ZM15 3.5A9 9 0 0 1 20.5 9H15Z",
    "money": "M3 6H21V18H3ZM9 12A3 3 0 1 1 15 12A3 3 0 1 1 9 12ZM6 9V9.1M18 15V15.1",
    "target": _CIRCLE + "M8 12A4 4 0 1 1 16 12A4 4 0 1 1 8 12ZM12 11.9V12",
    "shield": "M12 3L20 6V11.5C20 16.5 16.5 19.7 12 21C7.5 19.7 4 16.5 4 11.5V6Z",
    "lock": "M5 11H19V21H5ZM8 11V7.5A4 4 0 0 1 16 7.5V11M12 15V17",
    "bolt": "M13 3L5 14H11L10 21L19 10H13Z",
    "home": "M3 11L12 4L21 11M5.5 9V20H18.5V9M10 20V14H14V20",
    "folder": "M3 6H9.5L11.5 8.5H21V19H3Z",
    "link": "M10 14L14 10M8.5 11L6 13.5A3.5 3.5 0 0 0 11 18.5L13 16.2M15.5 13L18 10.5A3.5 3.5 0 0 0 13 5.5L11 7.8",
    "search": "M4 10.5A6.5 6.5 0 1 1 17 10.5A6.5 6.5 0 1 1 4 10.5ZM15.2 15.2L20.5 20.5",
    "flag": "M5 21V4M5 5H18L15 9L18 13H5",
    "briefcase": "M3 8H21V20H3ZM9 8V4.5H15V8M3 13.5H21",
    "graduation": "M12 5L22 10L12 15L2 10ZM6 12.2V17C9 19.5 15 19.5 18 17V12.2M22 10V15",
    "gear": "M8.5 12A3.5 3.5 0 1 1 15.5 12A3.5 3.5 0 1 1 8.5 12ZM12 2.5V5.5M12 18.5V21.5M2.5 12H5.5M18.5 12H21.5M5.3 5.3L7.4 7.4M16.6 16.6L18.7 18.7M18.7 5.3L16.6 7.4M7.4 16.6L5.3 18.7",
    "leaf": "M5 19C4 10 9 5 20 4C20 14 15 20 7.5 17.5M5 20C7 15 10 12 14 10",
    "cart": "M3 4H6L8.5 15.5H18.5L20.5 7.5H7M9 19.4V19.5M17.5 19.4V19.5",
}
ICON_ALIASES = {"success": "check-circle", "error": "danger", "alert": "warning", "idea": "tip", "email": "mail",
                "location": "pin", "date": "calendar", "time": "clock", "person": "user", "team": "users",
                "growth": "trend-up", "decline": "trend-down", "settings": "gear", "security": "shield",
                "website": "globe", "web": "globe", "work": "briefcase", "education": "graduation", "x": "cross"}


def icon_name(name: str) -> str:
    key = ICON_ALIASES.get(str(name).lower(), str(name).lower())
    if key not in ICONS:
        raise SpecError(f"Unknown icon '{name}'.{suggest(key, [*ICONS, *ICON_ALIASES])}")
    return key


def draw_icon(canvas, name: str, x: float, y: float, size: float, color="#000000", weight: float = 1.8) -> None:
    """Draw an icon in a size x size box whose bottom-left corner is (x, y)."""
    canvas.saveState()
    canvas.setStrokeColorRGB(*rgb01(color))
    scale = size / 24
    canvas.setLineWidth(weight * scale)
    canvas.setLineCap(1)
    canvas.setLineJoin(1)
    path = canvas.beginPath()
    add_segments(path, path_segments(ICONS[icon_name(name)]), (scale, 0, 0, -scale, x, y + size))
    canvas.drawPath(path, stroke=1, fill=0)
    canvas.restoreState()


__all__ = ["ICONS", "SVG", "draw_icon", "icon_name"]
