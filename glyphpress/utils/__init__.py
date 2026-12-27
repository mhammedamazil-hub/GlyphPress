"""Small shared helpers: colours, lengths, matrices and image loading."""

from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Any, Union

from PIL import Image, ImageColor, ImageOps, UnidentifiedImageError

from ..errors import SpecError

Matrix = tuple  # (a, b, c, d, e, f)
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

# --------------------------------------------------------------------- colours


def hex_color(value: Any, default: str = "#000000") -> str:
    """Normalise '#abc', 'navy', (r, g, b) or 'rgb(...)' to '#rrggbb'."""
    if value is None:
        return default
    if isinstance(value, (tuple, list)) and len(value) in (3, 4):
        parts = [float(v) for v in value[:3]]
        if all(0 <= p <= 1 for p in parts):
            parts = [p * 255 for p in parts]
        return "#%02x%02x%02x" % tuple(max(0, min(255, round(p))) for p in parts)
    try:
        rgb = ImageColor.getrgb(str(value).strip())
    except ValueError:
        raise SpecError(f"Unknown color {value!r}. Use a hex value such as '#1a2b3c' or a CSS name such as 'navy'.") from None
    return "#%02x%02x%02x" % rgb[:3]


def rgb01(value: Any) -> tuple:
    h = hex_color(value)
    return tuple(int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))


def mix(a: str, b: str, t: float) -> str:
    """Blend colour ``a`` towards ``b`` (t=0 gives a, t=1 gives b)."""
    ca, cb = rgb01(a), rgb01(b)
    return hex_color(tuple(x + (y - x) * t for x, y in zip(ca, cb)))


def luminance(value: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb01(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable_on(background: str, light: str = "#ffffff", dark: str = "#111827") -> str:
    """Pick the text colour with the better contrast on ``background``."""
    return light if contrast(background, light) >= contrast(background, dark) else dark


# --------------------------------------------------------------------- lengths

_UNITS = {"pt": 1.0, "mm": 72 / 25.4, "cm": 72 / 2.54, "in": 72.0, "inch": 72.0, "px": 0.75, "": 1.0}
_LENGTH = re.compile(r"^\s*([-+]?\d*\.?\d+)\s*([a-zA-Z]*|%)\s*$")


def length(value: Any, total: float | None = None, name: str = "length") -> float:
    """Convert 12, '12pt', '10mm', '1in' or '50%' to points."""
    if isinstance(value, bool) or value is None:
        raise SpecError(f"{name} must be a number or a string such as '20mm', not {value!r}.")
    if isinstance(value, (int, float)):
        return float(value)
    match = _LENGTH.match(str(value))
    if match:
        number, unit = float(match.group(1)), match.group(2).lower()
        if unit == "%":
            if total is None:
                raise SpecError(f"{name}={value!r}: percentages are not allowed here. Use pt, mm, cm or in.")
            return number / 100 * total
        if unit in _UNITS:
            return number * _UNITS[unit]
    raise SpecError(f"{name}={value!r} is not a valid length. Use a number (points) or '20mm', '2cm', '1in', '50%'.")


# -------------------------------------------------------------------- matrices


def mul(m: Matrix, n: Matrix) -> Matrix:
    """Return m x n (apply m first, then n), PDF row-vector convention."""
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n
    return (a * g + b * i, a * h + b * j, c * g + d * i, c * h + d * j, e * g + f * i + k, e * h + f * j + l)


def apply(m: Matrix, x: float, y: float) -> tuple:
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def invert(m: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    det = a * d - b * c
    if abs(det) < 1e-12:
        raise ValueError("matrix is not invertible")
    return (d / det, -b / det, -c / det, a / det, (c * f - d * e) / det, (b * e - a * f) / det)


def quad_bbox(m: Matrix, x0: float, y0: float, x1: float, y1: float) -> tuple:
    pts = [apply(m, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------------- bboxes


def union(boxes) -> tuple:
    boxes = list(boxes)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def intersect(a, b) -> tuple | None:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def rounded(b, digits: int = 1) -> list:
    return [round(float(v), digits) + 0.0 for v in b]


# ---------------------------------------------------------------------- images

ImageSource = Union[str, os.PathLike, bytes, io.IOBase, Image.Image]


def read_bytes(source: Any, what: str = "file") -> bytes:
    """Read a path, bytes, file object or PIL image into bytes."""
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, Image.Image):
        buffer = io.BytesIO()
        source.save(buffer, "PNG")
        return buffer.getvalue()
    if hasattr(source, "read"):
        if hasattr(source, "seek"):
            source.seek(0)
        return source.read()
    path = Path(source)
    if not path.is_file():
        raise SpecError(f"{what} not found: '{path}'. Check the path (current directory: {os.getcwd()}).")
    return path.read_bytes()


def is_svg(source: Any, data: bytes | None = None) -> bool:
    if isinstance(source, (str, os.PathLike)) and str(source).lower().endswith(".svg"):
        return True
    head = (data if data is not None else source if isinstance(source, bytes) else b"")[:2000].lstrip()
    return head.startswith(b"<") and b"<svg" in head


def open_image(data: bytes) -> Image.Image:
    """Open image bytes, honouring EXIF rotation, in a PDF-friendly mode."""
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise SpecError(f"The image could not be read ({exc}). Supported: PNG, JPEG, WebP, GIF, BMP, TIFF and SVG.") from None
    image = ImageOps.exif_transpose(image)
    if image.mode == "P":
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    elif image.mode in ("LA", "PA"):
        image = image.convert("RGBA")
    elif image.mode in ("I;16", "I", "F"):
        image = image.convert("L")
    elif image.mode not in ("RGB", "RGBA", "L", "1", "CMYK"):
        image = image.convert("RGB")
    return image


def is_plain_jpeg(data: bytes) -> bool:
    """True when the JPEG can be embedded byte for byte (no EXIF rotation)."""
    if data[:2] != b"\xff\xd8":
        return False
    with Image.open(io.BytesIO(data)) as image:
        return image.mode in ("RGB", "L") and image.getexif().get(0x0112, 1) == 1
