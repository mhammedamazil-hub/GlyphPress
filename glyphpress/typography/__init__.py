"""Fonts, rich text and text measurement."""

from __future__ import annotations

import contextlib

from reportlab import rl_config

from ..utils import rgb01


@contextlib.contextmanager
def binary_streams():
    """Store streams as binary instead of ASCII85 (20% smaller) for this block."""
    saved = rl_config.useA85
    rl_config.useA85 = 0
    try:
        yield
    finally:
        rl_config.useA85 = saved


def _set_fill(canvas, color) -> None:
    canvas.setFillColorRGB(*rgb01(color))


def _set_stroke(canvas, color) -> None:
    canvas.setStrokeColorRGB(*rgb01(color))
