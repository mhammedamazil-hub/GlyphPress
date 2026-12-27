"""PDF generation backend (ReportLab)."""

from __future__ import annotations


def render(document) -> bytes:
    """Render a :class:`glyphpress.Document` to PDF bytes."""
    from .engine import Engine

    return Engine(document).render()
